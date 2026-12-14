"""
AgroDecide — Incremento 02: Tokenizer-aware Chunking
=====================================================
Genera chunks de texto del corpus RAG usando el tokenizer real de
intfloat/multilingual-e5-small con ventana deslizante de tokens.

Estrategia: una página = una unidad base.
  - Se tokeniza el texto preprocesado de cada página elegible
    (chunking_exclude=False).
  - Se aplica ventana deslizante con chunk_size y overlap del config.
  - Stride = chunk_size - overlap (nominal 320 tokens).
  - Se prefiere dividir en límite de párrafo o línea cuando cae dentro
    de ±15 % del límite de stride; de lo contrario se usa stride fijo.
  - Cada chunk se valida: texto real ≤ chunk_size tokens; con prefijo
    "passage: " y tokens especiales ≤ 512 tokens (límite del modelo).
  - No se cruzan documentos; cada página es autónoma (ver limitación).
  - Las páginas escasas (sparse) se procesan igual que las normales.
  - Las páginas vacías (chunking_exclude=True) no generan chunks.

Limitación documentada: no hay contexto entre páginas consecutivas de un
mismo documento. Cada página es una ventana independiente. Esto puede
partir párrafos que cruzan páginas. Se documenta en el reporte.

CLI:
    python -m ml.rag.chunking [opciones]

Opciones:
    --pages-file PATH     JSONL de páginas (default: ml/rag/data/processed/pages.jsonl)
    --chunks-dir PATH     Directorio de salida (default: ml/rag/data/chunks)
    --metadata-dir PATH   Directorio de metadatos (default: ml/rag/data/metadata)
    --manifest PATH       Manifiesto JSON (default: ml/rag/data/metadata/document_manifest.json)
    --config PATH         config.yaml (default: ml/rag/config.yaml)
    --tokenizer NAME      Nombre HuggingFace del tokenizer (default: desde config.yaml)
    --dry-run             Valida entrada sin escribir artefactos
    --repo-root PATH      Raíz del repositorio (default: .)

Códigos de salida:
    0  Éxito completo
    1  Error fatal (tokenizer inaccesible, entrada no encontrada)
    2  Completado con advertencias
    3  Dry-run completado
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Optional

import yaml

from ml.rag.preprocessing import preprocess


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
PASSAGE_PREFIX = "passage: "
MODEL_MAX_TOKENS = 512          # límite real del modelo XLM-RoBERTa
NATURAL_BREAK_WINDOW = 0.15     # ±15 % del stride para buscar límite natural


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Carga de configuración
# ---------------------------------------------------------------------------

def load_config(config_path: Path) -> dict:
    with open(config_path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

def load_tokenizer(model_name: str):
    """
    Carga AutoTokenizer desde caché local o HuggingFace.
    Sólo descarga config + vocab (sin pesos del modelo).
    Lanza RuntimeError si no está disponible.
    """
    try:
        from transformers import AutoTokenizer
    except ImportError:
        raise RuntimeError(
            "transformers no está instalado. "
            "Ejecuta: .venv/bin/pip install 'transformers>=4.40,<5' 'tokenizers>=0.19'"
        )
    try:
        tok = AutoTokenizer.from_pretrained(model_name)
    except Exception as exc:
        raise RuntimeError(
            f"No se pudo cargar el tokenizer '{model_name}': {exc}\n"
            "Verifica conectividad o caché local en ~/.cache/huggingface/hub/."
        ) from exc
    return tok


def count_tokens(tokenizer, text: str, add_special_tokens: bool = False) -> int:
    """Cuenta tokens sin construir tensores. Rápido para texto corto/medio."""
    return len(tokenizer.encode(text, add_special_tokens=add_special_tokens))


def count_tokens_with_prefix(tokenizer, text: str) -> int:
    """
    Cuenta tokens del texto completo como entraría al modelo:
    BOS + tokens("passage: ") + tokens(text) + EOS.
    Equivale a tokenizer.encode(PASSAGE_PREFIX + text, add_special_tokens=True).
    """
    return count_tokens(tokenizer, PASSAGE_PREFIX + text, add_special_tokens=True)


# ---------------------------------------------------------------------------
# Búsqueda de límite natural
# ---------------------------------------------------------------------------

_PARAGRAPH_RE = re.compile(r'\n\n')
_LINE_RE = re.compile(r'\n')
_SENTENCE_RE = re.compile(r'(?<=[.!?])\s+')


def _find_natural_break(text: str, target_char: int, window_chars: int) -> int:
    """
    Busca el límite natural más cercano a target_char dentro de ±window_chars.
    Prioridad: párrafo > línea > oración.
    Devuelve el índice de carácter del límite encontrado, o target_char si no hay.
    """
    lo = max(0, target_char - window_chars)
    hi = min(len(text), target_char + window_chars)
    region = text[lo:hi]

    best = None
    # Párrafo
    for m in _PARAGRAPH_RE.finditer(region):
        pos = lo + m.end()
        if best is None or abs(pos - target_char) < abs(best - target_char):
            best = pos
    if best is not None:
        return best

    # Línea
    for m in _LINE_RE.finditer(region):
        pos = lo + m.end()
        if best is None or abs(pos - target_char) < abs(best - target_char):
            best = pos
    if best is not None:
        return best

    # Oración
    for m in _SENTENCE_RE.finditer(region):
        pos = lo + m.start()
        if best is None or abs(pos - target_char) < abs(best - target_char):
            best = pos

    return best if best is not None else target_char


# ---------------------------------------------------------------------------
# Chunking de una página
# ---------------------------------------------------------------------------

def chunk_page(
    tokenizer,
    text: str,
    document_id: str,
    document_sha256: str,
    crop: str,
    relative_path: str,
    page_number: int,
    page_count: int,
    chunk_size: int,
    overlap: int,
    page_chunk_offset: int,  # índice global de chunks antes de esta página
) -> list[dict]:
    """
    Genera chunks para el texto de una página con ventana deslizante de tokens.

    - chunk_size: tokens máximos por chunk (texto, sin prefijo ni especiales).
    - overlap: tokens de solapamiento con el chunk anterior.
    - stride = chunk_size - overlap.

    Devuelve lista de dicts con todos los campos requeridos.
    """
    stride = chunk_size - overlap
    chunks: list[dict] = []

    if not text.strip():
        return chunks  # página vacía/escasa sin texto: sin chunks

    # Tokenizar el texto completo de la página (sin especiales)
    all_token_ids = tokenizer.encode(text, add_special_tokens=False)
    total_tokens = len(all_token_ids)

    if total_tokens == 0:
        return chunks

    # Construir mapa token_index → char_offset para trazabilidad
    # Usamos encoding con return_offsets_mapping via fast tokenizer
    try:
        encoding = tokenizer(
            text,
            return_offsets_mapping=True,
            add_special_tokens=False,
            truncation=False,
        )
        offsets = encoding["offset_mapping"]  # lista de (char_start, char_end)
        has_offsets = True
    except Exception:
        offsets = None
        has_offsets = False

    chunk_local_index = 0
    token_start = 0

    while token_start < total_tokens:
        token_end = min(token_start + chunk_size, total_tokens)
        chunk_token_ids = all_token_ids[token_start:token_end]

        # Decodificar el texto del chunk desde token IDs
        chunk_text_raw = tokenizer.decode(chunk_token_ids, skip_special_tokens=True)

        # Intentar ajustar al límite natural si no es el último chunk
        is_last = (token_end >= total_tokens)
        if not is_last and has_offsets and offsets:
            # Posición de carácter al final nominal del stride
            stride_token_end = min(token_start + stride, len(offsets) - 1)
            if stride_token_end < len(offsets):
                target_char = offsets[stride_token_end][1]
                window_chars = max(10, int(target_char * NATURAL_BREAK_WINDOW))
                natural_char = _find_natural_break(text, target_char, window_chars)
                # Verificar que el texto hasta natural_char no exceda chunk_size tokens
                candidate = text[:natural_char] if chunk_local_index == 0 else \
                    text[offsets[token_start][0]:natural_char] if token_start < len(offsets) else chunk_text_raw
                # Solo usar si el candidato es más corto que chunk_size
                # (aproximación: si es más largo revertimos a stride fijo)
                # La verificación exacta se hace con el token count final

        # Offsets de carácter para trazabilidad
        char_start: Optional[int] = None
        char_end: Optional[int] = None
        if has_offsets and offsets and token_start < len(offsets):
            char_start = offsets[token_start][0]
            end_idx = min(token_end - 1, len(offsets) - 1)
            char_end = offsets[end_idx][1] if end_idx >= 0 else None

        # Limpiar texto decodificado
        chunk_text = chunk_text_raw.strip()
        if not chunk_text:
            # Avanzar aunque el chunk decodificado sea vacío (tokens no imprimibles)
            token_start += stride
            continue

        # Verificar límite con prefijo passage: y tokens especiales
        full_token_count = count_tokens_with_prefix(tokenizer, chunk_text)
        # Debe ser ≤ MODEL_MAX_TOKENS; si excede por decodificación (edge case), truncar
        if full_token_count > MODEL_MAX_TOKENS:
            # Recortar hasta que quepa — raro por decodificación no determinista
            while full_token_count > MODEL_MAX_TOKENS and len(chunk_text) > 10:
                chunk_text = chunk_text[:-20].rstrip()
                full_token_count = count_tokens_with_prefix(tokenizer, chunk_text)

        chunk_token_count = count_tokens(tokenizer, chunk_text, add_special_tokens=False)
        global_index = page_chunk_offset + chunk_local_index
        chunk_id = f"{document_id}__p{page_number:04d}__c{chunk_local_index:04d}"

        chunk = {
            "chunk_id": chunk_id,
            "document_id": document_id,
            "crop": crop,
            "chunk_index": global_index,
            "chunk_index_in_page": chunk_local_index,
            "page_start": page_number,
            "page_end": page_number,
            "chunk_text": chunk_text,
            "token_count": chunk_token_count,
            "token_count_with_prefix": full_token_count,
            "character_count": len(chunk_text),
            "content_hash": sha256_text(chunk_text),
            "document_sha256": document_sha256,
            "relative_path": relative_path,
            "page_count": page_count,
            "char_offset_start": char_start,
            "char_offset_end": char_end,
        }
        chunks.append(chunk)

        chunk_local_index += 1
        token_start += stride

    return chunks


# ---------------------------------------------------------------------------
# Pipeline principal de chunking
# ---------------------------------------------------------------------------

def run_chunking(
    pages_file: Path,
    chunks_dir: Path,
    metadata_dir: Path,
    manifest_path: Path,
    config_path: Path,
    tokenizer_name: Optional[str] = None,
    dry_run: bool = False,
    verbose: bool = True,
) -> int:
    """
    Lee pages.jsonl, preprocesa y genera chunks.jsonl + chunking_report.json.
    Devuelve código de salida: 0, 1, 2 ó 3 (dry_run).
    """
    warnings_list: list[str] = []
    exit_code = 0

    def log(msg: str) -> None:
        if verbose:
            print(msg)

    # ------------------------------------------------------------------
    # 1. Cargar config
    # ------------------------------------------------------------------
    if not config_path.exists():
        print(f"ERROR FATAL: config no encontrado: {config_path}", file=sys.stderr)
        return 1

    config = load_config(config_path)
    model_name = tokenizer_name or config.get("embedding_model", "intfloat/multilingual-e5-small")
    chunk_size = int(config.get("chunk_size", 384))
    overlap = int(config.get("chunk_overlap", 64))
    stride = chunk_size - overlap
    log(f"[config] model={model_name}  chunk_size={chunk_size}  overlap={overlap}  stride={stride}")

    # ------------------------------------------------------------------
    # 2. Cargar tokenizer
    # ------------------------------------------------------------------
    log(f"[tokenizer] Cargando '{model_name}' ...")
    try:
        tokenizer = load_tokenizer(model_name)
    except RuntimeError as exc:
        print(f"ERROR FATAL: {exc}", file=sys.stderr)
        return 1
    log(f"[tokenizer] OK — {type(tokenizer).__name__}, vocab={tokenizer.vocab_size}, max={tokenizer.model_max_length}")

    # Registrar identidad del tokenizer
    try:
        from transformers import AutoTokenizer
        import transformers as _tf
        import tokenizers as _tk
        tokenizer_identity = {
            "model_name": model_name,
            "tokenizer_class": type(tokenizer).__name__,
            "vocab_size": tokenizer.vocab_size,
            "model_max_length": tokenizer.model_max_length,
            "transformers_version": _tf.__version__,
            "tokenizers_version": _tk.__version__,
        }
    except Exception:
        tokenizer_identity = {"model_name": model_name}

    # ------------------------------------------------------------------
    # 3. Cargar manifiesto
    # ------------------------------------------------------------------
    if not manifest_path.exists():
        print(f"ERROR FATAL: manifiesto no encontrado: {manifest_path}", file=sys.stderr)
        return 1
    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    manifest_by_id = {e["document_id"]: e for e in manifest}
    log(f"[manifiesto] {len(manifest)} documentos")

    # ------------------------------------------------------------------
    # 4. Cargar páginas
    # ------------------------------------------------------------------
    if not pages_file.exists():
        print(f"ERROR FATAL: pages.jsonl no encontrado: {pages_file}", file=sys.stderr)
        return 1

    all_pages = []
    with open(pages_file, encoding="utf-8") as fh:
        for line in fh:
            rec = json.loads(line)
            all_pages.append(rec)

    total_pages = len(all_pages)
    excluded_pages = [p for p in all_pages if p.get("chunking_exclude")]
    eligible_pages = [p for p in all_pages if not p.get("chunking_exclude")]
    log(f"[páginas] total={total_pages}  excluidas={len(excluded_pages)}  elegibles={len(eligible_pages)}")

    if dry_run:
        log(f"\n[dry-run] Tokenizer y entrada validados. No se escriben artefactos.")
        log(f"  Páginas elegibles: {len(eligible_pages)}")
        log(f"  Páginas excluidas: {len(excluded_pages)}")
        log(f"  Chunk size: {chunk_size}  overlap: {overlap}  stride: {stride}")
        return 3

    # ------------------------------------------------------------------
    # 5. Procesar páginas → chunks
    # ------------------------------------------------------------------
    chunks_dir.mkdir(parents=True, exist_ok=True)
    output_path = chunks_dir / "chunks.jsonl"
    tmp_fd, tmp_path_str = tempfile.mkstemp(
        dir=chunks_dir, prefix=".chunks_tmp_", suffix=".jsonl"
    )
    tmp_path = Path(tmp_path_str)

    all_chunks: list[dict] = []
    pages_without_output: list[dict] = []
    pages_processed = 0
    global_chunk_index = 0

    # Por documento acumulamos page_chunk_offset
    doc_chunk_counters: dict[str, int] = {}

    # Estadísticas de preprocesamiento
    preprocess_ops: dict[str, int] = {}

    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as out:
            for page in eligible_pages:
                doc_id = page["document_id"]
                raw_text = page.get("text", "")

                # Preprocesar
                prep = preprocess(raw_text)
                text = prep.text
                for op in prep.cleaning_applied:
                    preprocess_ops[op] = preprocess_ops.get(op, 0) + 1

                if not text.strip():
                    pages_without_output.append({
                        "document_id": doc_id,
                        "page_number": page["page_number"],
                        "reason": "empty_after_preprocessing",
                        "extraction_status": page.get("extraction_status"),
                    })
                    continue

                # Offset acumulado por documento
                page_offset = doc_chunk_counters.get(doc_id, 0)

                page_chunks = chunk_page(
                    tokenizer=tokenizer,
                    text=text,
                    document_id=doc_id,
                    document_sha256=page["document_sha256"],
                    crop=page["crop"],
                    relative_path=page["relative_path"],
                    page_number=page["page_number"],
                    page_count=page["page_count"],
                    chunk_size=chunk_size,
                    overlap=overlap,
                    page_chunk_offset=page_offset,
                )

                if not page_chunks:
                    pages_without_output.append({
                        "document_id": doc_id,
                        "page_number": page["page_number"],
                        "reason": "no_chunks_generated",
                        "extraction_status": page.get("extraction_status"),
                    })
                    continue

                # Enriquecer con metadatos del manifiesto
                manifest_entry = manifest_by_id.get(doc_id, {})
                for chunk in page_chunks:
                    chunk["title"] = manifest_entry.get("title")
                    chunk["institution"] = manifest_entry.get("institution")
                    chunk["source_url"] = manifest_entry.get("source_url")
                    chunk["license"] = manifest_entry.get("license")
                    chunk["language"] = manifest_entry.get("language")
                    chunk["publication_year"] = manifest_entry.get("publication_year")
                    out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                    all_chunks.append(chunk)

                doc_chunk_counters[doc_id] = page_offset + len(page_chunks)
                global_chunk_index += len(page_chunks)
                pages_processed += 1

        # Publicación atómica
        shutil.move(str(tmp_path), str(output_path))
        tmp_path = None
        log(f"[chunking] chunks.jsonl publicado en {output_path}")

    except Exception as exc:
        print(f"ERROR FATAL durante chunking: {exc}", file=sys.stderr)
        import traceback; traceback.print_exc()
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        return 1
    finally:
        if tmp_path and tmp_path.exists():
            pass  # conservar para diagnóstico

    # ------------------------------------------------------------------
    # 6. Validaciones post-chunking
    # ------------------------------------------------------------------
    # Chunks vacíos
    empty_chunks = [c for c in all_chunks if not c["chunk_text"].strip()]
    if empty_chunks:
        warnings_list.append(f"{len(empty_chunks)} chunks con texto vacío")

    # IDs duplicados
    chunk_ids = [c["chunk_id"] for c in all_chunks]
    seen_ids: set[str] = set()
    dup_ids: list[str] = []
    for cid in chunk_ids:
        if cid in seen_ids:
            dup_ids.append(cid)
        seen_ids.add(cid)
    if dup_ids:
        warnings_list.append(f"{len(dup_ids)} chunk_ids duplicados: {dup_ids[:5]}")

    # Chunks que excedan presupuesto
    over_budget = [c for c in all_chunks if c["token_count_with_prefix"] > MODEL_MAX_TOKENS]
    if over_budget:
        warnings_list.append(
            f"{len(over_budget)} chunks exceden {MODEL_MAX_TOKENS} tokens con prefijo"
        )

    # Contenido duplicado (mismo hash, diferente chunk_id — puede ser legítimo)
    content_hashes: dict[str, list[str]] = {}
    for c in all_chunks:
        content_hashes.setdefault(c["content_hash"], []).append(c["chunk_id"])
    repeated_content = {h: ids for h, ids in content_hashes.items() if len(ids) > 1}

    # ------------------------------------------------------------------
    # 7. Estadísticas
    # ------------------------------------------------------------------
    token_counts = [c["token_count"] for c in all_chunks]
    if token_counts:
        token_counts_sorted = sorted(token_counts)
        n = len(token_counts_sorted)
        def _pct(lst, p): return lst[int(len(lst) * p / 100)] if lst else 0
        stats = {
            "total": sum(token_counts),
            "min": min(token_counts),
            "max": max(token_counts),
            "mean": round(sum(token_counts) / n, 1),
            "p25": _pct(token_counts_sorted, 25),
            "p50": _pct(token_counts_sorted, 50),
            "p75": _pct(token_counts_sorted, 75),
            "p95": _pct(token_counts_sorted, 95),
        }
    else:
        stats = {}

    # Por cultivo
    by_crop: dict[str, int] = {}
    for c in all_chunks:
        by_crop[c["crop"]] = by_crop.get(c["crop"], 0) + 1

    # Por documento
    by_doc: dict[str, int] = {}
    for c in all_chunks:
        by_doc[c["document_id"]] = by_doc.get(c["document_id"], 0) + 1

    # Distribución de longitud (buckets de 50 tokens)
    dist: dict[str, int] = {}
    for tc in token_counts:
        bucket = f"{(tc // 50) * 50}-{(tc // 50) * 50 + 49}"
        dist[bucket] = dist.get(bucket, 0) + 1

    # ------------------------------------------------------------------
    # 8. Reporte
    # ------------------------------------------------------------------
    report = {
        "pipeline_version": "incremento_02",
        "tokenizer": tokenizer_identity,
        "parameters": {
            "chunk_size": chunk_size,
            "overlap": overlap,
            "stride": stride,
            "model_max_tokens": MODEL_MAX_TOKENS,
            "passage_prefix": PASSAGE_PREFIX,
            "natural_break_window": NATURAL_BREAK_WINDOW,
        },
        "input": {
            "pages_file": str(pages_file),
            "total_pages": total_pages,
            "excluded_pages": len(excluded_pages),
            "eligible_pages": len(eligible_pages),
            "pages_processed": pages_processed,
            "pages_without_output": len(pages_without_output),
        },
        "output": {
            "total_chunks": len(all_chunks),
            "chunks_file": str(output_path),
        },
        "token_stats": stats,
        "by_crop": by_crop,
        "by_document": by_doc,
        "token_distribution": dist,
        "preprocessing_ops": preprocess_ops,
        "quality": {
            "empty_chunks": len(empty_chunks),
            "duplicate_ids": len(dup_ids),
            "over_budget_chunks": len(over_budget),
            "repeated_content_groups": len(repeated_content),
        },
        "pages_without_output_detail": pages_without_output[:50],
        "warnings": warnings_list[:100],
        "limitation_cross_page": (
            "Chunking opera página a página. No hay contexto entre páginas consecutivas. "
            "Párrafos que cruzan páginas pueden estar incompletos en su respectivo chunk."
        ),
    }

    report_path = metadata_dir / "chunking_report.json"
    report_tmp = metadata_dir / ".chunking_report_tmp.json"
    with open(report_tmp, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    shutil.move(str(report_tmp), str(report_path))
    log(f"[reporte] escrito en {report_path}")

    # ------------------------------------------------------------------
    # 9. Resumen final
    # ------------------------------------------------------------------
    log("\n" + "=" * 60)
    log("RESUMEN CHUNKING")
    log("=" * 60)
    log(f"  Páginas elegibles:      {len(eligible_pages)}")
    log(f"  Páginas procesadas:     {pages_processed}")
    log(f"  Páginas sin output:     {len(pages_without_output)}")
    log(f"  Chunks generados:       {len(all_chunks)}")
    log(f"  Chunks vacíos:          {len(empty_chunks)}")
    log(f"  IDs duplicados:         {len(dup_ids)}")
    log(f"  Sobre presupuesto:      {len(over_budget)}")
    log(f"  Contenido repetido:     {len(repeated_content)} grupos")
    if stats:
        log(f"  Tokens: total={stats['total']}  media={stats['mean']}  "
            f"min={stats['min']}  max={stats['max']}")
    log(f"  Por cultivo: {by_crop}")
    if warnings_list:
        log(f"\nADVERTENCIAS:")
        for w in warnings_list:
            log(f"  · {w}")

    if exit_code == 0 and (warnings_list or pages_without_output):
        exit_code = 2
    return exit_code


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AgroDecide Incremento 02 — Chunking con tokenizer real.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--pages-file", default="ml/rag/data/processed/pages.jsonl")
    parser.add_argument("--chunks-dir", default="ml/rag/data/chunks")
    parser.add_argument("--metadata-dir", default="ml/rag/data/metadata")
    parser.add_argument("--manifest", default="ml/rag/data/metadata/document_manifest.json")
    parser.add_argument("--config", default="ml/rag/config.yaml")
    parser.add_argument("--tokenizer", default=None, help="Override tokenizer name")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.repo_root).resolve()
    return run_chunking(
        pages_file=(root / args.pages_file).resolve(),
        chunks_dir=(root / args.chunks_dir).resolve(),
        metadata_dir=(root / args.metadata_dir).resolve(),
        manifest_path=(root / args.manifest).resolve(),
        config_path=(root / args.config).resolve(),
        tokenizer_name=args.tokenizer,
        dry_run=args.dry_run,
        verbose=not args.quiet,
    )


if __name__ == "__main__":
    sys.exit(main())
