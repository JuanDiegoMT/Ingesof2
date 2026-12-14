"""
AgroDecide — Incremento 06: RAG API Handler
============================================
Gestiona las rutas de IA dentro de ControladorAgricolaHTTP.
Se instancia con lazy-loading del índice de retrieval para no bloquear
el arranque del servidor si los artefactos aún no existen.

Rutas:
  POST /api/v2/ai/retrieve   — recuperar evidencia para una pregunta
  POST /api/v2/ai/questions  — registrar pregunta y recuperar evidencia
  GET  /api/v2/ai/questions/{id} — estado de una pregunta
"""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]

VALID_CROPS = {"papa", "yuca", "aguacate", "general"}
MAX_QUERY_LEN = 512
MAX_TOP_K = 10

logger = logging.getLogger(__name__)


class AIHandler:
    def __init__(self, database_dsn: str):
        self.database_dsn = database_dsn
        self._index = None
        self._tokenizer = None
        self._model = None
        self._index_error: Optional[str] = None

    def _ensure_index(self):
        """Lazy-load del índice NumPy. Registra el error si falla."""
        if self._index is not None:
            return True
        if self._index_error is not None:
            return False
        try:
            sys.path.insert(0, str(ROOT))
            from ml.rag.retrieval import RetrievalIndex, get_model

            ed = ROOT / "ml/rag/data/embeddings"
            cf = ROOT / "ml/rag/data/chunks/chunks.jsonl"
            if not (ed / "embeddings.npy").exists():
                self._index_error = "embeddings.npy no encontrado"
                return False

            self._index = RetrievalIndex(
                ed / "embeddings.npy", ed / "index.jsonl",
                cf, ed / "manifest.json",
            )
            self._tokenizer, self._model = get_model()
            return True
        except Exception as e:
            self._index_error = str(e)
            logger.error("Error cargando índice RAG: %s", e)
            return False

    # ------------------------------------------------------------------ #
    # POST /api/v2/ai/retrieve
    # ------------------------------------------------------------------ #
    def handle_retrieve(self, payload: dict, user: dict) -> dict:
        """
        Recupera evidencia para una pregunta.
        payload: {question, crop?, top_k?}
        No persiste en BD; solo retrieval directo.
        """
        question = payload.get("question", "").strip()
        if not question:
            raise ValueError("El campo 'question' es obligatorio y no puede estar vacío.")
        if len(question) > MAX_QUERY_LEN:
            raise ValueError(f"La pregunta no puede superar {MAX_QUERY_LEN} caracteres.")

        crop = payload.get("crop")
        if crop and crop not in VALID_CROPS:
            raise ValueError(f"Cultivo inválido: {crop!r}. Válidos: {sorted(VALID_CROPS)}")

        top_k = int(payload.get("top_k", 5))
        if not 1 <= top_k <= MAX_TOP_K:
            raise ValueError(f"top_k debe estar entre 1 y {MAX_TOP_K}.")

        if not self._ensure_index():
            return {
                "status": "index_unavailable",
                "message": self._index_error or "Índice RAG no disponible.",
                "evidence": [],
            }

        from ml.rag.retrieval import retrieve
        result = retrieve(
            query=question,
            index=self._index,
            top_k=top_k,
            crop_filter=crop,
            tokenizer=self._tokenizer,
            model=self._model,
        )

        # Sanitize: expose only needed fields, not raw chunk text in full
        evidence_out = []
        for ev in result.get("evidence", []):
            evidence_out.append({
                "chunk_id": ev["chunk_id"],
                "document_id": ev["document_id"],
                "crop": ev["crop"],
                "page": ev.get("page_start"),
                "score": round(ev["score"], 4),
                "text": ev["chunk_text"][:800],  # límite de respuesta
                "title": ev.get("title"),
                "source_url": ev.get("source_url"),
            })

        return {
            "status": result["status"],
            "evidence": evidence_out,
            "meta": {
                "query": question,
                "crop_filter": crop,
                "top_k": top_k,
                "backend": result.get("backend", "numpy"),
                "latency_ms": result.get("latency_ms"),
                "index_version": result.get("index_version", 1),
                "model_name": result.get("model_name"),
            },
        }

    # ------------------------------------------------------------------ #
    # POST /api/v2/ai/questions
    # ------------------------------------------------------------------ #
    def handle_create_question(self, payload: dict, user: dict) -> dict:
        """
        Registra una pregunta en ai.question_requests y recupera evidencia.
        Persiste en BD con el user_id autenticado; nunca confía en user_id del payload.
        """
        import psycopg

        question = payload.get("question", "").strip()
        if not question:
            raise ValueError("El campo 'question' es obligatorio.")
        if len(question) > MAX_QUERY_LEN:
            raise ValueError(f"La pregunta no puede superar {MAX_QUERY_LEN} caracteres.")

        crop = payload.get("crop")
        if crop and crop not in VALID_CROPS:
            raise ValueError(f"Cultivo inválido: {crop!r}.")

        connectivity_mode = payload.get("connectivity_mode", "online")
        if connectivity_mode not in ("online", "offline"):
            connectivity_mode = "online"

        client_request_id = payload.get("client_request_id")

        with psycopg.connect(self.database_dsn) as conn:
            with conn.cursor() as cur:
                # Idempotencia por client_request_id + user
                if client_request_id:
                    cur.execute("""
                        SELECT qr.request_id, qs.status_name
                        FROM ai.question_requests qr
                        JOIN ai.messages m ON m.message_id = qr.user_message_id
                        LEFT JOIN ai.question_statuses qs ON qs.status_id = qr.status_id
                        WHERE m.user_id = %s
                          AND qr.client_request_id = %s
                        LIMIT 1
                    """, (user["user_id"], client_request_id))
                    existing = cur.fetchone()
                    if existing:
                        return {
                            "request_id": existing[0],
                            "status": existing[1] or "pending",
                            "idempotent": True,
                        }

                # Obtener o crear conversation
                cur.execute("""
                    SELECT conversation_id FROM ai.conversations
                    WHERE user_id = %s ORDER BY created_at DESC LIMIT 1
                """, (user["user_id"],))
                row = cur.fetchone()
                if row:
                    conv_id = row[0]
                else:
                    cur.execute("""
                        INSERT INTO ai.conversations (user_id) VALUES (%s)
                        RETURNING conversation_id
                    """, (user["user_id"],))
                    conv_id = cur.fetchone()[0]

                # Insertar mensaje del usuario
                cur.execute("""
                    INSERT INTO ai.messages
                        (conversation_id, user_id, role, content)
                    VALUES (%s, %s, 'user', %s)
                    RETURNING message_id
                """, (conv_id, user["user_id"], question))
                msg_id = cur.fetchone()[0]

                # Obtener status_id 'pending'
                cur.execute("""
                    SELECT status_id FROM ai.question_statuses
                    WHERE status_name = 'pending' LIMIT 1
                """)
                row = cur.fetchone()
                status_id = row[0] if row else None

                # Insertar question_request
                cur.execute("""
                    INSERT INTO ai.question_requests
                        (user_message_id, status_id, connectivity_mode, client_request_id)
                    VALUES (%s, %s, %s, %s)
                    RETURNING request_id
                """, (msg_id, status_id, connectivity_mode, client_request_id))
                request_id = cur.fetchone()[0]

        # Recuperar evidencia (fuera de la transacción de escritura)
        evidence_result = self.handle_retrieve(
            {"question": question, "crop": crop, "top_k": 5}, user
        )

        return {
            "request_id": request_id,
            "status": "pending",
            "evidence": evidence_result.get("evidence", []),
            "evidence_status": evidence_result.get("status"),
            "meta": evidence_result.get("meta", {}),
            "idempotent": False,
        }

    # ------------------------------------------------------------------ #
    # GET /api/v2/ai/questions/{id}
    # ------------------------------------------------------------------ #
    def handle_get_question(self, request_id: int, user: dict) -> dict:
        """Devuelve el estado de una pregunta. Solo accesible por su dueño."""
        import psycopg

        with psycopg.connect(self.database_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT qr.request_id, qs.status_name, qr.created_at,
                           qr.processed_at, qr.connectivity_mode,
                           m.content AS question
                    FROM ai.question_requests qr
                    JOIN ai.messages m ON m.message_id = qr.user_message_id
                    LEFT JOIN ai.question_statuses qs ON qs.status_id = qr.status_id
                    WHERE qr.request_id = %s AND m.user_id = %s
                """, (request_id, user["user_id"]))
                row = cur.fetchone()

        if not row:
            return None  # 404

        return {
            "request_id": row[0],
            "status": row[1] or "unknown",
            "created_at": row[2],
            "processed_at": row[3],
            "connectivity_mode": row[4],
            "question": row[5],
        }
