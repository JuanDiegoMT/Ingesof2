"""
AgroDecide — Incremento 09: Deferred Question Queue (Server-side)
=================================================================
Gestiona la cola de preguntas diferidas que se enviaron offline
y se sincronizan cuando el cliente recupera conectividad.

Estados de solicitud:
  pending → syncing → submitted → processing → completed
                   ↘ retryable_error → (retry) → submitted
                   ↘ permanent_error
  Cualquier estado → cancelled (acción explícita del usuario)

Deduplicación:
  Unicidad server-side por (user_id, client_request_id).
  Repetición tras timeout devuelve la misma solicitud, no crea otra.

CLI:
    .venv/bin/python -m ml.rag.deferred_queue --process [--limit N]

Integra con ai.question_requests usando client_request_id como
idempotency key.
"""

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]

MAX_RETRIES = 3
RETRY_BACKOFF = [5, 15, 60]  # segundos entre reintentos


# ---------------------------------------------------------------------------
# Conexión
# ---------------------------------------------------------------------------

def _get_conn():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    sys.path.insert(0, str(ROOT))
    from backend.db import connect
    return connect()


# ---------------------------------------------------------------------------
# Enqueue (desde el cliente al servidor)
# ---------------------------------------------------------------------------

def enqueue(
    user_id: int,
    question: str,
    crop: Optional[str],
    client_request_id: str,
    corpus_version: str = "incremento_04",
    connectivity_mode: str = "offline",
) -> dict:
    """
    Registra una pregunta diferida en ai.question_requests.
    Idempotente: si ya existe (user_id, client_request_id), retorna el existente.
    """
    import psycopg

    conn = _get_conn()
    try:
        with conn:
            cur = conn.cursor()

            # Verificar idempotencia
            cur.execute("""
                SELECT qr.request_id, qs.status_name
                FROM ai.question_requests qr
                JOIN ai.messages m ON m.message_id = qr.user_message_id
                LEFT JOIN ai.question_statuses qs ON qs.status_id = qr.status_id
                WHERE m.user_id = %s AND qr.client_request_id = %s
                LIMIT 1
            """, (user_id, client_request_id))
            existing = cur.fetchone()
            if existing:
                return {
                    "request_id": existing[0],
                    "status": existing[1] or "pending",
                    "idempotent": True,
                }

            # Obtener / crear conversación
            cur.execute("""
                SELECT conversation_id FROM ai.conversations
                WHERE user_id = %s ORDER BY created_at DESC LIMIT 1
            """, (user_id,))
            row = cur.fetchone()
            if row:
                conv_id = row[0]
            else:
                cur.execute("""
                    INSERT INTO ai.conversations (user_id) VALUES (%s)
                    RETURNING conversation_id
                """, (user_id,))
                conv_id = cur.fetchone()[0]

            # Mensaje del usuario
            cur.execute("""
                INSERT INTO ai.messages (conversation_id, user_id, role, content)
                VALUES (%s, %s, 'user', %s)
                RETURNING message_id
            """, (conv_id, user_id, question))
            msg_id = cur.fetchone()[0]

            # Status 'pending'
            cur.execute("""
                SELECT status_id FROM ai.question_statuses
                WHERE status_name = 'pending' LIMIT 1
            """)
            row = cur.fetchone()
            status_id = row[0] if row else None

            # question_request con client_request_id
            cur.execute("""
                INSERT INTO ai.question_requests
                    (user_message_id, status_id, connectivity_mode, client_request_id)
                VALUES (%s, %s, %s, %s)
                RETURNING request_id
            """, (msg_id, status_id, connectivity_mode, client_request_id))
            request_id = cur.fetchone()[0]

            return {
                "request_id": request_id,
                "status": "pending",
                "idempotent": False,
            }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Procesar cola
# ---------------------------------------------------------------------------

def process_pending(limit: int = 10) -> dict:
    """
    Recoge hasta `limit` preguntas pendientes y las procesa.
    Usa lease atómica para evitar doble procesamiento.
    """
    import psycopg

    conn = _get_conn()
    processed = 0
    errors = 0

    try:
        # Reclamar atómicamente
        with conn:
            cur = conn.cursor()

            # Obtener status_ids
            cur.execute("""
                SELECT status_name, status_id FROM ai.question_statuses
                WHERE status_name IN ('pending','processing','completed',
                                      'retryable_error','permanent_error')
            """)
            statuses = {row[0]: row[1] for row in cur.fetchall()}

            if "pending" not in statuses:
                return {"processed": 0, "errors": 0, "note": "Estado 'pending' no encontrado en BD"}

            # Reclamar lote (actualización atómica)
            cur.execute("""
                UPDATE ai.question_requests
                SET status_id = %s
                WHERE request_id IN (
                    SELECT qr.request_id
                    FROM ai.question_requests qr
                    WHERE qr.status_id = %s
                    ORDER BY qr.created_at
                    LIMIT %s
                    FOR UPDATE SKIP LOCKED
                )
                RETURNING request_id, user_message_id
            """, (
                statuses.get("processing"),
                statuses["pending"],
                limit,
            ))
            claimed = cur.fetchall()

        for request_id, msg_id in claimed:
            try:
                _process_one(request_id, msg_id, statuses, conn)
                processed += 1
            except Exception as e:
                logger.error("Error procesando request %s: %s", request_id, e)
                errors += 1
                _mark_error(request_id, str(e), statuses, conn)

    finally:
        conn.close()

    return {"processed": processed, "errors": errors, "claimed": len(claimed) if 'claimed' in dir() else 0}


def _process_one(request_id: int, msg_id: int, statuses: dict, conn) -> None:
    """Procesa una pregunta: recupera evidencia y guarda respuesta."""
    import psycopg

    with conn.cursor() as cur:
        cur.execute("""
            SELECT m.content, m.user_id,
                   qr.connectivity_mode, qr.client_request_id
            FROM ai.messages m
            JOIN ai.question_requests qr ON qr.user_message_id = m.message_id
            WHERE qr.request_id = %s
        """, (request_id,))
        row = cur.fetchone()
        if not row:
            return
        question, user_id, mode, client_req_id = row

    # Retrieval
    sys.path.insert(0, str(ROOT))
    try:
        from ml.rag.retrieval import get_index, embed_query, retrieve, get_model
        from ml.rag.llm_adapter import get_adapter

        idx = get_index()
        tok, mdl = get_model()
        result = retrieve(question, idx, top_k=5, tokenizer=tok, model=mdl)
        adapter = get_adapter()
        llm_result = adapter.generate(
            question,
            result.get("evidence", []),
            evidence_status=result.get("status", "ok"),
        )
    except Exception as e:
        raise RuntimeError(f"Retrieval/LLM error: {e}") from e

    # Persistir resultado
    with conn:
        cur = conn.cursor()

        # Marcar execution run
        cur.execute("""
            INSERT INTO ai.ai_execution_runs
                (request_id, started_at, completed_at, execution_status)
            VALUES (%s, now(), now(), %s)
            RETURNING execution_id
        """, (request_id, llm_result.get("status", "ok")))
        exec_id = cur.fetchone()[0]

        # Respuesta
        answer_text = llm_result.get("answer") or "[Sin respuesta generada]"
        cur.execute("""
            INSERT INTO ai.messages
                (conversation_id, user_id, role, content)
            SELECT m.conversation_id, %s, 'assistant', %s
            FROM ai.messages m
            WHERE m.message_id = %s
            RETURNING message_id
        """, (user_id, answer_text, msg_id))
        asst_msg_id = cur.fetchone()[0]

        cur.execute("""
            INSERT INTO ai.question_answers
                (execution_id, assistant_message_id, validation_status)
            VALUES (%s, %s, %s)
            RETURNING answer_id
        """, (exec_id, asst_msg_id, llm_result.get("status")))
        answer_id = cur.fetchone()[0]

        # answer_sources — solo citas que existen en BD
        for cid_ext in llm_result.get("citation_ids", []):
            cur.execute("""
                SELECT chunk_id FROM ai.knowledge_chunks
                WHERE external_chunk_id = %s LIMIT 1
            """, (cid_ext,))
            row = cur.fetchone()
            if row:
                try:
                    cur.execute("""
                        INSERT INTO ai.answer_sources (answer_id, chunk_id)
                        VALUES (%s, %s) ON CONFLICT DO NOTHING
                    """, (answer_id, row[0]))
                except Exception:
                    pass

        # Marcar completed
        cur.execute("""
            UPDATE ai.question_requests
            SET status_id = %s, processed_at = now()
            WHERE request_id = %s
        """, (statuses.get("completed"), request_id))


def _mark_error(request_id: int, error_msg: str, statuses: dict, conn) -> None:
    with conn.cursor() as cur:
        cur.execute("""
            UPDATE ai.question_requests
            SET status_id = %s
            WHERE request_id = %s
        """, (statuses.get("retryable_error"), request_id))
    conn.commit()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description="AgroDecide Inc.09 — Deferred Queue Processor")
    p.add_argument("--process", action="store_true", help="Procesar preguntas pendientes")
    p.add_argument("--limit", type=int, default=10)
    args = p.parse_args(argv)

    if args.process:
        result = process_pending(limit=args.limit)
        print(json.dumps(result, indent=2))
        return 0
    p.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
