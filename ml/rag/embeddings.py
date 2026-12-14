"""
AgroDecide — Incremento 03: Embedding Generation
=================================================
Genera embeddings float32 de 384 dimensiones para todos los chunks del corpus
usando intfloat/multilingual-e5-small con mean pooling y normalización L2.

Contrato:
  - Prefijo "passage: " en texto almacenado; "query: " para consultas.
  - Mean pooling en last_hidden_state con attention_mask (excluye padding).
  - L2 normalization. Verificación de dimensión, finitud y norma ≈ 1.
  - Sin truncamiento: fallo explícito si algún chunk excede 512 tokens.
  - float32, eval mode, sin gradientes, CPU.

CLI:
    .venv/bin/python -m ml.rag.embeddings [opciones]

Opciones:
    --chunks-file PATH    JSONL de chunks (default: ml/rag/data/chunks/chunks.jsonl)
    --output-dir PATH     Directorio de salida (default: ml/rag/data/embeddings)
    --metadata-dir PATH   Directorio de metadatos (default: ml/rag/data/metadata)
    --config PATH         config.yaml (default: ml/rag/config.yaml)
    --batch-size INT      Tamaño de lote (default: 16)
    --local-only          No intentar descarga de red (usar caché local)
    --reuse               Reutilizar salida existente si hashes coinciden
    --dry-run             Validar entrada sin generar embeddings

Códigos de salida:
    0  Éxito
    1  Error fatal
    2  Completado con advertencias
    3  Dry-run / reutilización sin cambios
"""

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

import numpy as np
import yaml

MODEL_NAME = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
EMBED_DIM = 384
DTYPE = np.float32
NORM_TOL = 1e-5
MODEL_MAX_TOKENS = 512
PASSAGE_PREFIX = "passage: "
QUERY_PREFIX = "query: "


# ---------------------------------------------------------------------------
# Tokenizer + Model
# ---------------------------------------------------------------------------

def load_model_and_tokenizer(model_name: str, local_only: bool = False):
    """
    Carga tokenizer y modelo. Si local_only=True, falla en lugar de descargar.
    Devuelve (tokenizer, model).
    """
    try:
        import torch
        from transformers import AutoTokenizer, AutoModel
    except ImportError as e:
        raise RuntimeError(f"Dependencia faltante: {e}. Ejecutar: .venv/bin/pip install torch transformers") from e

    kwargs = {"local_files_only": local_only} if local_only else {}
    tok = AutoTokenizer.from_pretrained(model_name, **kwargs)
    model = AutoModel.from_pretrained(
        model_name,
        trust_remote_code=False,
        **kwargs,
    )
    model.eval()
    return tok, model


# ---------------------------------------------------------------------------
# Preparar texto
# ---------------------------------------------------------------------------

def prepare_passage(text: str) -> str:
    """Añade prefijo passage: al texto de un chunk."""
    return PASSAGE_PREFIX + text


def prepare_query(text: str) -> str:
    """Añade prefijo query: a una consulta."""
    return QUERY_PREFIX + text


# ---------------------------------------------------------------------------
# Verificar límite sin truncamiento
# ---------------------------------------------------------------------------

def verify_no_truncation(tokenizer, texts: list[str], chunk_ids: list[str]) -> None:
    """
    Verifica que ningún texto exceda MODEL_MAX_TOKENS.
    Lanza RuntimeError con ID y longitud si alguno excede.
    """
    for text, cid in zip(texts, chunk_ids):
        ids = tokenizer.encode(text, add_special_tokens=True)
        if len(ids) > MODEL_MAX_TOKENS:
            raise RuntimeError(
                f"Chunk {cid!r} excede {MODEL_MAX_TOKENS} tokens "
                f"(tiene {len(ids)}). No se trunca. Revisar pipeline."
            )


# ---------------------------------------------------------------------------
# Mean pooling
# ---------------------------------------------------------------------------

def mean_pooling(last_hidden_state, attention_mask):
    """
    Mean pooling excluyendo tokens de padding.
    last_hidden_state: (B, T, D)
    attention_mask:    (B, T)
    Retorna: (B, D) float32
    """
    import torch
    mask = attention_mask.unsqueeze(-1).float()           # (B, T, 1)
    summed = (last_hidden_state * mask).sum(dim=1)        # (B, D)
    counts = mask.sum(dim=1).clamp(min=1e-9)             # (B, 1)
    return (summed / counts).float()


# ---------------------------------------------------------------------------
# Normalización L2
# ---------------------------------------------------------------------------

def l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """Normaliza cada fila al vector unitario L2. Input/output: (N, D) float32."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.where(norms < 1e-12, 1.0, norms)
    return (vectors / norms).astype(DTYPE)


# ---------------------------------------------------------------------------
# Validación de embeddings
# ---------------------------------------------------------------------------

def validate_embeddings(matrix: np.ndarray, label: str = "") -> list[str]:
    """
    Verifica dimensión, dtype, finitud y norma ≈ 1.
    Devuelve lista de advertencias (vacía si todo OK).
    """
    warnings = []
    if matrix.shape[1] != EMBED_DIM:
        warnings.append(f"{label}: dimensión {matrix.shape[1]} ≠ {EMBED_DIM}")
    if matrix.dtype != DTYPE:
        warnings.append(f"{label}: dtype {matrix.dtype} ≠ float32")
    nan_count = int(np.isnan(matrix).any(axis=1).sum())
    inf_count = int(np.isinf(matrix).any(axis=1).sum())
    if nan_count:
        warnings.append(f"{label}: {nan_count} vectores con NaN")
    if inf_count:
        warnings.append(f"{label}: {inf_count} vectores con Inf")
    norms = np.linalg.norm(matrix, axis=1)
    off_norm = int(np.sum(np.abs(norms - 1.0) > NORM_TOL))
    if off_norm:
        warnings.append(f"{label}: {off_norm} vectores con norma fuera de tolerancia ({NORM_TOL})")
    return warnings


# ---------------------------------------------------------------------------
# Hash de archivo
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Generar embeddings para un lote de textos
# ---------------------------------------------------------------------------

def embed_batch(tokenizer, model, texts: list[str]) -> np.ndarray:
    """
    Tokeniza y ejecuta inferencia en un lote. Sin truncamiento.
    Devuelve array (len(texts), EMBED_DIM) float32 normalizado.
    """
    import torch

    encoded = tokenizer(
        texts,
        return_tensors="pt",
        padding=True,
        truncation=False,
    )
    with torch.no_grad():
        output = model(**encoded)

    pooled = mean_pooling(output.last_hidden_state, encoded["attention_mask"])
    vectors = pooled.numpy().astype(DTYPE)
    return l2_normalize(vectors)


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------

def run_embeddings(
    chunks_file: Path,
    output_dir: Path,
    metadata_dir: Path,
    config_path: Path,
    batch_size: int = 16,
    local_only: bool = False,
    reuse: bool = False,
    dry_run: bool = False,
    verbose: bool = True,
) -> int:
    """
    Lee chunks.jsonl y genera embeddings.npy + index.jsonl + manifest.json.
    Devuelve código de salida: 0, 1, 2 ó 3.
    """
    warnings_list: list[str] = []

    def log(msg: str) -> None:
        if verbose:
            print(msg)

    # ------------------------------------------------------------------
    # 1. Config
    # ------------------------------------------------------------------
    if not config_path.exists():
        print(f"ERROR: config no encontrado: {config_path}", file=sys.stderr)
        return 1
    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    model_name = config.get("embedding_model", MODEL_NAME)
    log(f"[config] model={model_name}  dim={EMBED_DIM}  batch_size={batch_size}")

    # ------------------------------------------------------------------
    # 2. Leer chunks
    # ------------------------------------------------------------------
    if not chunks_file.exists():
        print(f"ERROR: chunks.jsonl no encontrado: {chunks_file}", file=sys.stderr)
        return 1

    chunks = []
    with open(chunks_file, encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))
    log(f"[chunks] {len(chunks)} chunks leídos de {chunks_file}")

    if not chunks:
        print("ERROR: chunks.jsonl está vacío", file=sys.stderr)
        return 1

    # Verificar IDs únicos
    chunk_ids = [c["chunk_id"] for c in chunks]
    if len(chunk_ids) != len(set(chunk_ids)):
        print("ERROR: chunk_ids duplicados en entrada", file=sys.stderr)
        return 1

    # Hash del input para idempotencia
    input_hash = sha256_file(chunks_file)
    log(f"[input] SHA-256 chunks.jsonl: {input_hash[:16]}...")

    # ------------------------------------------------------------------
    # 3. Verificar reutilización
    # ------------------------------------------------------------------
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    embeddings_path = output_dir / "embeddings.npy"
    index_path = output_dir / "index.jsonl"

    if reuse and manifest_path.exists() and embeddings_path.exists() and index_path.exists():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            if (existing.get("input_chunks_sha256") == input_hash and
                    existing.get("model_name") == model_name and
                    existing.get("model_revision") == MODEL_REVISION):
                log("[reutilización] Artefactos válidos encontrados. Sin recomputar.")
                return 3
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 4. Cargar modelo
    # ------------------------------------------------------------------
    if dry_run:
        log(f"\n[dry-run] {len(chunks)} chunks validados. Sin generación.")
        return 3

    log(f"[modelo] Cargando '{model_name}' (local_only={local_only})...")
    t0 = time.time()
    try:
        tokenizer, model = load_model_and_tokenizer(model_name, local_only=local_only)
    except RuntimeError as e:
        print(f"ERROR FATAL: {e}", file=sys.stderr)
        return 1
    t_load = time.time() - t0
    log(f"[modelo] Cargado en {t_load:.1f}s")

    # ------------------------------------------------------------------
    # 5. Verificar límite 512 tokens sobre muestra + primeros chunks
    # ------------------------------------------------------------------
    log("[validación] Verificando límite de tokens...")
    sample_ids = chunk_ids[:min(50, len(chunk_ids))]
    sample_chunks = {c["chunk_id"]: c for c in chunks[:50]}
    sample_texts = [prepare_passage(sample_chunks[cid]["chunk_text"]) for cid in sample_ids]
    try:
        verify_no_truncation(tokenizer, sample_texts, sample_ids)
    except RuntimeError as e:
        print(f"ERROR FATAL: {e}", file=sys.stderr)
        return 1

    # ------------------------------------------------------------------
    # 6. Inferencia en lotes
    # ------------------------------------------------------------------
    log(f"[inferencia] {len(chunks)} chunks en lotes de {batch_size}...")
    t1 = time.time()
    all_embeddings: list[np.ndarray] = []
    over_limit: list[str] = []

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i: i + batch_size]
        texts = [prepare_passage(c["chunk_text"]) for c in batch]
        ids_batch = [c["chunk_id"] for c in batch]

        # Verificar límite para este lote
        for text, cid in zip(texts, ids_batch):
            tok_len = len(tokenizer.encode(text, add_special_tokens=True))
            if tok_len > MODEL_MAX_TOKENS:
                over_limit.append(f"{cid} ({tok_len} tokens)")

        try:
            vecs = embed_batch(tokenizer, model, texts)
        except Exception as e:
            print(f"ERROR en lote {i//batch_size}: {e}", file=sys.stderr)
            return 1

        all_embeddings.append(vecs)
        if verbose and (i // batch_size) % 20 == 0:
            pct = (i + len(batch)) / len(chunks) * 100
            print(f"  {i + len(batch)}/{len(chunks)} ({pct:.0f}%)")

    t_infer = time.time() - t1

    if over_limit:
        for ol in over_limit:
            print(f"ERROR: chunk excede 512 tokens: {ol}", file=sys.stderr)
        return 1

    matrix = np.vstack(all_embeddings).astype(DTYPE)
    log(f"[inferencia] Completada en {t_infer:.1f}s — throughput: {len(chunks)/t_infer:.1f} chunks/s")
    log(f"[matriz] shape={matrix.shape}  dtype={matrix.dtype}")

    # ------------------------------------------------------------------
    # 7. Validar embeddings
    # ------------------------------------------------------------------
    val_warnings = validate_embeddings(matrix, "corpus")
    warnings_list.extend(val_warnings)
    norms = np.linalg.norm(matrix, axis=1)
    log(f"[validación] norma min={norms.min():.6f}  max={norms.max():.6f}  "
        f"NaN={int(np.isnan(matrix).sum())}  Inf={int(np.isinf(matrix).sum())}")

    # ------------------------------------------------------------------
    # 8. Publicación atómica
    # ------------------------------------------------------------------
    t2 = time.time()

    # embeddings.npy
    tmp_npy = output_dir / ".embeddings_tmp.npy"
    np.save(tmp_npy, matrix)
    embeddings_sha256 = sha256_file(tmp_npy)

    # index.jsonl — correspondencia fila ↔ chunk
    tmp_idx = output_dir / ".index_tmp.jsonl"
    with open(tmp_idx, "w", encoding="utf-8") as f:
        for row_idx, chunk in enumerate(chunks):
            record = {
                "row_index": row_idx,
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["document_id"],
                "crop": chunk["crop"],
                "page_start": chunk["page_start"],
                "page_end": chunk["page_end"],
                "content_hash": chunk["content_hash"],
                "document_sha256": chunk["document_sha256"],
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    index_sha256 = sha256_file(tmp_idx)

    # manifest.json
    import transformers as _tf, tokenizers as _tk
    manifest = {
        "model_name": model_name,
        "model_revision": MODEL_REVISION,
        "tokenizer_class": type(tokenizer).__name__,
        "embed_dim": EMBED_DIM,
        "dtype": "float32",
        "passage_prefix": PASSAGE_PREFIX,
        "pooling": "mean_last_hidden_state_with_attention_mask",
        "normalization": "L2",
        "n_chunks": len(chunks),
        "input_chunks_sha256": input_hash,
        "embeddings_sha256": embeddings_sha256,
        "index_sha256": index_sha256,
        "transformers_version": _tf.__version__,
        "tokenizers_version": _tk.__version__,
        "pipeline_version": "incremento_03",
    }
    tmp_mf = output_dir / ".manifest_tmp.json"
    tmp_mf.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Validar antes de publicar: cargar y verificar npy sin pickle
    test_matrix = np.load(tmp_npy, allow_pickle=False)
    assert test_matrix.shape == matrix.shape, "Verificación npy falló"
    assert test_matrix.dtype == DTYPE, "dtype npy falló"

    # Mover atómicamente
    import shutil
    shutil.move(str(tmp_npy), str(embeddings_path))
    shutil.move(str(tmp_idx), str(index_path))
    shutil.move(str(tmp_mf), str(manifest_path))

    t_persist = time.time() - t2
    log(f"[persistencia] Completada en {t_persist:.1f}s")
    log(f"[artefactos] embeddings.npy  ({matrix.nbytes / 1e6:.1f} MB)")
    log(f"[artefactos] index.jsonl  manifest.json")

    # ------------------------------------------------------------------
    # 9. Reporte
    # ------------------------------------------------------------------
    report = {
        "pipeline_version": "incremento_03",
        "model": {
            "name": model_name,
            "revision": MODEL_REVISION,
            "embed_dim": EMBED_DIM,
            "dtype": "float32",
            "passage_prefix": PASSAGE_PREFIX,
        },
        "counts": {
            "chunks_input": len(chunks),
            "embeddings_output": matrix.shape[0],
            "over_limit_chunks": len(over_limit),
        },
        "norms": {
            "min": float(norms.min()),
            "max": float(norms.max()),
            "mean": float(norms.mean()),
        },
        "quality": {
            "nan_count": int(np.isnan(matrix).sum()),
            "inf_count": int(np.isinf(matrix).sum()),
            "warnings": val_warnings,
        },
        "timing_seconds": {
            "model_load": round(t_load, 2),
            "inference": round(t_infer, 2),
            "persistence": round(t_persist, 2),
            "throughput_chunks_per_sec": round(len(chunks) / t_infer, 1),
        },
        "artifacts": {
            "embeddings_path": str(embeddings_path),
            "index_path": str(index_path),
            "manifest_path": str(manifest_path),
            "embeddings_sha256": embeddings_sha256,
            "index_sha256": index_sha256,
            "size_bytes": int(embeddings_path.stat().st_size),
        },
        "warnings": warnings_list,
    }

    report_path = metadata_dir / "embedding_report.json"
    tmp_rp = metadata_dir / ".embedding_report_tmp.json"
    tmp_rp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.move(str(tmp_rp), str(report_path))
    log(f"[reporte] escrito en {report_path}")

    # ------------------------------------------------------------------
    # 10. Resumen
    # ------------------------------------------------------------------
    log("\n" + "=" * 60)
    log("RESUMEN EMBEDDINGS")
    log("=" * 60)
    log(f"  Chunks procesados:   {matrix.shape[0]}")
    log(f"  Dimensión:           {matrix.shape[1]}")
    log(f"  NaN / Inf:           {int(np.isnan(matrix).sum())} / {int(np.isinf(matrix).sum())}")
    log(f"  Norma min/max:       {norms.min():.6f} / {norms.max():.6f}")
    log(f"  Tiempo inferencia:   {t_infer:.1f}s ({len(chunks)/t_infer:.1f} chunks/s)")
    log(f"  Tamaño .npy:         {matrix.nbytes/1e6:.1f} MB")
    if warnings_list:
        log(f"\nADVERTENCIAS: {warnings_list}")

    return 2 if warnings_list else 0


# ---------------------------------------------------------------------------
# Consulta semántica rápida (smoke test)
# ---------------------------------------------------------------------------

def semantic_query(
    query_text: str,
    embeddings_path: Path,
    index_path: Path,
    chunks_file: Path,
    top_k: int = 3,
    local_only: bool = False,
) -> list[dict]:
    """
    Ejecuta búsqueda cosine por producto escalar (vectores normalizados).
    Devuelve top_k resultados con chunk_id, document_id, page, score y fragmento.
    """
    matrix = np.load(embeddings_path, allow_pickle=False)

    index = []
    with open(index_path, encoding="utf-8") as f:
        for line in f:
            index.append(json.loads(line))

    chunks_by_id = {}
    with open(chunks_file, encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            chunks_by_id[c["chunk_id"]] = c

    tokenizer, model = load_model_and_tokenizer(MODEL_NAME, local_only=local_only)
    import torch
    text = prepare_query(query_text)
    encoded = tokenizer([text], return_tensors="pt", padding=True, truncation=False)
    with torch.no_grad():
        out = model(**encoded)
    pooled = mean_pooling(out.last_hidden_state, encoded["attention_mask"])
    q_vec = l2_normalize(pooled.numpy().astype(DTYPE))

    scores = (matrix @ q_vec.T).flatten()
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    for idx in top_indices:
        entry = index[idx]
        chunk = chunks_by_id.get(entry["chunk_id"], {})
        results.append({
            "rank": len(results) + 1,
            "chunk_id": entry["chunk_id"],
            "document_id": entry["document_id"],
            "crop": entry["crop"],
            "page_start": entry["page_start"],
            "score": float(scores[idx]),
            "text_snippet": chunk.get("chunk_text", "")[:200],
        })
    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AgroDecide Inc.03 — Embedding Generation")
    p.add_argument("--chunks-file", default="ml/rag/data/chunks/chunks.jsonl")
    p.add_argument("--output-dir", default="ml/rag/data/embeddings")
    p.add_argument("--metadata-dir", default="ml/rag/data/metadata")
    p.add_argument("--config", default="ml/rag/config.yaml")
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--local-only", action="store_true")
    p.add_argument("--reuse", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--repo-root", default=".")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.repo_root).resolve()
    return run_embeddings(
        chunks_file=(root / args.chunks_file).resolve(),
        output_dir=(root / args.output_dir).resolve(),
        metadata_dir=(root / args.metadata_dir).resolve(),
        config_path=(root / args.config).resolve(),
        batch_size=args.batch_size,
        local_only=args.local_only,
        reuse=args.reuse,
        dry_run=args.dry_run,
        verbose=not args.quiet,
    )


if __name__ == "__main__":
    sys.exit(main())
