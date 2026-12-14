"""
AgroDecide — Incremento 01: Document Ingestion Pipeline
========================================================
CLI reproducible para ingesta documental del corpus RAG.

Uso:
    python -m ml.rag.ingestion [opciones]

Opciones:
    --raw-dir PATH       Directorio raíz con PDFs (default: ml/rag/data/raw)
    --processed-dir PATH Directorio de salida JSONL (default: ml/rag/data/processed)
    --metadata-dir PATH  Directorio de metadatos (default: ml/rag/data/metadata)
    --dry-run            Descubre y verifica hashes sin escribir ningún artefacto
    --help               Muestra esta ayuda

Códigos de salida:
    0  Éxito completo
    1  Error fatal (extractor no disponible, directorio inaccesible)
    2  Advertencias recuperables (hash no coincide, páginas vacías, PDFs nuevos sin ID)
    3  Modo dry-run completado (no se escribió nada)
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
SPARSE_THRESHOLD = 50          # caracteres mínimos para considerar página no vacía
BLOCK_SIZE = 65536             # bloques para cálculo de SHA-256


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    """Calcula SHA-256 de un archivo leyendo en bloques de 64 KiB."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(BLOCK_SIZE):
            h.update(chunk)
    return h.hexdigest()


def load_baseline_checksums(checksums_path: Path) -> dict[str, str]:
    """
    Lee el archivo checksums.sha256.
    Devuelve {ruta_relativa: hex_digest}.
    Las rutas en el archivo son relativas a la raíz del repositorio.
    """
    result: dict[str, str] = {}
    if not checksums_path.exists():
        return result
    with open(checksums_path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) == 2:
                digest, rel_path = parts
                result[rel_path.strip()] = digest.strip()
    return result


# ---------------------------------------------------------------------------
# Descubrimiento y verificación de PDFs
# ---------------------------------------------------------------------------

def discover_pdfs(raw_dir: Path, repo_root: Path) -> list[dict]:
    """
    Recorre raw_dir recursivamente y devuelve lista de registros con:
      relative_path, absolute_path, crop, filename, file_size_bytes
    El crop se infiere del subdirectorio inmediato bajo raw_dir.
    """
    records = []
    for pdf in sorted(raw_dir.rglob("*.pdf")):
        try:
            rel = pdf.relative_to(repo_root)
        except ValueError:
            rel = pdf
        # El subdirectorio inmediato bajo raw_dir es el cultivo
        try:
            crop = pdf.relative_to(raw_dir).parts[0]
        except (ValueError, IndexError):
            crop = "desconocido"
        records.append({
            "relative_path": str(rel),
            "absolute_path": pdf,
            "crop": crop,
            "filename": pdf.name,
            "file_size_bytes": pdf.stat().st_size,
        })
    return records


def verify_hashes(
    pdf_records: list[dict],
    baseline: dict[str, str],
) -> tuple[list[dict], list[str]]:
    """
    Para cada PDF calcula su hash y lo compara contra el baseline.
    Devuelve (records_con_hash, lista_de_advertencias).
    Cada registro recibe los campos: sha256, hash_status.
    hash_status ∈ {ok, new, changed, missing_from_disk}
    """
    warnings: list[str] = []
    path_to_hash: dict[str, str] = {}  # para detectar duplicados por contenido

    for rec in pdf_records:
        digest = sha256_file(rec["absolute_path"])
        rec["sha256"] = digest
        rel = rec["relative_path"]
        baseline_digest = baseline.get(rel)

        if baseline_digest is None:
            rec["hash_status"] = "new"
            warnings.append(f"NUEVO (sin baseline): {rel}")
        elif digest == baseline_digest:
            rec["hash_status"] = "ok"
        else:
            rec["hash_status"] = "changed"
            warnings.append(
                f"HASH CAMBIADO: {rel}\n"
                f"  baseline: {baseline_digest}\n"
                f"  actual:   {digest}"
            )

        # Registro para detección de duplicados
        if digest in path_to_hash:
            warnings.append(
                f"DUPLICADO POR CONTENIDO: {rel} == {path_to_hash[digest]}"
            )
        else:
            path_to_hash[digest] = rel

    # Detectar rutas del baseline que no existen en disco
    disk_paths = {r["relative_path"] for r in pdf_records}
    for baseline_path in baseline:
        if baseline_path not in disk_paths:
            warnings.append(f"AUSENTE EN DISCO (presente en baseline): {baseline_path}")

    return pdf_records, warnings


# ---------------------------------------------------------------------------
# Metadatos PDF con pdfinfo
# ---------------------------------------------------------------------------

def get_pdf_info(pdf_path: Path) -> tuple[int, list[str]]:
    """
    Llama a pdfinfo para obtener el número de páginas.
    Devuelve (page_count, stderr_lines).
    Lanza RuntimeError si pdfinfo no está disponible.
    """
    if not shutil.which("pdfinfo"):
        raise RuntimeError("pdfinfo no está disponible en PATH")

    result = subprocess.run(
        ["pdfinfo", str(pdf_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stderr_lines = [l for l in result.stderr.splitlines() if l.strip()]
    page_count = 0
    for line in result.stdout.splitlines():
        if line.startswith("Pages:"):
            try:
                page_count = int(line.split(":", 1)[1].strip())
            except ValueError:
                pass
    return page_count, stderr_lines


# ---------------------------------------------------------------------------
# Extracción de texto por página con pdftotext
# ---------------------------------------------------------------------------

def extract_page_text(pdf_path: Path, page_number: int) -> tuple[str, list[str], int]:
    """
    Extrae el texto de una página específica (1-based) usando pdftotext.
    Devuelve (text, stderr_lines, return_code).
    """
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext no está disponible en PATH")

    result = subprocess.run(
        [
            "pdftotext",
            "-layout",
            "-enc", "UTF-8",
            "-f", str(page_number),
            "-l", str(page_number),
            str(pdf_path),
            "-",
        ],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    stderr_lines = [l for l in result.stderr.splitlines() if l.strip()]
    # pdftotext añade \x0c al final; lo eliminamos pero conservamos el resto
    text = result.stdout.rstrip("\x0c")
    return text, stderr_lines, result.returncode


def classify_extraction_status(text: str, stderr_lines: list[str], returncode: int) -> str:
    """
    Determina el estado de extracción de una página.
    Estados: ok, sparse, empty, ocr_candidate, error
    """
    if returncode != 0:
        return "error"
    char_count = len(text.strip())
    if char_count == 0:
        return "empty"
    if char_count < SPARSE_THRESHOLD:
        return "sparse"
    # Advertencias tipográficas no son error fatal; la página puede ser buena
    return "ok"


# ---------------------------------------------------------------------------
# Reconciliación del manifiesto
# ---------------------------------------------------------------------------

def load_manifest(manifest_path: Path) -> list[dict]:
    if not manifest_path.exists():
        return []
    with open(manifest_path, encoding="utf-8") as fh:
        return json.load(fh)


def reconcile_manifest(
    pdf_records: list[dict],
    existing_manifest: list[dict],
) -> list[dict]:
    """
    Reconcilia el manifiesto existente con los PDFs descubiertos en disco.

    Reglas:
    - Si el filename coincide con una entrada del manifiesto → preserva ID y
      todos los metadatos editoriales; actualiza sha256, file_size_bytes,
      page_count y local_path con valores observados.
    - Si el archivo está en disco pero no en el manifiesto → crea entrada nueva
      con ID generado a partir del crop y filename; metadatos editoriales = null.
    - Si una entrada del manifiesto no tiene archivo en disco → se conserva con
      local_status = "not_on_disk".
    - Nunca inventa títulos, autores, URLs ni fechas.
    """
    # Índice del manifiesto por filename
    manifest_by_filename: dict[str, dict] = {
        e["filename"]: e for e in existing_manifest
    }
    # Índice de PDFs en disco por filename
    disk_by_filename: dict[str, dict] = {
        r["filename"]: r for r in pdf_records
    }

    reconciled: list[dict] = []
    used_filenames: set[str] = set()

    # Procesar entradas existentes del manifiesto
    for entry in existing_manifest:
        fname = entry["filename"]
        used_filenames.add(fname)
        new_entry = dict(entry)  # copia; preserva IDs y metadatos editoriales

        if fname in disk_by_filename:
            disk = disk_by_filename[fname]
            new_entry["sha256"] = disk["sha256"]
            new_entry["hash_status"] = disk["hash_status"]
            new_entry["file_size_bytes"] = disk["file_size_bytes"]
            new_entry["local_path"] = disk["relative_path"]
            new_entry["local_status"] = "present"
            # page_count y text_extractable se actualizan tras extracción;
            # aquí dejamos el observado si se calculó, o el previo
            if disk.get("page_count") is not None:
                new_entry["page_count"] = disk["page_count"]
            if disk.get("text_extractable") is not None:
                new_entry["text_extractable"] = disk["text_extractable"]
            new_entry["extraction_status"] = disk.get("extraction_status", None)
        else:
            new_entry["local_status"] = "not_on_disk"
            new_entry["sha256"] = None
            new_entry["hash_status"] = "missing"

        reconciled.append(new_entry)

    # Archivos en disco sin entrada en el manifiesto → entrada nueva
    for fname, disk in disk_by_filename.items():
        if fname in used_filenames:
            continue
        crop = disk["crop"].upper()[:3]
        stem = Path(fname).stem.upper().replace("_", "-")[:20]
        new_id = f"NEW-{crop}-{stem}"
        new_entry = {
            "document_id": new_id,
            "title": None,
            "institution": None,
            "authors": [],
            "publication_year": None,
            "crop": disk["crop"],
            "scientific_name": None,
            "topics": [],
            "language": None,
            "country": None,
            "applicable_regions": [],
            "source_url": None,
            "download_url": None,
            "filename": fname,
            "local_path": disk["relative_path"],
            "document_format": "pdf",
            "page_count": disk.get("page_count"),
            "license": None,
            "redistribution_allowed": None,
            "text_extractable": disk.get("text_extractable"),
            "requires_ocr": None,
            "quality_score": None,
            "priority": None,
            "verification_status": "new_on_disk",
            "verification_date": None,
            "sha256": disk["sha256"],
            "hash_status": disk["hash_status"],
            "file_size_bytes": disk["file_size_bytes"],
            "local_status": "present",
            "extraction_status": disk.get("extraction_status"),
            "notes": "Archivo descubierto en disco sin entrada previa en el manifiesto.",
        }
        reconciled.append(new_entry)

    return reconciled


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------

def run_pipeline(
    raw_dir: Path,
    processed_dir: Path,
    metadata_dir: Path,
    repo_root: Path,
    dry_run: bool = False,
    verbose: bool = True,
) -> int:
    """
    Ejecuta la pipeline de ingesta completa.
    Devuelve código de salida: 0, 1, 2 ó 3 (dry_run).
    """
    warnings: list[str] = []
    exit_code = 0

    def log(msg: str) -> None:
        if verbose:
            print(msg)

    # ------------------------------------------------------------------
    # 1. Verificar herramientas
    # ------------------------------------------------------------------
    for tool in ("pdfinfo", "pdftotext"):
        if not shutil.which(tool):
            print(f"ERROR FATAL: '{tool}' no está disponible en PATH.", file=sys.stderr)
            return 1

    # ------------------------------------------------------------------
    # 2. Cargar checksums baseline
    # ------------------------------------------------------------------
    checksums_path = metadata_dir / "checksums.sha256"
    baseline = load_baseline_checksums(checksums_path)
    log(f"[checksums] {len(baseline)} entradas baseline cargadas desde {checksums_path}")

    # ------------------------------------------------------------------
    # 3. Descubrir PDFs
    # ------------------------------------------------------------------
    if not raw_dir.exists():
        print(f"ERROR FATAL: directorio raw no existe: {raw_dir}", file=sys.stderr)
        return 1

    pdf_records = discover_pdfs(raw_dir, repo_root)
    log(f"[descubrimiento] {len(pdf_records)} PDFs encontrados en {raw_dir}")

    # ------------------------------------------------------------------
    # 4. Verificar hashes
    # ------------------------------------------------------------------
    pdf_records, hash_warnings = verify_hashes(pdf_records, baseline)
    warnings.extend(hash_warnings)
    ok_count = sum(1 for r in pdf_records if r["hash_status"] == "ok")
    log(f"[hashes] {ok_count}/{len(pdf_records)} verificados contra baseline")
    for w in hash_warnings:
        log(f"  ADVERTENCIA: {w}")

    # ------------------------------------------------------------------
    # 5. Obtener page_count con pdfinfo
    # ------------------------------------------------------------------
    total_pages_observed = 0
    for rec in pdf_records:
        page_count, pdfinfo_stderr = get_pdf_info(rec["absolute_path"])
        rec["page_count"] = page_count
        total_pages_observed += page_count
        if pdfinfo_stderr:
            for line in pdfinfo_stderr:
                warnings.append(f"pdfinfo stderr [{rec['filename']}]: {line}")

    log(f"[pdfinfo] total páginas observadas: {total_pages_observed} (referencia: 2444)")
    if total_pages_observed != 2444:
        warnings.append(
            f"Conteo de páginas difiere del de referencia: "
            f"observado={total_pages_observed}, referencia=2444"
        )

    # ------------------------------------------------------------------
    # 6. Reconciliar manifiesto
    # ------------------------------------------------------------------
    manifest_path = metadata_dir / "document_manifest.json"
    existing_manifest = load_manifest(manifest_path)
    log(f"[manifiesto] {len(existing_manifest)} entradas en manifiesto original")

    reconciled = reconcile_manifest(pdf_records, existing_manifest)
    log(f"[manifiesto] {len(reconciled)} entradas tras reconciliación")
    not_on_disk = [e for e in reconciled if e.get("local_status") == "not_on_disk"]
    if not_on_disk:
        for e in not_on_disk:
            warnings.append(f"NO EN DISCO: {e['document_id']} / {e['filename']}")

    if dry_run:
        log("\n[dry-run] No se escriben artefactos. Resumen:")
        log(f"  PDFs en disco:          {len(pdf_records)}")
        log(f"  Páginas totales:        {total_pages_observed}")
        log(f"  Hashes ok:              {ok_count}")
        log(f"  Advertencias:           {len(warnings)}")
        for w in warnings:
            log(f"    · {w}")
        return 3

    # ------------------------------------------------------------------
    # 7. Extraer texto por página → JSONL
    # ------------------------------------------------------------------
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_path = processed_dir / "pages.jsonl"
    tmp_fd, tmp_path_str = tempfile.mkstemp(
        dir=processed_dir, prefix=".pages_tmp_", suffix=".jsonl"
    )
    tmp_path = Path(tmp_path_str)

    total_pages_written = 0
    empty_pages: list[str] = []
    sparse_pages: list[str] = []
    ocr_candidates: list[str] = []
    extraction_errors: list[str] = []
    all_stderr_warnings: list[str] = []

    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as out:
            for rec in pdf_records:
                pdf_path = rec["absolute_path"]
                page_count = rec["page_count"]
                log(f"[extracción] {rec['filename']} ({page_count} páginas) ...")

                doc_pages_written = 0
                doc_ok = True

                for page_num in range(1, page_count + 1):
                    text, stderr_lines, returncode = extract_page_text(pdf_path, page_num)

                    for sl in stderr_lines:
                        all_stderr_warnings.append(
                            f"pdftotext stderr [{rec['filename']} p{page_num}]: {sl}"
                        )

                    # Clasificar — advertencias tipográficas no son error fatal
                    fatal_error = returncode != 0
                    status = classify_extraction_status(text, stderr_lines, returncode)

                    page_id = f"{rec['filename']}:p{page_num}"
                    if status == "empty":
                        empty_pages.append(page_id)
                    elif status == "sparse":
                        sparse_pages.append(page_id)
                        ocr_candidates.append(page_id)
                    elif status == "error":
                        extraction_errors.append(page_id)
                        doc_ok = False

                    record = {
                        "document_id": _find_document_id(reconciled, rec["filename"]),
                        "document_sha256": rec["sha256"],
                        "crop": rec["crop"],
                        "relative_path": rec["relative_path"],
                        "page_number": page_num,
                        "page_count": page_count,
                        "text": text,
                        "character_count": len(text),
                        "extraction_status": status,
                        "extraction_method": "pdftotext-poppler",
                        # Páginas vacías excluidas del chunking; escasas conservadas para evaluación
                        "chunking_exclude": status == "empty",
                    }
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    doc_pages_written += 1

                total_pages_written += doc_pages_written
                if not doc_ok:
                    warnings.append(
                        f"Errores de extracción en {rec['filename']}: "
                        f"{sum(1 for e in extraction_errors if e.startswith(rec['filename']))}"
                    )

        # Publicación atómica: sólo reemplazar si la extracción fue completa
        if extraction_errors:
            log(
                f"[extracción] {len(extraction_errors)} errores de página; "
                "JSONL parcial conservado en tmp, no publicado como exitoso."
            )
            warnings.append(
                f"{len(extraction_errors)} páginas con error de extracción. "
                f"JSONL provisional en {tmp_path}. Revisar antes de promover."
            )
            exit_code = 2
        else:
            shutil.move(str(tmp_path), str(output_path))
            log(f"[extracción] JSONL publicado en {output_path}")
            tmp_path = None  # ya no existe

    except Exception as exc:
        print(f"ERROR FATAL durante extracción: {exc}", file=sys.stderr)
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        return 1
    finally:
        # Limpiar tmp si aún existe (sólo en caso de error)
        if tmp_path and tmp_path.exists():
            pass  # conservar para diagnóstico

    # Registrar stderr warnings como advertencias no fatales
    # (fuentes inválidas, etc.)
    warnings.extend(all_stderr_warnings)

    # ------------------------------------------------------------------
    # 8. Actualizar metadatos en manifiesto reconciliado con resultados reales
    # ------------------------------------------------------------------
    for entry in reconciled:
        fname = entry.get("filename")
        if not fname:
            continue
        for rec in pdf_records:
            if rec["filename"] == fname:
                entry["page_count"] = rec["page_count"]
                entry["sha256"] = rec["sha256"]
                entry["hash_status"] = rec["hash_status"]
                entry["file_size_bytes"] = rec["file_size_bytes"]
                # Determinar si el texto es extraíble basándonos en las páginas
                ok_pages = sum(
                    1 for ep in empty_pages + sparse_pages
                    if ep.startswith(fname + ":")
                )
                total = rec["page_count"]
                entry["text_extractable"] = (ok_pages < total * 0.5) if total > 0 else None
                break

    # ------------------------------------------------------------------
    # 9. Escribir manifiesto reconciliado (separado; no reemplaza el original)
    # ------------------------------------------------------------------
    reconciled_path = metadata_dir / "document_manifest_reconciled.json"
    reconciled_tmp = metadata_dir / ".document_manifest_reconciled_tmp.json"
    with open(reconciled_tmp, "w", encoding="utf-8") as fh:
        json.dump(reconciled, fh, ensure_ascii=False, indent=2)
    shutil.move(str(reconciled_tmp), str(reconciled_path))
    log(f"[manifiesto] reconciliado escrito en {reconciled_path}")
    log(
        f"  → Para promoverlo: "
        f"cp {reconciled_path} {manifest_path}"
    )

    # ------------------------------------------------------------------
    # 10. Reporte de validación
    # ------------------------------------------------------------------
    font_warnings = [w for w in all_stderr_warnings if "Invalid Font Weight" in w]
    report = {
        "summary": {
            "pdfs_discovered": len(pdf_records),
            "pages_total_observed": total_pages_observed,
            "pages_reference": 2444,
            "pages_match_reference": total_pages_observed == 2444,
            "pages_written_to_jsonl": total_pages_written,
            "hash_ok": ok_count,
            "hash_new": sum(1 for r in pdf_records if r["hash_status"] == "new"),
            "hash_changed": sum(1 for r in pdf_records if r["hash_status"] == "changed"),
            "docs_not_on_disk": len(not_on_disk),
        },
        "page_quality": {
            "empty_pages": len(empty_pages),
            "empty_pages_chunking_excluded": len(empty_pages),
            "sparse_pages": len(sparse_pages),
            "sparse_pages_chunking_excluded": False,
            "ocr_candidates": len(ocr_candidates),
            "extraction_errors": len(extraction_errors),
            "invalid_font_weight_warnings": len(font_warnings),
            "invalid_font_weight_fatal": False,
        },
        "per_document": [
            {
                "filename": r["filename"],
                "crop": r["crop"],
                "document_id": _find_document_id(reconciled, r["filename"]),
                "page_count": r["page_count"],
                "sha256": r["sha256"],
                "hash_status": r["hash_status"],
                "file_size_bytes": r["file_size_bytes"],
            }
            for r in pdf_records
        ],
        "empty_pages_detail": empty_pages[:100],
        "sparse_pages_detail": sparse_pages[:100],
        "extraction_errors_detail": extraction_errors[:100],
        "warnings": warnings[:200],
        "not_on_disk": [e["document_id"] for e in not_on_disk],
    }

    report_path = metadata_dir / "ingestion_report.json"
    report_tmp = metadata_dir / ".ingestion_report_tmp.json"
    with open(report_tmp, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    shutil.move(str(report_tmp), str(report_path))
    log(f"[reporte] escrito en {report_path}")

    # ------------------------------------------------------------------
    # 11. Resumen final
    # ------------------------------------------------------------------
    log("\n" + "=" * 60)
    log("RESUMEN INGESTA")
    log("=" * 60)
    log(f"  PDFs procesados:        {len(pdf_records)}")
    log(f"  Páginas totales:        {total_pages_observed} (ref: 2444)")
    log(f"  Páginas en JSONL:       {total_pages_written}")
    log(f"  Hashes ok/new/changed:  {ok_count} / "
        f"{report['summary']['hash_new']} / "
        f"{report['summary']['hash_changed']}")
    log(f"  Páginas vacías:         {len(empty_pages)}")
    log(f"  Páginas escasas:        {len(sparse_pages)}")
    log(f"  Candidatos OCR:         {len(ocr_candidates)}")
    log(f"  Errores extracción:     {len(extraction_errors)}")
    log(f"  Advertencias totales:   {len(warnings)}")
    log(f"  Docs no en disco:       {len(not_on_disk)}")
    if warnings:
        log("\nADVERTENCIAS:")
        for w in warnings[:20]:
            log(f"  · {w}")
        if len(warnings) > 20:
            log(f"  ... y {len(warnings) - 20} más (ver {report_path})")

    if exit_code == 0 and warnings:
        exit_code = 2
    return exit_code


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _find_document_id(reconciled: list[dict], filename: str) -> Optional[str]:
    for entry in reconciled:
        if entry.get("filename") == filename:
            return entry.get("document_id")
    return None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "AgroDecide Incremento 01 — Pipeline de ingesta documental RAG.\n"
            "Descubre PDFs, verifica hashes, extrae texto por página y genera JSONL."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--raw-dir",
        default="ml/rag/data/raw",
        help="Directorio raíz con PDFs (default: ml/rag/data/raw)",
    )
    parser.add_argument(
        "--processed-dir",
        default="ml/rag/data/processed",
        help="Directorio de salida JSONL (default: ml/rag/data/processed)",
    )
    parser.add_argument(
        "--metadata-dir",
        default="ml/rag/data/metadata",
        help="Directorio de metadatos (default: ml/rag/data/metadata)",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Raíz del repositorio para rutas relativas (default: .)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Verifica hashes y descubre PDFs sin escribir artefactos",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Silencia la salida de progreso",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    raw_dir = (repo_root / args.raw_dir).resolve()
    processed_dir = (repo_root / args.processed_dir).resolve()
    metadata_dir = (repo_root / args.metadata_dir).resolve()

    return run_pipeline(
        raw_dir=raw_dir,
        processed_dir=processed_dir,
        metadata_dir=metadata_dir,
        repo_root=repo_root,
        dry_run=args.dry_run,
        verbose=not args.quiet,
    )


if __name__ == "__main__":
    sys.exit(main())
