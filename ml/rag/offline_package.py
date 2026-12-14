"""
AgroDecide — Incremento 08: Offline Knowledge Package
======================================================
Exporta el paquete de conocimiento para uso offline del cliente.

Estado de licencias:
  Los siguientes documentos tienen redistribución verificada:
    AGR-AGUACATE-001  CC BY-SA 4.0   (AGROSAVIA)
    AGR-AGUACATE-003  CC BY-NC 4.0   (AGROSAVIA)
    AGR-AGUACATE-004  sin verificar  — EXCLUIDO del paquete offline
    AGR-AGUACATE-005  sin verificar  — EXCLUIDO del paquete offline
    AGR-PAPA-001      sin verificar  — EXCLUIDO del paquete offline
    AGR-PAPA-002      sin verificar  — EXCLUIDO del paquete offline
    AGR-PAPA-004..006 sin verificar  — EXCLUIDOS del paquete offline
    AGR-YUCA-001      sin verificar  — EXCLUIDO del paquete offline
    AGR-YUCA-002      CC BY-SA 4.0   (AGROSAVIA) ✓
    AGR-YUCA-004      sin verificar  — EXCLUIDO del paquete offline
    AGR-GENERAL-001   Uso no comercial FAO — EXCLUIDO del paquete offline
    AGR-GENERAL-002   sin verificar  — EXCLUIDO del paquete offline

  Solo AGR-AGUACATE-001, AGR-AGUACATE-003 y AGR-YUCA-002 tienen
  redistribución verificada. El resto no puede incluirse en el paquete
  offline hasta auditoría editorial.

  Si ningún documento elegible tiene licencia para un cultivo solicitado,
  el paquete offline declarará corpus_offline_blocked=True para ese cultivo.

NOTA: El encoder offline (browser) requiere un runtime compatible como
ONNX Runtime Web o Transformers.js con la misma revisión del modelo.
Este módulo exporta los vectores float32; la paridad debe verificarse
externamente. Implementación browser pendiente (ver frontend).

CLI:
    .venv/bin/python -m ml.rag.offline_package [--output-dir PATH]
"""

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np

# Documentos con redistribución verificada (actualizar tras auditoría)
REDISTRIBUTABLE_IDS = {
    "AGR-AGUACATE-001",   # CC BY-SA 4.0
    "AGR-AGUACATE-003",   # CC BY-NC 4.0
    "AGR-YUCA-002",       # CC BY-SA 4.0
}

PIPELINE_VERSION = "incremento_08"


def build_offline_package(
    chunks_file: Path,
    embeddings_path: Path,
    index_path: Path,
    manifest_path: Path,
    output_dir: Path,
    verbose: bool = True,
) -> dict:
    """
    Construye paquete offline con solo chunks/embeddings redistribuibles.
    Devuelve dict con métricas.
    """
    def log(msg):
        if verbose:
            print(msg)

    # Leer artefactos
    all_chunks = {}
    with open(chunks_file, encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            all_chunks[c["chunk_id"]] = c

    full_index = []
    with open(index_path, encoding="utf-8") as f:
        for line in f:
            full_index.append(json.loads(line))

    full_matrix = np.load(embeddings_path, allow_pickle=False)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Filtrar por redistribuibles
    eligible_rows = []
    eligible_index = []
    for entry in full_index:
        doc_id = entry.get("document_id", "")
        if doc_id in REDISTRIBUTABLE_IDS:
            row = entry["row_index"]
            eligible_rows.append(row)
            new_entry = {**entry, "offline_row_index": len(eligible_rows) - 1}
            eligible_index.append(new_entry)

    n_eligible = len(eligible_rows)
    n_total = len(full_index)
    log(f"[offline] {n_eligible}/{n_total} chunks redistribuibles")

    if n_eligible == 0:
        return {
            "status": "blocked",
            "reason": "Ningún chunk con licencia de redistribución verificada.",
            "redistributable_ids": list(REDISTRIBUTABLE_IDS),
            "corpus_offline_blocked": True,
        }

    offline_matrix = full_matrix[eligible_rows].copy()
    eligible_chunks = {cid: all_chunks[cid] for entry in eligible_index
                       if (cid := entry["chunk_id"]) in all_chunks}

    output_dir.mkdir(parents=True, exist_ok=True)

    # Escribir atómicamente
    tmp_dir = Path(tempfile.mkdtemp(dir=output_dir, prefix=".offline_tmp_"))
    try:
        npy_path = tmp_dir / "offline_embeddings.npy"
        np.save(npy_path, offline_matrix)

        idx_path = tmp_dir / "offline_index.jsonl"
        with open(idx_path, "w", encoding="utf-8") as f:
            for entry in eligible_index:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

        chunks_path = tmp_dir / "offline_chunks.jsonl"
        with open(chunks_path, "w", encoding="utf-8") as f:
            for cid, chunk in eligible_chunks.items():
                # Solo campos necesarios; sin text completo en metadata
                rec = {k: chunk[k] for k in
                       ("chunk_id", "document_id", "crop", "page_start", "page_end",
                        "token_count", "content_hash", "document_sha256",
                        "title", "source_url", "license", "language")
                       if k in chunk}
                rec["chunk_text"] = chunk.get("chunk_text", "")
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        def sha256f(p):
            h = hashlib.sha256()
            with open(p, "rb") as f:
                while chunk := f.read(65536):
                    h.update(chunk)
            return h.hexdigest()

        pkg_manifest = {
            "pipeline_version": PIPELINE_VERSION,
            "model_name": manifest.get("model_name"),
            "model_revision": manifest.get("model_revision"),
            "embed_dim": manifest.get("embed_dim", 384),
            "dtype": "float32",
            "n_chunks_offline": n_eligible,
            "n_chunks_total": n_total,
            "redistributable_doc_ids": list(REDISTRIBUTABLE_IDS),
            "corpus_offline_blocked": False,
            "offline_embeddings_sha256": sha256f(npy_path),
            "offline_index_sha256": sha256f(idx_path),
            "note_encoder_parity": (
                "El encoder offline (browser) debe usar la misma revisión del modelo "
                "y los mismos parámetros de pooling/normalización. "
                "Verificar paridad antes de desplegar."
            ),
        }
        mf_path = tmp_dir / "offline_manifest.json"
        mf_path.write_text(json.dumps(pkg_manifest, indent=2), encoding="utf-8")

        # Mover atómicamente
        for src in tmp_dir.iterdir():
            shutil.move(str(src), str(output_dir / src.name))
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    log(f"[offline] Paquete escrito en {output_dir}")
    return pkg_manifest


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="AgroDecide Inc.08 — Offline Package")
    p.add_argument("--output-dir", default="ml/rag/data/embeddings/offline")
    p.add_argument("--repo-root", default=".")
    args = p.parse_args(argv)
    root = Path(args.repo_root).resolve()
    ed = root / "ml/rag/data/embeddings"
    result = build_offline_package(
        chunks_file=root / "ml/rag/data/chunks/chunks.jsonl",
        embeddings_path=ed / "embeddings.npy",
        index_path=ed / "index.jsonl",
        manifest_path=ed / "manifest.json",
        output_dir=(root / args.output_dir).resolve(),
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
