"""
Pruebas automatizadas — AgroDecide Incremento 01: Ingestion Pipeline
=====================================================================
Cubre: hash, duplicados, manifiesto, archivo faltante, hash cambiado,
páginas vacías, error de extractor, advertencias no fatales, trazabilidad,
idempotencia y dry-run sin cambios.

Usa fixtures sintéticos; no depende de los PDF reales ni escribe en producción.
"""

import hashlib
import json
import os
import shutil
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Asegurar que la raíz del repo está en el path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ml.rag.ingestion import (
    SPARSE_THRESHOLD,
    classify_extraction_status,
    discover_pdfs,
    get_pdf_info,
    load_baseline_checksums,
    reconcile_manifest,
    run_pipeline,
    sha256_file,
    verify_hashes,
)


# ---------------------------------------------------------------------------
# Helpers de fixtures
# ---------------------------------------------------------------------------

def _write_file(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


FAKE_PDF_CONTENT = b"%PDF-1.4 fake content for testing"
FAKE_PDF_HASH = _sha256(FAKE_PDF_CONTENT)
ALT_PDF_CONTENT = b"%PDF-1.4 different content"
ALT_PDF_HASH = _sha256(ALT_PDF_CONTENT)


# ---------------------------------------------------------------------------
# Tests de hashing
# ---------------------------------------------------------------------------

class TestSha256File(unittest.TestCase):
    def test_known_hash(self):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(FAKE_PDF_CONTENT)
            tmp = Path(fh.name)
        try:
            self.assertEqual(sha256_file(tmp), FAKE_PDF_HASH)
        finally:
            tmp.unlink()

    def test_empty_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            tmp = Path(fh.name)
        try:
            expected = hashlib.sha256(b"").hexdigest()
            self.assertEqual(sha256_file(tmp), expected)
        finally:
            tmp.unlink()

    def test_deterministic(self):
        """El mismo archivo siempre produce el mismo hash."""
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"determinismo")
            tmp = Path(fh.name)
        try:
            h1 = sha256_file(tmp)
            h2 = sha256_file(tmp)
            self.assertEqual(h1, h2)
        finally:
            tmp.unlink()


class TestLoadBaselineChecksums(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_load_valid_checksums(self):
        checksum_file = self.tmp / "checksums.sha256"
        checksum_file.write_text(
            f"{FAKE_PDF_HASH}  ml/rag/data/raw/papa/test.pdf\n"
            f"{ALT_PDF_HASH}  ml/rag/data/raw/yuca/other.pdf\n",
            encoding="utf-8",
        )
        result = load_baseline_checksums(checksum_file)
        self.assertEqual(result["ml/rag/data/raw/papa/test.pdf"], FAKE_PDF_HASH)
        self.assertEqual(result["ml/rag/data/raw/yuca/other.pdf"], ALT_PDF_HASH)

    def test_missing_file_returns_empty(self):
        result = load_baseline_checksums(self.tmp / "nonexistent.sha256")
        self.assertEqual(result, {})

    def test_empty_lines_ignored(self):
        checksum_file = self.tmp / "checksums.sha256"
        checksum_file.write_text(
            f"\n{FAKE_PDF_HASH}  ml/rag/data/raw/papa/test.pdf\n\n",
            encoding="utf-8",
        )
        result = load_baseline_checksums(checksum_file)
        self.assertEqual(len(result), 1)


# ---------------------------------------------------------------------------
# Tests de descubrimiento de PDFs
# ---------------------------------------------------------------------------

class TestDiscoverPdfs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.raw_dir = self.tmp / "raw"
        (self.raw_dir / "papa").mkdir(parents=True)
        (self.raw_dir / "yuca").mkdir(parents=True)
        (self.raw_dir / "papa" / "test_papa.pdf").write_bytes(FAKE_PDF_CONTENT)
        (self.raw_dir / "yuca" / "test_yuca.pdf").write_bytes(ALT_PDF_CONTENT)
        # Archivo no-PDF que no debe aparecer
        (self.raw_dir / "papa" / "readme.txt").write_text("ignored")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_discovers_only_pdfs(self):
        records = discover_pdfs(self.raw_dir, self.tmp)
        filenames = [r["filename"] for r in records]
        self.assertIn("test_papa.pdf", filenames)
        self.assertIn("test_yuca.pdf", filenames)
        self.assertNotIn("readme.txt", filenames)

    def test_crop_inferred_from_subdirectory(self):
        records = discover_pdfs(self.raw_dir, self.tmp)
        by_name = {r["filename"]: r for r in records}
        self.assertEqual(by_name["test_papa.pdf"]["crop"], "papa")
        self.assertEqual(by_name["test_yuca.pdf"]["crop"], "yuca")

    def test_relative_path_contains_no_absolute(self):
        records = discover_pdfs(self.raw_dir, self.tmp)
        for r in records:
            self.assertFalse(r["relative_path"].startswith("/"))


# ---------------------------------------------------------------------------
# Tests de verificación de hashes
# ---------------------------------------------------------------------------

class TestVerifyHashes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.pdf = self.tmp / "raw" / "papa" / "test.pdf"
        self.pdf.parent.mkdir(parents=True)
        self.pdf.write_bytes(FAKE_PDF_CONTENT)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _make_record(self, pdf_path: Path, rel: str, crop: str) -> dict:
        return {
            "relative_path": rel,
            "absolute_path": pdf_path,
            "crop": crop,
            "filename": pdf_path.name,
            "file_size_bytes": pdf_path.stat().st_size,
        }

    def test_hash_ok(self):
        rel = "raw/papa/test.pdf"
        baseline = {rel: FAKE_PDF_HASH}
        records = [self._make_record(self.pdf, rel, "papa")]
        result, warnings = verify_hashes(records, baseline)
        self.assertEqual(result[0]["hash_status"], "ok")
        self.assertEqual(len(warnings), 0)

    def test_hash_changed(self):
        rel = "raw/papa/test.pdf"
        baseline = {rel: ALT_PDF_HASH}  # hash incorrecto
        records = [self._make_record(self.pdf, rel, "papa")]
        result, warnings = verify_hashes(records, baseline)
        self.assertEqual(result[0]["hash_status"], "changed")
        self.assertTrue(any("HASH CAMBIADO" in w for w in warnings))

    def test_new_file_no_baseline(self):
        rel = "raw/papa/test.pdf"
        baseline = {}  # sin baseline
        records = [self._make_record(self.pdf, rel, "papa")]
        result, warnings = verify_hashes(records, baseline)
        self.assertEqual(result[0]["hash_status"], "new")
        self.assertTrue(any("NUEVO" in w for w in warnings))

    def test_missing_from_disk(self):
        rel = "raw/papa/test.pdf"
        baseline = {"raw/papa/ghost.pdf": FAKE_PDF_HASH}
        records = [self._make_record(self.pdf, rel, "papa")]
        _, warnings = verify_hashes(records, baseline)
        self.assertTrue(any("AUSENTE EN DISCO" in w for w in warnings))

    def test_duplicate_content_detected(self):
        """Dos archivos con contenido idéntico generan advertencia de duplicado."""
        dup = self.tmp / "raw" / "yuca" / "dup.pdf"
        dup.parent.mkdir(parents=True, exist_ok=True)
        dup.write_bytes(FAKE_PDF_CONTENT)
        rel1 = "raw/papa/test.pdf"
        rel2 = "raw/yuca/dup.pdf"
        baseline = {rel1: FAKE_PDF_HASH, rel2: FAKE_PDF_HASH}
        records = [
            self._make_record(self.pdf, rel1, "papa"),
            self._make_record(dup, rel2, "yuca"),
        ]
        _, warnings = verify_hashes(records, baseline)
        self.assertTrue(any("DUPLICADO" in w for w in warnings))


# ---------------------------------------------------------------------------
# Tests de clasificación de páginas
# ---------------------------------------------------------------------------

class TestClassifyExtractionStatus(unittest.TestCase):
    def test_error_on_nonzero_returncode(self):
        self.assertEqual(classify_extraction_status("texto", [], 1), "error")

    def test_empty_page(self):
        self.assertEqual(classify_extraction_status("", [], 0), "empty")
        self.assertEqual(classify_extraction_status("   \n  ", [], 0), "empty")

    def test_sparse_page(self):
        short_text = "a" * (SPARSE_THRESHOLD - 1)
        self.assertEqual(classify_extraction_status(short_text, [], 0), "sparse")

    def test_ok_page(self):
        good_text = "a" * (SPARSE_THRESHOLD + 50)
        self.assertEqual(classify_extraction_status(good_text, [], 0), "ok")

    def test_font_warning_not_fatal(self):
        """Advertencias tipográficas no convierten una página ok en error."""
        good_text = "Texto suficientemente largo para ser página válida " * 3
        stderr = ["Warning: Invalid Font Weight"]
        self.assertEqual(classify_extraction_status(good_text, stderr, 0), "ok")


# ---------------------------------------------------------------------------
# Tests de reconciliación de manifiesto
# ---------------------------------------------------------------------------

class TestReconcileManifest(unittest.TestCase):
    def _make_disk_record(self, filename: str, crop: str) -> dict:
        return {
            "filename": filename,
            "relative_path": f"ml/rag/data/raw/{crop}/{filename}",
            "crop": crop,
            "sha256": FAKE_PDF_HASH,
            "hash_status": "ok",
            "file_size_bytes": len(FAKE_PDF_CONTENT),
            "page_count": 10,
            "text_extractable": True,
            "extraction_status": "ok",
        }

    def _make_manifest_entry(self, doc_id: str, filename: str, crop: str) -> dict:
        return {
            "document_id": doc_id,
            "title": "Título de prueba",
            "institution": "INST",
            "authors": [],
            "publication_year": 2024,
            "crop": crop,
            "scientific_name": None,
            "topics": [],
            "language": "es",
            "country": "Colombia",
            "applicable_regions": [],
            "source_url": None,
            "download_url": None,
            "filename": filename,
            "local_path": f"ml/rag/data/raw/{crop}/{filename}",
            "document_format": "pdf",
            "page_count": None,
            "license": None,
            "redistribution_allowed": None,
            "text_extractable": None,
            "requires_ocr": None,
            "quality_score": 85,
            "priority": "alta",
            "verification_status": "registro",
            "verification_date": "2026-12-14",
            "sha256": None,
            "notes": "",
        }

    def test_existing_entry_preserves_id(self):
        disk = [self._make_disk_record("doc.pdf", "papa")]
        manifest = [self._make_manifest_entry("AGR-PAPA-001", "doc.pdf", "papa")]
        result = reconcile_manifest(disk, manifest)
        self.assertEqual(result[0]["document_id"], "AGR-PAPA-001")

    def test_existing_entry_updates_sha256(self):
        disk = [self._make_disk_record("doc.pdf", "papa")]
        manifest = [self._make_manifest_entry("AGR-PAPA-001", "doc.pdf", "papa")]
        result = reconcile_manifest(disk, manifest)
        self.assertEqual(result[0]["sha256"], FAKE_PDF_HASH)

    def test_existing_entry_updates_page_count(self):
        disk = [self._make_disk_record("doc.pdf", "papa")]
        manifest = [self._make_manifest_entry("AGR-PAPA-001", "doc.pdf", "papa")]
        result = reconcile_manifest(disk, manifest)
        self.assertEqual(result[0]["page_count"], 10)

    def test_missing_from_disk_marked_not_on_disk(self):
        disk = []
        manifest = [self._make_manifest_entry("AGR-PAPA-003", "ghost.pdf", "papa")]
        result = reconcile_manifest(disk, manifest)
        self.assertEqual(result[0]["local_status"], "not_on_disk")

    def test_new_file_gets_generated_id(self):
        disk = [self._make_disk_record("nuevo.pdf", "aguacate")]
        manifest = []
        result = reconcile_manifest(disk, manifest)
        self.assertEqual(len(result), 1)
        self.assertIn("NEW-", result[0]["document_id"])

    def test_new_file_editorial_metadata_null(self):
        """Archivos nuevos no deben tener títulos, autores ni URLs inventados."""
        disk = [self._make_disk_record("nuevo.pdf", "aguacate")]
        manifest = []
        result = reconcile_manifest(disk, manifest)
        entry = result[0]
        self.assertIsNone(entry["title"])
        self.assertIsNone(entry["institution"])
        self.assertIsNone(entry["source_url"])
        self.assertIsNone(entry["publication_year"])

    def test_preserves_all_editorial_metadata(self):
        """Los metadatos editoriales del manifiesto original no se pierden."""
        disk = [self._make_disk_record("doc.pdf", "papa")]
        manifest = [self._make_manifest_entry("AGR-PAPA-001", "doc.pdf", "papa")]
        result = reconcile_manifest(disk, manifest)
        self.assertEqual(result[0]["title"], "Título de prueba")
        self.assertEqual(result[0]["quality_score"], 85)


# ---------------------------------------------------------------------------
# Tests de pipeline completo (con mocks)
# ---------------------------------------------------------------------------

class TestRunPipelineDryRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.raw_dir = self.tmp / "raw"
        self.processed_dir = self.tmp / "processed"
        self.metadata_dir = self.tmp / "metadata"
        self.metadata_dir.mkdir(parents=True)

        # Un PDF sintético
        (self.raw_dir / "papa").mkdir(parents=True)
        pdf_path = self.raw_dir / "papa" / "test.pdf"
        pdf_path.write_bytes(FAKE_PDF_CONTENT)

        # Checksums con el hash correcto
        (self.metadata_dir / "checksums.sha256").write_text(
            f"{FAKE_PDF_HASH}  raw/papa/test.pdf\n", encoding="utf-8"
        )
        # Manifiesto vacío
        (self.metadata_dir / "document_manifest.json").write_text("[]", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(5, []))
    def test_dry_run_writes_nothing(self, mock_pdfinfo):
        code = run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=True,
            verbose=False,
        )
        self.assertEqual(code, 3)
        self.assertFalse((self.processed_dir / "pages.jsonl").exists())
        self.assertFalse((self.metadata_dir / "ingestion_report.json").exists())
        self.assertFalse((self.metadata_dir / "document_manifest_reconciled.json").exists())

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(5, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_full_pipeline_produces_jsonl(self, mock_extract, mock_pdfinfo):
        good_text = "Contenido agrícola de prueba " * 10
        mock_extract.return_value = (good_text, [], 0)
        code = run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        self.assertIn(code, (0, 2))
        jsonl_path = self.processed_dir / "pages.jsonl"
        self.assertTrue(jsonl_path.exists())
        lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 5)
        required_fields = {
            "document_id", "page_number", "text", "extraction_status",
            "document_sha256", "chunking_exclude",
        }
        for line in lines:
            rec = json.loads(line)
            for field in required_fields:
                self.assertIn(field, rec, f"Campo ausente: {field}")
            self.assertNotIn("/home", rec.get("relative_path", ""))  # sin rutas absolutas

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(3, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_idempotencia_no_duplicate_records(self, mock_extract, mock_pdfinfo):
        """Ejecutar dos veces produce el mismo JSONL sin duplicar registros."""
        good_text = "Texto de prueba idempotente " * 10
        mock_extract.return_value = (good_text, [], 0)
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        lines_first = (self.processed_dir / "pages.jsonl").read_text().strip().splitlines()
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        lines_second = (self.processed_dir / "pages.jsonl").read_text().strip().splitlines()
        self.assertEqual(len(lines_first), len(lines_second))

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_empty_pages_marked_correctly(self, mock_extract, mock_pdfinfo):
        """Páginas vacías tienen extraction_status=empty y chunking_exclude=True."""
        mock_extract.return_value = ("", [], 0)
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        lines = (self.processed_dir / "pages.jsonl").read_text().strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            self.assertEqual(rec["extraction_status"], "empty")
            self.assertTrue(rec["chunking_exclude"],
                            "Páginas vacías deben tener chunking_exclude=True")

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_extraction_error_exit_code_2(self, mock_extract, mock_pdfinfo):
        mock_extract.return_value = ("", [], 1)  # returncode != 0 → error
        code = run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        self.assertEqual(code, 2)

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(1, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_font_warning_not_fatal(self, mock_extract, mock_pdfinfo):
        """Advertencias tipográficas en stderr no detienen la pipeline."""
        good_text = "Texto válido suficientemente largo para prueba " * 5
        mock_extract.return_value = (good_text, ["Warning: Invalid Font Weight"], 0)
        code = run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        # 0 o 2 (advertencias no fatales pueden subir a 2); no debe ser 1
        self.assertNotEqual(code, 1)
        self.assertTrue((self.processed_dir / "pages.jsonl").exists())

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_trazabilidad_document_id_en_jsonl(self, mock_extract, mock_pdfinfo):
        """Cada registro JSONL incluye document_id trazable al manifiesto."""
        # Crear manifiesto con la entrada del fixture
        manifest = [{
            "document_id": "TEST-PAPA-001",
            "filename": "test.pdf",
            "title": "Test",
            "institution": "TEST",
            "authors": [],
            "publication_year": 2024,
            "crop": "papa",
            "scientific_name": None,
            "topics": [],
            "language": "es",
            "country": "Colombia",
            "applicable_regions": [],
            "source_url": None,
            "download_url": None,
            "local_path": "raw/papa/test.pdf",
            "document_format": "pdf",
            "page_count": None,
            "license": None,
            "redistribution_allowed": None,
            "text_extractable": None,
            "requires_ocr": None,
            "quality_score": 80,
            "priority": "alta",
            "verification_status": "registro",
            "verification_date": "2026-12-14",
            "sha256": None,
            "notes": "",
        }]
        (self.metadata_dir / "document_manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        good_text = "Texto para trazabilidad " * 10
        mock_extract.return_value = (good_text, [], 0)
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        lines = (self.processed_dir / "pages.jsonl").read_text().strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            self.assertEqual(rec["document_id"], "TEST-PAPA-001")

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_report_generated(self, mock_extract, mock_pdfinfo):
        mock_extract.return_value = ("Texto de prueba suficientemente largo " * 5, [], 0)
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        report_path = self.metadata_dir / "ingestion_report.json"
        self.assertTrue(report_path.exists())
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertIn("summary", report)
        self.assertIn("per_document", report)
        self.assertIn("page_quality", report)

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_reconciled_manifest_generated(self, mock_extract, mock_pdfinfo):
        mock_extract.return_value = ("Texto largo de prueba " * 10, [], 0)
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        rec_path = self.metadata_dir / "document_manifest_reconciled.json"
        self.assertTrue(rec_path.exists())
        entries = json.loads(rec_path.read_text(encoding="utf-8"))
        self.assertIsInstance(entries, list)
        self.assertGreater(len(entries), 0)

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_sparse_pages_not_excluded_from_chunking(self, mock_extract, mock_pdfinfo):
        """Páginas escasas conservan chunking_exclude=False para evaluación posterior."""
        sparse_text = "a" * (SPARSE_THRESHOLD - 1)  # < umbral → sparse
        mock_extract.return_value = (sparse_text, [], 0)
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        lines = (self.processed_dir / "pages.jsonl").read_text().strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            self.assertEqual(rec["extraction_status"], "sparse")
            self.assertFalse(rec["chunking_exclude"],
                             "Páginas escasas NO deben excluirse del chunking automáticamente")

    @patch("ml.rag.ingestion.get_pdf_info", return_value=(2, []))
    @patch("ml.rag.ingestion.extract_page_text")
    def test_no_ghost_ids_in_jsonl(self, mock_extract, mock_pdfinfo):
        """El JSONL no debe contener IDs de documentos eliminados (AGR-PAPA-003 etc.)."""
        good_text = "Texto suficiente para prueba de IDs " * 5
        mock_extract.return_value = (good_text, [], 0)
        manifest = [{
            "document_id": "TEST-PAPA-999",
            "filename": "test.pdf",
            "title": "Test ghost IDs",
            "institution": "TEST",
            "authors": [],
            "publication_year": 2024,
            "crop": "papa",
            "scientific_name": None,
            "topics": [],
            "language": "es",
            "country": "Colombia",
            "applicable_regions": [],
            "source_url": None,
            "download_url": None,
            "local_path": "raw/papa/test.pdf",
            "document_format": "pdf",
            "page_count": None,
            "license": None,
            "redistribution_allowed": None,
            "text_extractable": None,
            "requires_ocr": None,
            "quality_score": 80,
            "priority": "alta",
            "verification_status": "registro",
            "verification_date": "2026-12-14",
            "sha256": None,
            "notes": "",
        }]
        (self.metadata_dir / "document_manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        run_pipeline(
            raw_dir=self.raw_dir,
            processed_dir=self.processed_dir,
            metadata_dir=self.metadata_dir,
            repo_root=self.tmp,
            dry_run=False,
            verbose=False,
        )
        ghost_ids = {"AGR-PAPA-003", "AGR-YUCA-003", "AGR-GENERAL-003"}
        lines = (self.processed_dir / "pages.jsonl").read_text().strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            doc_id = rec.get("document_id", "")
            self.assertNotIn(doc_id, ghost_ids,
                             f"ID de documento eliminado en JSONL: {doc_id}")


# ---------------------------------------------------------------------------
# Tests de get_pdf_info (integración — requiere pdfinfo real)
# ---------------------------------------------------------------------------

class TestGetPdfInfoIntegration(unittest.TestCase):
    """Prueba get_pdf_info con un PDF sintético mínimo.
    Se omite si pdfinfo no está disponible (entorno CI sin Poppler).
    """

    @unittest.skipUnless(shutil.which("pdfinfo"), "pdfinfo no disponible")
    def test_pdfinfo_on_nonpdf_returns_zero_or_error(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
            fh.write(b"not a real pdf")
            tmp = Path(fh.name)
        try:
            count, stderr = get_pdf_info(tmp)
            self.assertIsInstance(count, int)
        finally:
            tmp.unlink()
