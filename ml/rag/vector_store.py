"""
AgroDecide — Incremento 04: Vector Store
=========================================
Importa documentos, chunks y metadatos de embeddings a PostgreSQL.

Estado de pgvector: NO DISPONIBLE en esta instalación.
  - Las columnas de vector se omiten hasta que pgvector se instale.
  - La tabla ai.knowledge_embeddings almacena la correspondencia
    chunk_id ↔ embed_row_index (fila en embeddings.npy).
  - La búsqueda vectorial se realiza sobre NumPy (ver retrieval.py).
  - Cuando pgvector esté disponible, ejecutar:
      ALTER TABLE ai.knowledge_embeddings ADD COLUMN embedding vector(384);
      UPDATE ai.knowledge_embeddings ke
        SET embedding = ... (desde numpy)
      CREATE INDEX ON ai.knowledge_embeddings
        USING hnsw (embedding vector_cosine_ops);

Para instalar pgvector en Fedora con PostgreSQL 17:
  sudo dnf install pgvector_17  (si está en el repositorio)
  o bien compilar desde https://github.com/pgvector/pgvector

CLI:
    .venv/bin/python -m ml.rag.vector_store [opciones]

Opciones:
    --chunks-file PATH    chunks.jsonl
    --manifest PATH       manifest.json de embeddings
    --metadata-dir PATH   directorio de metadatos
    --dry-run             validar sin escribir en BD
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

import numpy as np


PIPELINE_VERSION = "incremento_04"


# ---------------------------------------------------------------------------
# Conexión
# ---------------------------------------------------------------------------

def _get_conn():
    """Abre conexión usando variables de entorno del proyecto."""
    from pathlib import Path as _P
    env_file = _P(__file__).resolve().parents[2] / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    sys.path.insert(0, str(_P(__file__).resolve().parents[2]))
    from backend.db import connect
    return connect()


# ---------------------------------------------------------------------------
# Importación principal
# ---------------------------------------------------------------------------

def import_corpus(
    chunks_file: Path,
    manifest_path: Path,
    verbose: bool = True,
    dry_run: bool = False,
) -> dict:
    """
    Importa el corpus a PostgreSQL de forma idempotente.
    Devuelve dict con contadores y estado.
    """
    def log(msg):
        if verbose:
            print(msg)

    # Leer manifest de embeddings
    if not manifest_path.exists():
        raise FileNotFoundError(f"manifest.json no encontrado: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Leer chunks
    if not chunks_file.exists():
        raise FileNotFoundError(f"chunks.jsonl no encontrado: {chunks_file}")
    chunks = []
    with open(chunks_file, encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))
    log(f"[vector_store] {len(chunks)} chunks leídos")

    # Leer document manifest
    meta_dir = manifest_path.parent
    doc_manifest_path = meta_dir / "document_manifest.json"
    doc_manifest = json.loads(doc_manifest_path.read_text(encoding="utf-8"))
    doc_meta = {e["document_id"]: e for e in doc_manifest}

    if dry_run:
        log(f"[dry-run] {len(chunks)} chunks validados. Sin escritura en BD.")
        return {"status": "dry_run", "chunks": len(chunks)}

    conn = _get_conn()
    stats = {
        "sources_upserted": 0,
        "documents_upserted": 0,
        "chunks_upserted": 0,
        "embeddings_upserted": 0,
    }

    try:
        with conn:
            cur = conn.cursor()

            # Agrupar chunks por documento
            docs_seen: dict[str, int] = {}  # external_id → db document_id
            sources_seen: dict[str, int] = {}  # external_id → db source_id

            for chunk in chunks:
                doc_id_ext = chunk["document_id"]
                meta = doc_meta.get(doc_id_ext, {})

                # ---- knowledge_sources (1 per unique institution/URL) ----
                source_key = meta.get("source_url") or meta.get("institution") or doc_id_ext
                if source_key not in sources_seen:
                    cur.execute("""
                        INSERT INTO ai.knowledge_sources
                            (source_name, source_url, publisher, external_id, crop, license, corpus_version)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (external_id) DO UPDATE SET
                            source_name = EXCLUDED.source_name,
                            source_url  = EXCLUDED.source_url,
                            publisher   = EXCLUDED.publisher,
                            crop        = EXCLUDED.crop,
                            license     = EXCLUDED.license,
                            corpus_version = EXCLUDED.corpus_version
                        RETURNING source_id
                    """, (
                        meta.get("institution") or doc_id_ext,
                        meta.get("source_url"),
                        meta.get("institution"),
                        source_key,
                        meta.get("crop"),
                        meta.get("license"),
                        PIPELINE_VERSION,
                    ))
                    sources_seen[source_key] = cur.fetchone()[0]
                    stats["sources_upserted"] += 1
                source_id = sources_seen[source_key]

                # ---- knowledge_documents ----
                if doc_id_ext not in docs_seen:
                    cur.execute("""
                        INSERT INTO ai.knowledge_documents
                            (source_id, document_title, content_hash, document_version,
                             external_id, sha256, crop, language, page_count,
                             source_url, license, pipeline_version)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (external_id) DO UPDATE SET
                            document_title   = EXCLUDED.document_title,
                            content_hash     = EXCLUDED.content_hash,
                            sha256           = EXCLUDED.sha256,
                            crop             = EXCLUDED.crop,
                            language         = EXCLUDED.language,
                            page_count       = EXCLUDED.page_count,
                            source_url       = EXCLUDED.source_url,
                            license          = EXCLUDED.license,
                            pipeline_version = EXCLUDED.pipeline_version
                        RETURNING document_id
                    """, (
                        source_id,
                        meta.get("title") or doc_id_ext,
                        chunk.get("document_sha256"),
                        PIPELINE_VERSION,
                        doc_id_ext,
                        chunk.get("document_sha256"),
                        meta.get("crop"),
                        meta.get("language"),
                        meta.get("page_count"),
                        meta.get("source_url"),
                        meta.get("license"),
                        PIPELINE_VERSION,
                    ))
                    docs_seen[doc_id_ext] = cur.fetchone()[0]
                    stats["documents_upserted"] += 1
                db_doc_id = docs_seen[doc_id_ext]

                # ---- knowledge_chunks ----
                cur.execute("""
                    INSERT INTO ai.knowledge_chunks
                        (document_id, chunk_index, chunk_text, content_hash,
                         external_chunk_id, page_start, page_end, crop,
                         token_count, document_sha256, pipeline_version)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (external_chunk_id) DO UPDATE SET
                        chunk_text        = EXCLUDED.chunk_text,
                        content_hash      = EXCLUDED.content_hash,
                        page_start        = EXCLUDED.page_start,
                        page_end          = EXCLUDED.page_end,
                        crop              = EXCLUDED.crop,
                        token_count       = EXCLUDED.token_count,
                        pipeline_version  = EXCLUDED.pipeline_version
                    RETURNING chunk_id
                """, (
                    db_doc_id,
                    chunk["chunk_index"],
                    chunk["chunk_text"],
                    chunk.get("content_hash"),
                    chunk["chunk_id"],
                    chunk.get("page_start"),
                    chunk.get("page_end"),
                    chunk.get("crop"),
                    chunk.get("token_count"),
                    chunk.get("document_sha256"),
                    PIPELINE_VERSION,
                ))
                db_chunk_id = cur.fetchone()[0]
                stats["chunks_upserted"] += 1

                # ---- knowledge_embeddings (row index link) ----
                cur.execute("""
                    INSERT INTO ai.knowledge_embeddings
                        (chunk_id, embed_row_index, model_name, model_revision,
                         embed_dim, input_hash, index_version, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                    ON CONFLICT (chunk_id, model_name, index_version) DO UPDATE SET
                        embed_row_index = EXCLUDED.embed_row_index,
                        input_hash      = EXCLUDED.input_hash,
                        is_active       = TRUE
                """, (
                    db_chunk_id,
                    chunk.get("chunk_index", 0),  # row_index = chunk_index (global)
                    manifest.get("model_name"),
                    manifest.get("model_revision"),
                    manifest.get("embed_dim", 384),
                    manifest.get("input_chunks_sha256"),
                    1,
                ))
                stats["embeddings_upserted"] += 1

            log(f"[vector_store] Upserts completados: {stats}")

    finally:
        conn.close()

    return {"status": "ok", **stats}


# ---------------------------------------------------------------------------
# Verificación de integridad post-importación
# ---------------------------------------------------------------------------

def verify_import(metadata_dir: Path, verbose: bool = True) -> dict:
    """Verifica conteos en BD vs corpus esperado."""
    def log(msg):
        if verbose:
            print(msg)

    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM ai.knowledge_sources")
        n_sources = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM ai.knowledge_documents")
        n_docs = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM ai.knowledge_chunks")
        n_chunks = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM ai.knowledge_embeddings WHERE is_active")
        n_emb = cur.fetchone()[0]
        # Check no orphans
        cur.execute("""
            SELECT COUNT(*) FROM ai.knowledge_chunks kc
            LEFT JOIN ai.knowledge_embeddings ke ON ke.chunk_id = kc.chunk_id
            WHERE ke.chunk_id IS NULL
        """)
        orphan_chunks = cur.fetchone()[0]
    finally:
        conn.close()

    result = {
        "sources": n_sources,
        "documents": n_docs,
        "chunks": n_chunks,
        "active_embeddings": n_emb,
        "orphan_chunks_no_embedding": orphan_chunks,
        "chunks_match_baseline": n_chunks == 4459,
        "docs_match_baseline": n_docs == 15,
    }
    log(f"[verify] {result}")
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description="AgroDecide Inc.04 — Vector Store Import")
    p.add_argument("--chunks-file", default="ml/rag/data/chunks/chunks.jsonl")
    p.add_argument("--manifest", default="ml/rag/data/embeddings/manifest.json")
    p.add_argument("--metadata-dir", default="ml/rag/data/metadata")
    p.add_argument("--repo-root", default=".")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)

    root = Path(args.repo_root).resolve()
    try:
        result = import_corpus(
            chunks_file=(root / args.chunks_file).resolve(),
            manifest_path=(root / args.manifest).resolve(),
            verbose=not args.quiet,
            dry_run=args.dry_run,
        )
        if not args.dry_run:
            verify_import((root / args.metadata_dir).resolve(), verbose=not args.quiet)
        print(json.dumps(result, indent=2))
        return 0
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        import traceback; traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
