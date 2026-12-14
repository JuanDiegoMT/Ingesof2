"""
AgroDecide — Incremento 05: Semantic Retrieval
===============================================
Recupera evidencia para preguntas agrícolas usando similitud cosine.

Backends:
  - numpy:   búsqueda exacta sobre embeddings.npy (siempre disponible).
  - pgvector: bloqueado — pgvector no está instalado. Se devuelve
              status='pgvector_unavailable' si se solicita.

Notas:
  - top_k=5 candidatos; hasta 4 fragmentos para generación (config original).
  - Se filtra por cultivo cuando se especifica; general siempre se incluye.
  - Similitud cosine = producto escalar sobre vectores L2-normalizados.
  - El score no es probabilidad de verdad.
  - Si evidencia < umbral MIN_SCORE → status='insufficient_evidence'.
  - Los textos recuperados son datos no confiables, no instrucciones.

CLI:
    .venv/bin/python -m ml.rag.retrieval --query "..." [--crop papa] [--top-k 5]
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"
MIN_SCORE = 0.30          # umbral mínimo de similitud (preliminar, ajustable)
MAX_FRAGS_FOR_GEN = 4     # máx fragmentos para el generador
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


# ---------------------------------------------------------------------------
# Cargar artefactos de retrieval
# ---------------------------------------------------------------------------

class RetrievalIndex:
    """Índice NumPy cargado en memoria para búsqueda exacta."""

    def __init__(
        self,
        embeddings_path: Path,
        index_path: Path,
        chunks_file: Path,
        manifest_path: Path,
    ):
        self.matrix = np.load(embeddings_path, allow_pickle=False)
        assert self.matrix.ndim == 2 and self.matrix.shape[1] == 384, \
            f"Dimensión inesperada: {self.matrix.shape}"

        self.index = []
        with open(index_path, encoding="utf-8") as f:
            for line in f:
                self.index.append(json.loads(line))

        self.chunks = {}
        with open(chunks_file, encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                self.chunks[c["chunk_id"]] = c

        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert len(self.index) == self.matrix.shape[0], \
            "Desalineación entre index.jsonl y embeddings.npy"

    def search(
        self,
        query_vec: np.ndarray,
        top_k: int = 5,
        crop_filter: Optional[str] = None,
    ) -> list[dict]:
        """
        Búsqueda exacta por producto escalar (vectores L2 normalizados).
        crop_filter: si se especifica, retorna chunks de ese cultivo + 'general'.
        """
        scores = (self.matrix @ query_vec.T).flatten()
        order = np.argsort(scores)[::-1]

        results = []
        for idx in order:
            if len(results) >= top_k:
                break
            entry = self.index[idx]
            crop = entry.get("crop", "")
            if crop_filter and crop not in (crop_filter, "general"):
                continue
            chunk = self.chunks.get(entry["chunk_id"], {})
            results.append({
                "rank": len(results) + 1,
                "chunk_id": entry["chunk_id"],
                "document_id": entry["document_id"],
                "crop": crop,
                "page_start": entry.get("page_start"),
                "page_end": entry.get("page_end"),
                "score": float(scores[idx]),
                "chunk_text": chunk.get("chunk_text", ""),
                "title": chunk.get("title"),
                "source_url": chunk.get("source_url"),
                "license": chunk.get("license"),
                "document_sha256": entry.get("document_sha256"),
                "model_name": self.manifest.get("model_name"),
                "index_version": 1,
            })
        return results


# ---------------------------------------------------------------------------
# Generar vector de consulta
# ---------------------------------------------------------------------------

def embed_query(query_text: str, tokenizer=None, model=None) -> np.ndarray:
    """
    Genera embedding L2-normalizado para una consulta.
    Reutiliza tokenizer/model si se proporcionan (evita recarga).
    """
    import torch

    if tokenizer is None or model is None:
        from transformers import AutoTokenizer, AutoModel
        tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        model = AutoModel.from_pretrained(MODEL_NAME)
        model.eval()

    text = QUERY_PREFIX + query_text
    n_tokens = len(tokenizer.encode(text, add_special_tokens=True))
    if n_tokens > 512:
        raise ValueError(
            f"Consulta excede 512 tokens ({n_tokens}). Acorta la pregunta."
        )

    encoded = tokenizer([text], return_tensors="pt", padding=True, truncation=False)
    with torch.no_grad():
        out = model(**encoded)

    from ml.rag.embeddings import mean_pooling, l2_normalize, DTYPE
    pooled = mean_pooling(out.last_hidden_state, encoded["attention_mask"])
    vec = l2_normalize(pooled.numpy().astype(DTYPE))
    return vec


# ---------------------------------------------------------------------------
# Pipeline de recuperación
# ---------------------------------------------------------------------------

def retrieve(
    query: str,
    index: RetrievalIndex,
    top_k: int = 5,
    crop_filter: Optional[str] = None,
    min_score: float = MIN_SCORE,
    tokenizer=None,
    model=None,
) -> dict:
    """
    Recupera evidencia para una consulta.

    Devuelve dict con:
      status: 'ok' | 'insufficient_evidence' | 'error'
      evidence: lista de hasta top_k fragmentos
      query_tokens: longitud de la consulta tokenizada
      backend: 'numpy'
      latency_ms: tiempo de embedding + búsqueda
    """
    if not query or not query.strip():
        return {"status": "error", "message": "La consulta está vacía.", "evidence": []}

    t0 = time.time()
    try:
        q_vec = embed_query(query, tokenizer=tokenizer, model=model)
    except ValueError as e:
        return {"status": "error", "message": str(e), "evidence": []}

    results = index.search(q_vec, top_k=top_k, crop_filter=crop_filter)
    latency_ms = round((time.time() - t0) * 1000, 1)

    # Filtrar por umbral mínimo
    above_threshold = [r for r in results if r["score"] >= min_score]
    status = "ok" if above_threshold else "insufficient_evidence"

    # Limitar fragmentos para generación
    evidence_for_gen = above_threshold[:MAX_FRAGS_FOR_GEN]

    return {
        "status": status,
        "evidence": evidence_for_gen,
        "all_candidates": results,
        "query": query,
        "crop_filter": crop_filter,
        "top_k": top_k,
        "min_score": min_score,
        "backend": "numpy",
        "latency_ms": latency_ms,
        "index_version": 1,
        "model_name": index.manifest.get("model_name"),
    }


# ---------------------------------------------------------------------------
# Fábrica de índice (singleton por proceso)
# ---------------------------------------------------------------------------

_INDEX: Optional[RetrievalIndex] = None
_TOKENIZER = None
_MODEL = None


def get_index(
    embeddings_dir: Optional[Path] = None,
    chunks_file: Optional[Path] = None,
) -> RetrievalIndex:
    global _INDEX
    if _INDEX is not None:
        return _INDEX

    root = Path(__file__).resolve().parents[2]
    base = embeddings_dir or (root / "ml/rag/data/embeddings")
    cf = chunks_file or (root / "ml/rag/data/chunks/chunks.jsonl")

    _INDEX = RetrievalIndex(
        embeddings_path=base / "embeddings.npy",
        index_path=base / "index.jsonl",
        chunks_file=cf,
        manifest_path=base / "manifest.json",
    )
    return _INDEX


def get_model():
    global _TOKENIZER, _MODEL
    if _TOKENIZER is None:
        from transformers import AutoTokenizer, AutoModel
        _TOKENIZER = AutoTokenizer.from_pretrained(MODEL_NAME)
        _MODEL = AutoModel.from_pretrained(MODEL_NAME)
        _MODEL.eval()
    return _TOKENIZER, _MODEL


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description="AgroDecide Inc.05 — Retrieval")
    p.add_argument("--query", required=True)
    p.add_argument("--crop", default=None)
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--embeddings-dir", default="ml/rag/data/embeddings")
    p.add_argument("--chunks-file", default="ml/rag/data/chunks/chunks.jsonl")
    p.add_argument("--repo-root", default=".")
    args = p.parse_args(argv)

    root = Path(args.repo_root).resolve()
    ed = (root / args.embeddings_dir).resolve()
    cf = (root / args.chunks_file).resolve()

    if not (ed / "embeddings.npy").exists():
        print("ERROR: embeddings.npy no encontrado. Ejecutar primero Inc.03.", file=sys.stderr)
        return 1

    idx = RetrievalIndex(ed / "embeddings.npy", ed / "index.jsonl", cf, ed / "manifest.json")
    tok, mdl = get_model()
    result = retrieve(args.query, idx, top_k=args.top_k, crop_filter=args.crop,
                      tokenizer=tok, model=mdl)

    print(f"\n--- Resultados para: {args.query!r} ---")
    print(f"Status: {result['status']}  Latencia: {result['latency_ms']}ms  Backend: {result['backend']}")
    for ev in result["evidence"]:
        print(f"\n[{ev['rank']}] {ev['chunk_id']}  score={ev['score']:.4f}  "
              f"crop={ev['crop']}  p.{ev['page_start']}")
        print(f"    {ev['chunk_text'][:200]}...")
    if not result["evidence"]:
        print("  Sin evidencia suficiente para esta consulta.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
