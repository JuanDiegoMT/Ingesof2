"""Extend RAG knowledge tables with corpus metadata for Incremento 04.

Adds external stable IDs (AGR-*), hashes, crop, URL, license and embedding
metadata without modifying or dropping existing columns or constraints.
Creates ai.knowledge_embeddings table as a row-level link between internal
chunk_id and the numpy embedding row, keeping vector storage external until
pgvector is available.

Revision ID: 0005_rag_knowledge_meta
Revises:     0004_runtime_privileges
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_rag_knowledge_meta"
down_revision = "0004_runtime_privileges"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # ai.knowledge_sources — add external_id and crop
    # ------------------------------------------------------------------ #
    op.execute("""
        ALTER TABLE ai.knowledge_sources
            ADD COLUMN IF NOT EXISTS external_id    TEXT UNIQUE,
            ADD COLUMN IF NOT EXISTS crop           TEXT,
            ADD COLUMN IF NOT EXISTS license        TEXT,
            ADD COLUMN IF NOT EXISTS corpus_version TEXT;
    """)

    # ------------------------------------------------------------------ #
    # ai.knowledge_documents — add external_id, sha256, crop, language
    # ------------------------------------------------------------------ #
    op.execute("""
        ALTER TABLE ai.knowledge_documents
            ADD COLUMN IF NOT EXISTS external_id    TEXT UNIQUE,
            ADD COLUMN IF NOT EXISTS sha256         TEXT,
            ADD COLUMN IF NOT EXISTS crop           TEXT,
            ADD COLUMN IF NOT EXISTS language       TEXT,
            ADD COLUMN IF NOT EXISTS page_count     INTEGER,
            ADD COLUMN IF NOT EXISTS source_url     TEXT,
            ADD COLUMN IF NOT EXISTS license        TEXT,
            ADD COLUMN IF NOT EXISTS pipeline_version TEXT;
    """)

    # ------------------------------------------------------------------ #
    # ai.knowledge_chunks — add external chunk_id, page, crop
    # ------------------------------------------------------------------ #
    op.execute("""
        ALTER TABLE ai.knowledge_chunks
            ADD COLUMN IF NOT EXISTS external_chunk_id  TEXT UNIQUE,
            ADD COLUMN IF NOT EXISTS page_start         INTEGER,
            ADD COLUMN IF NOT EXISTS page_end           INTEGER,
            ADD COLUMN IF NOT EXISTS crop               TEXT,
            ADD COLUMN IF NOT EXISTS token_count        INTEGER,
            ADD COLUMN IF NOT EXISTS document_sha256    TEXT,
            ADD COLUMN IF NOT EXISTS pipeline_version   TEXT;
    """)

    # ------------------------------------------------------------------ #
    # ai.knowledge_embeddings — row-level link (no vector column yet;
    # pgvector not available; embed_row_index points to numpy matrix row)
    # ------------------------------------------------------------------ #
    op.execute("""
        CREATE TABLE IF NOT EXISTS ai.knowledge_embeddings (
            embedding_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            chunk_id        BIGINT NOT NULL
                                REFERENCES ai.knowledge_chunks(chunk_id)
                                ON DELETE RESTRICT,
            embed_row_index INTEGER NOT NULL,
            model_name      TEXT    NOT NULL,
            model_revision  TEXT,
            embed_dim       INTEGER NOT NULL DEFAULT 384,
            input_hash      TEXT,
            index_version   INTEGER NOT NULL DEFAULT 1,
            is_active       BOOLEAN NOT NULL DEFAULT TRUE,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT embedding_chunk_model_uniq
                UNIQUE (chunk_id, model_name, index_version)
        );
    """)

    # Grant runtime user read + insert (no delete per separation policy)
    op.execute("""
        GRANT SELECT, INSERT, UPDATE ON ai.knowledge_embeddings TO agro;
        GRANT USAGE, SELECT ON SEQUENCE ai.knowledge_embeddings_embedding_id_seq TO agro;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS ai.knowledge_embeddings;")
    op.execute("""
        ALTER TABLE ai.knowledge_chunks
            DROP COLUMN IF EXISTS external_chunk_id,
            DROP COLUMN IF EXISTS page_start,
            DROP COLUMN IF EXISTS page_end,
            DROP COLUMN IF EXISTS crop,
            DROP COLUMN IF EXISTS token_count,
            DROP COLUMN IF EXISTS document_sha256,
            DROP COLUMN IF EXISTS pipeline_version;
    """)
    op.execute("""
        ALTER TABLE ai.knowledge_documents
            DROP COLUMN IF EXISTS external_id,
            DROP COLUMN IF EXISTS sha256,
            DROP COLUMN IF EXISTS crop,
            DROP COLUMN IF EXISTS language,
            DROP COLUMN IF EXISTS page_count,
            DROP COLUMN IF EXISTS source_url,
            DROP COLUMN IF EXISTS license,
            DROP COLUMN IF EXISTS pipeline_version;
    """)
    op.execute("""
        ALTER TABLE ai.knowledge_sources
            DROP COLUMN IF EXISTS external_id,
            DROP COLUMN IF EXISTS crop,
            DROP COLUMN IF EXISTS license,
            DROP COLUMN IF EXISTS corpus_version;
    """)
