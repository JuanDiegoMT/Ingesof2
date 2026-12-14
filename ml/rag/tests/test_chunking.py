"""
Pruebas — AgroDecide Incremento 02: Chunking
=============================================
Cubre: normalización, límites de tokens, overlap, cobertura, IDs deterministas,
procedencia, aislamiento entre documentos, páginas vacías/escasas, input inválido,
ejecución repetida, IDs fantasma, integración real con tokenizer.
"""

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ml.rag.chunking import (
    MODEL_MAX_TOKENS,
    PASSAGE_PREFIX,
    chunk_page,
    count_tokens,
    count_tokens_with_prefix,
    load_tokenizer,
    run_chunking,
    sha256_text,
)
from ml.rag.preprocessing import preprocess


# ---------------------------------------------------------------------------
# Tokenizer real (cargado una vez para todos los tests de integración)
# ---------------------------------------------------------------------------

_REAL_TOKENIZER = None


def get_real_tokenizer():
    global _REAL_TOKENIZER
    if _REAL_TOKENIZER is None:
        try:
            _REAL_TOKENIZER = load_tokenizer("intfloat/multilingual-e5-small")
        except Exception:
            _REAL_TOKENIZER = "unavailable"
    return _REAL_TOKENIZER


def real_tok_available():
    t = get_real_tokenizer()
    return t != "unavailable" and t is not None


# ---------------------------------------------------------------------------
# Tokenizer mock (para tests unitarios sin red)
# ---------------------------------------------------------------------------

def make_mock_tokenizer(tokens_per_word: int = 1):
    """
    Mock de tokenizer que asigna `tokens_per_word` tokens por palabra.
    Soporta encode(), decode() y __call__ con offset_mapping.
    """
    tok = MagicMock()
    tok.vocab_size = 250002
    tok.model_max_length = 512

    def _encode(text, add_special_tokens=False, **kwargs):
        words = text.split()
        ids = list(range(1, len(words) * tokens_per_word + 1))
        if add_special_tokens:
            ids = [0] + ids + [2]
        return ids

    def _decode(ids, skip_special_tokens=True, **kwargs):
        # Reconstruir aproximado: cada `tokens_per_word` IDs → una palabra
        words = []
        for i in range(0, len(ids), tokens_per_word):
            words.append(f"word{ids[i] if i < len(ids) else 0}")
        return " ".join(words)

    def _call(text, return_offsets_mapping=False, add_special_tokens=False,
              truncation=False, **kwargs):
        words = text.split()
        ids = list(range(1, len(words) * tokens_per_word + 1))
        result = MagicMock()
        result.__getitem__ = lambda self, key: (
            ids if key == "input_ids" else
            [(i * 5, i * 5 + 4) for i in range(len(ids))]
            if key == "offset_mapping" else []
        )
        result.get = lambda key, default=None: (
            ids if key == "input_ids" else
            [(i * 5, i * 5 + 4) for i in range(len(ids))]
            if key == "offset_mapping" else default
        )
        # For dict-style access in chunk_page
        mapping = {
            "input_ids": ids,
            "offset_mapping": [(i * 5, i * 5 + 4) for i in range(len(ids))],
        }
        result.__getitem__.side_effect = lambda k: mapping[k]
        return result

    tok.encode.side_effect = _encode
    tok.decode.side_effect = _decode
    tok.side_effect = _call
    return tok


# ---------------------------------------------------------------------------
# Helpers de fixtures
# ---------------------------------------------------------------------------

FAKE_MANIFEST_ENTRY = {
    "document_id": "AGR-TEST-001",
    "title": "Documento de prueba",
    "institution": "TEST",
    "authors": [],
    "publication_year": 2024,
    "crop": "papa",
    "language": "es",
    "source_url": "https://example.com/test.pdf",
    "license": "CC BY 4.0",
    "filename": "test.pdf",
    "local_path": "ml/rag/data/raw/papa/test.pdf",
    "sha256": "abc123",
    "page_count": 10,
}

CONFIG_YAML = """\
embedding_model: intfloat/multilingual-e5-small
chunk_size: 10
chunk_overlap: 2
"""


def _make_pipeline_fixture(tmp_dir: Path, pages: list[dict], config_yaml: str = CONFIG_YAML):
    """Crea estructura de directorios y archivos para run_chunking."""
    pages_dir = tmp_dir / "processed"
    pages_dir.mkdir(parents=True)
    chunks_dir = tmp_dir / "chunks"
    metadata_dir = tmp_dir / "metadata"
    metadata_dir.mkdir(parents=True)

    pages_file = pages_dir / "pages.jsonl"
    with open(pages_file, "w", encoding="utf-8") as f:
        for p in pages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    manifest_path = metadata_dir / "document_manifest.json"
    manifest_path.write_text(json.dumps([FAKE_MANIFEST_ENTRY]), encoding="utf-8")

    config_path = tmp_dir / "config.yaml"
    config_path.write_text(config_yaml, encoding="utf-8")

    return pages_file, chunks_dir, metadata_dir, manifest_path, config_path


def _make_page(doc_id="AGR-TEST-001", page_number=1, text="texto de prueba " * 20,
               exclude=False, status="ok"):
    return {
        "document_id": doc_id,
        "document_sha256": "sha256test",
        "crop": "papa",
        "relative_path": "ml/rag/data/raw/papa/test.pdf",
        "page_number": page_number,
        "page_count": 10,
        "text": text,
        "character_count": len(text),
        "extraction_status": status,
        "extraction_method": "pdftotext-poppler",
        "chunking_exclude": exclude,
    }


# ---------------------------------------------------------------------------
# Tests unitarios de sha256_text
# ---------------------------------------------------------------------------

class TestSha256Text(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(sha256_text("hola"), sha256_text("hola"))

    def test_different_texts(self):
        self.assertNotEqual(sha256_text("hola"), sha256_text("mundo"))

    def test_unicode(self):
        h = sha256_text("nitrógeno 50 kg/ha")
        self.assertEqual(len(h), 64)


# ---------------------------------------------------------------------------
# Tests de count_tokens con tokenizer real
# ---------------------------------------------------------------------------

class TestCountTokensReal(unittest.TestCase):
    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_count_increases_with_text(self):
        tok = get_real_tokenizer()
        t1 = count_tokens(tok, "a")
        t2 = count_tokens(tok, "a " * 100)
        self.assertGreater(t2, t1)

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_prefix_overhead(self):
        tok = get_real_tokenizer()
        base = count_tokens(tok, "texto de prueba", add_special_tokens=True)
        with_prefix = count_tokens_with_prefix(tok, "texto de prueba")
        # Con prefijo debe tener más tokens
        self.assertGreater(with_prefix, base - 1)

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_passage_prefix_within_budget(self):
        """Un chunk de 384 tokens con prefijo debe caber en 512."""
        tok = get_real_tokenizer()
        # Generar texto de ~384 tokens
        words = ["cultivo"] * 384
        text = " ".join(words)
        ids = tok.encode(text, add_special_tokens=False)
        text_384 = tok.decode(ids[:384], skip_special_tokens=True)
        full = count_tokens_with_prefix(tok, text_384)
        self.assertLessEqual(full, MODEL_MAX_TOKENS,
                             f"384 tokens + prefijo = {full} > {MODEL_MAX_TOKENS}")

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_unicode_accents_tokenized(self):
        tok = get_real_tokenizer()
        n = count_tokens(tok, "nitrógeno fósforo potasio")
        self.assertGreater(n, 0)

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_encode_decode_coverage(self):
        """Decodificar tokens re-codificados debe cubrir el texto original."""
        tok = get_real_tokenizer()
        text = "El cultivo de papa requiere pH entre 5.5 y 6.5 kg/ha."
        ids = tok.encode(text, add_special_tokens=False)
        decoded = tok.decode(ids, skip_special_tokens=True)
        # El texto decodificado debe contener las palabras clave
        for word in ["papa", "pH", "5.5", "6.5"]:
            self.assertIn(word, decoded, f"'{word}' perdido tras encode→decode")


# ---------------------------------------------------------------------------
# Tests unitarios de chunk_page (con mock)
# ---------------------------------------------------------------------------

class TestChunkPageMock(unittest.TestCase):
    """Tests de lógica de chunking sin dependencia del tokenizer real."""

    def setUp(self):
        # Tokenizer mock: cada palabra = 1 token
        self.tok = make_mock_tokenizer(tokens_per_word=1)

    def _run(self, text, chunk_size=10, overlap=2):
        return chunk_page(
            tokenizer=self.tok,
            text=text,
            document_id="AGR-TEST-001",
            document_sha256="sha256test",
            crop="papa",
            relative_path="ml/rag/data/raw/papa/test.pdf",
            page_number=3,
            page_count=10,
            chunk_size=chunk_size,
            overlap=overlap,
            page_chunk_offset=0,
        )

    def test_no_chunks_for_empty_text(self):
        chunks = self._run("")
        self.assertEqual(len(chunks), 0)

    def test_no_chunks_for_whitespace(self):
        chunks = self._run("   \n\n   ")
        self.assertEqual(len(chunks), 0)

    def test_short_text_one_chunk(self):
        text = " ".join([f"w{i}" for i in range(5)])  # 5 tokens < chunk_size 10
        chunks = self._run(text, chunk_size=10, overlap=2)
        self.assertGreater(len(chunks), 0)

    def test_chunk_ids_contain_document_id(self):
        text = " ".join([f"w{i}" for i in range(50)])
        chunks = self._run(text)
        for c in chunks:
            self.assertIn("AGR-TEST-001", c["chunk_id"])

    def test_chunk_ids_contain_page_number(self):
        text = " ".join([f"w{i}" for i in range(50)])
        chunks = self._run(text)
        for c in chunks:
            self.assertIn("p0003", c["chunk_id"])

    def test_chunk_ids_are_unique(self):
        text = " ".join([f"w{i}" for i in range(100)])
        chunks = self._run(text)
        ids = [c["chunk_id"] for c in chunks]
        self.assertEqual(len(ids), len(set(ids)))

    def test_required_fields_present(self):
        text = " ".join([f"w{i}" for i in range(30)])
        chunks = self._run(text)
        self.assertGreater(len(chunks), 0)
        required = {
            "chunk_id", "document_id", "crop", "chunk_index",
            "page_start", "page_end", "chunk_text", "token_count",
            "token_count_with_prefix", "content_hash", "document_sha256",
            "relative_path", "page_count",
        }
        for c in chunks:
            for field in required:
                self.assertIn(field, c, f"Campo ausente: {field}")

    def test_page_start_equals_page_end_single_page(self):
        text = " ".join([f"w{i}" for i in range(30)])
        chunks = self._run(text)
        for c in chunks:
            self.assertEqual(c["page_start"], c["page_end"])
            self.assertEqual(c["page_start"], 3)

    def test_no_empty_chunk_text(self):
        text = " ".join([f"w{i}" for i in range(50)])
        chunks = self._run(text)
        for c in chunks:
            self.assertTrue(c["chunk_text"].strip(),
                            f"Chunk vacío: {c['chunk_id']}")

    def test_content_hash_is_sha256(self):
        text = " ".join([f"w{i}" for i in range(20)])
        chunks = self._run(text)
        for c in chunks:
            expected = sha256_text(c["chunk_text"])
            self.assertEqual(c["content_hash"], expected)

    def test_document_sha256_propagated(self):
        text = " ".join([f"w{i}" for i in range(20)])
        chunks = self._run(text)
        for c in chunks:
            self.assertEqual(c["document_sha256"], "sha256test")

    def test_chunk_index_monotonically_increasing(self):
        text = " ".join([f"w{i}" for i in range(100)])
        chunks = self._run(text)
        indices = [c["chunk_index"] for c in chunks]
        self.assertEqual(indices, sorted(indices))

    def test_deterministic_same_input(self):
        """Misma entrada → mismos chunk_ids y textos."""
        text = " ".join([f"cultivo{i}" for i in range(60)])
        chunks1 = self._run(text)
        chunks2 = self._run(text)
        self.assertEqual(
            [c["chunk_id"] for c in chunks1],
            [c["chunk_id"] for c in chunks2],
        )
        self.assertEqual(
            [c["chunk_text"] for c in chunks1],
            [c["chunk_text"] for c in chunks2],
        )


# ---------------------------------------------------------------------------
# Tests de chunk_page con tokenizer real
# ---------------------------------------------------------------------------

class TestChunkPageReal(unittest.TestCase):
    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_token_count_within_budget(self):
        tok = get_real_tokenizer()
        text = "El cultivo de papa requiere cuidados especiales. " * 60
        chunks = chunk_page(
            tok, text, "AGR-TEST-001", "sha256", "papa",
            "path/test.pdf", 1, 10, 384, 64, 0,
        )
        for c in chunks:
            self.assertLessEqual(
                c["token_count_with_prefix"], MODEL_MAX_TOKENS,
                f"Chunk {c['chunk_id']} excede {MODEL_MAX_TOKENS} tokens: "
                f"{c['token_count_with_prefix']}"
            )

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_no_empty_chunks(self):
        tok = get_real_tokenizer()
        text = "Texto agrícola de prueba para verificar chunking. " * 50
        chunks = chunk_page(tok, text, "AGR-TEST-001", "sha", "papa",
                            "p.pdf", 1, 10, 384, 64, 0)
        for c in chunks:
            self.assertTrue(c["chunk_text"].strip())

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_unique_chunk_ids(self):
        tok = get_real_tokenizer()
        text = "nitrógeno fósforo potasio " * 100
        chunks = chunk_page(tok, text, "AGR-TEST-001", "sha", "papa",
                            "p.pdf", 5, 20, 384, 64, 0)
        ids = [c["chunk_id"] for c in chunks]
        self.assertEqual(len(ids), len(set(ids)))

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_sparse_page_processed(self):
        """Páginas escasas (texto corto) deben producir al menos un chunk."""
        tok = get_real_tokenizer()
        text = "Papa variedad criolla."  # texto muy corto
        chunks = chunk_page(tok, text, "AGR-TEST-001", "sha", "papa",
                            "p.pdf", 1, 10, 384, 64, 0)
        self.assertGreater(len(chunks), 0,
                           "Página escasa debe generar al menos un chunk")

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_unicode_text_processed(self):
        tok = get_real_tokenizer()
        text = "Aplicar 50 kg/ha de nitrógeno (N), 30 kg/ha de fósforo (P₂O₅)." * 20
        chunks = chunk_page(tok, text, "AGR-TEST-001", "sha", "papa",
                            "p.pdf", 1, 10, 384, 64, 0)
        self.assertGreater(len(chunks), 0)
        for c in chunks:
            self.assertIn("nitrógeno", c["chunk_text"])


# ---------------------------------------------------------------------------
# Tests de pipeline completa (run_chunking)
# ---------------------------------------------------------------------------

class TestRunChunking(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _run(self, pages, config_yaml=CONFIG_YAML, dry_run=False, tokenizer=None):
        pf, cd, md, mf, cfg = _make_pipeline_fixture(self.tmp, pages, config_yaml)
        if tokenizer is None and real_tok_available():
            tokenizer = get_real_tokenizer()
        with patch("ml.rag.chunking.load_tokenizer", return_value=tokenizer):
            code = run_chunking(
                pages_file=pf,
                chunks_dir=cd,
                metadata_dir=md,
                manifest_path=mf,
                config_path=cfg,
                dry_run=dry_run,
                verbose=False,
            )
        return code, cd / "chunks.jsonl", md / "chunking_report.json"

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_dry_run_writes_nothing(self):
        pages = [_make_page()]
        pf, cd, md, mf, cfg = _make_pipeline_fixture(self.tmp, pages)
        code = run_chunking(
            pages_file=pf, chunks_dir=cd, metadata_dir=md,
            manifest_path=mf, config_path=cfg, dry_run=True, verbose=False,
        )
        self.assertEqual(code, 3)
        self.assertFalse((cd / "chunks.jsonl").exists())
        self.assertFalse((md / "chunking_report.json").exists())

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_excluded_pages_produce_no_chunks(self):
        pages = [
            _make_page(page_number=1, text="", exclude=True),
            _make_page(page_number=2, text="texto válido " * 30, exclude=False),
        ]
        code, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        records = [json.loads(l) for l in lines]
        # Ningún chunk debe venir de la página excluida
        for r in records:
            self.assertEqual(r["page_start"], 2)

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_no_ghost_document_ids(self):
        pages = [_make_page(text="texto de prueba " * 30)]
        _, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        ghost = {"AGR-PAPA-003", "AGR-YUCA-003", "AGR-GENERAL-003"}
        for line in lines:
            rec = json.loads(line)
            self.assertNotIn(rec["document_id"], ghost)

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_no_duplicate_chunk_ids(self):
        pages = [_make_page(page_number=i, text="texto de prueba " * 30)
                 for i in range(1, 6)]
        _, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        ids = [json.loads(l)["chunk_id"] for l in lines]
        self.assertEqual(len(ids), len(set(ids)),
                         f"IDs duplicados: {[i for i in ids if ids.count(i) > 1][:5]}")

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_idempotencia(self):
        """Dos ejecuciones con la misma entrada producen el mismo JSONL."""
        pages = [_make_page(page_number=i, text="cultivo de papa " * 25)
                 for i in range(1, 4)]
        pf, cd, md, mf, cfg = _make_pipeline_fixture(self.tmp, pages)

        def _run_once():
            with patch("ml.rag.chunking.load_tokenizer", return_value=get_real_tokenizer()):
                run_chunking(pages_file=pf, chunks_dir=cd, metadata_dir=md,
                             manifest_path=mf, config_path=cfg, verbose=False)
            return (cd / "chunks.jsonl").read_bytes()

        h1 = hashlib.sha256(_run_once()).hexdigest()
        # Segunda ejecución (sobreescribe)
        h2 = hashlib.sha256(_run_once()).hexdigest()
        self.assertEqual(h1, h2, "Dos ejecuciones producen JSONL diferente")

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_tokens_within_budget(self):
        pages = [_make_page(text="El cultivo de papa requiere cuidados. " * 50)]
        _, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            self.assertLessEqual(
                rec["token_count_with_prefix"], MODEL_MAX_TOKENS,
                f"Chunk {rec['chunk_id']} excede {MODEL_MAX_TOKENS}"
            )

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_manifest_metadata_in_chunks(self):
        """Título, URL y licencia del manifiesto se propagan a cada chunk."""
        pages = [_make_page(text="texto agrícola " * 30)]
        _, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            self.assertEqual(rec.get("title"), "Documento de prueba")
            self.assertEqual(rec.get("license"), "CC BY 4.0")

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_report_generated(self):
        pages = [_make_page(text="texto de prueba " * 30)]
        _, _, report_file = self._run(pages)
        self.assertTrue(report_file.exists())
        report = json.loads(report_file.read_text(encoding="utf-8"))
        self.assertIn("token_stats", report)
        self.assertIn("by_crop", report)
        self.assertIn("parameters", report)
        self.assertIn("tokenizer", report)
        self.assertIn("quality", report)
        self.assertEqual(report["quality"]["empty_chunks"], 0)
        self.assertEqual(report["quality"]["duplicate_ids"], 0)

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_document_isolation(self):
        """Chunks de un documento no deben mezclar IDs con otro."""
        pages = [
            _make_page(doc_id="AGR-TEST-001", page_number=1,
                       text="papa cultivo suelo " * 30),
            _make_page(doc_id="AGR-TEST-002", page_number=1,
                       text="yuca semilla cosecha " * 30),
        ]
        # Añadir segunda entrada al manifiesto
        pf, cd, md, mf, cfg = _make_pipeline_fixture(self.tmp, pages)
        manifest = json.loads(mf.read_text())
        manifest.append({**FAKE_MANIFEST_ENTRY, "document_id": "AGR-TEST-002",
                         "crop": "yuca"})
        mf.write_text(json.dumps(manifest), encoding="utf-8")
        with patch("ml.rag.chunking.load_tokenizer", return_value=get_real_tokenizer()):
            run_chunking(pages_file=pf, chunks_dir=cd, metadata_dir=md,
                         manifest_path=mf, config_path=cfg, verbose=False)
        lines = (cd / "chunks.jsonl").read_text(encoding="utf-8").strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            if rec["document_id"] == "AGR-TEST-001":
                self.assertIn("AGR-TEST-001", rec["chunk_id"])
            if rec["document_id"] == "AGR-TEST-002":
                self.assertIn("AGR-TEST-002", rec["chunk_id"])

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_sparse_page_included(self):
        """Páginas escasas (sparse, chunking_exclude=False) generan chunks."""
        pages = [_make_page(text="Papa variedad criolla.", status="sparse", exclude=False)]
        _, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        self.assertGreater(len(lines), 0,
                           "Páginas escasas deben generar al menos un chunk")

    @unittest.skipUnless(real_tok_available(), "tokenizer no disponible")
    def test_provenance_fields(self):
        """Cada chunk tiene page_start, page_end, document_id y document_sha256."""
        pages = [_make_page(page_number=7, text="texto de prueba " * 30)]
        _, chunks_file, _ = self._run(pages)
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        for line in lines:
            rec = json.loads(line)
            self.assertEqual(rec["page_start"], 7)
            self.assertEqual(rec["page_end"], 7)
            self.assertEqual(rec["document_id"], "AGR-TEST-001")
            self.assertEqual(rec["document_sha256"], "sha256test")


# ---------------------------------------------------------------------------
# Test de integración real: corpus completo (omitir si tokenizer/datos ausentes)
# ---------------------------------------------------------------------------

class TestIntegrationRealCorpus(unittest.TestCase):
    """
    Procesa páginas reales del corpus.
    Se omite si el corpus o el tokenizer no están disponibles.
    """
    PAGES_FILE = Path("ml/rag/data/processed/pages.jsonl")
    MANIFEST = Path("ml/rag/data/metadata/document_manifest.json")
    CONFIG = Path("ml/rag/config.yaml")

    def _corpus_available(self):
        return (self.PAGES_FILE.exists() and
                self.MANIFEST.exists() and
                self.CONFIG.exists() and
                real_tok_available())

    @unittest.skipUnless(
        Path("ml/rag/data/processed/pages.jsonl").exists() and real_tok_available(),
        "Corpus o tokenizer no disponibles"
    )
    def test_real_corpus_no_duplicate_ids(self):
        chunks_file = Path("ml/rag/data/chunks/chunks.jsonl")
        if not chunks_file.exists():
            self.skipTest("chunks.jsonl no generado aún")
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        ids = [json.loads(l)["chunk_id"] for l in lines]
        dup = [i for i in set(ids) if ids.count(i) > 1]
        self.assertEqual(dup, [], f"IDs duplicados: {dup[:5]}")

    @unittest.skipUnless(
        Path("ml/rag/data/processed/pages.jsonl").exists() and real_tok_available(),
        "Corpus o tokenizer no disponibles"
    )
    def test_real_corpus_tokens_within_budget(self):
        chunks_file = Path("ml/rag/data/chunks/chunks.jsonl")
        if not chunks_file.exists():
            self.skipTest("chunks.jsonl no generado aún")
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        over = [json.loads(l) for l in lines
                if json.loads(l)["token_count_with_prefix"] > MODEL_MAX_TOKENS]
        self.assertEqual(len(over), 0,
                         f"{len(over)} chunks exceden {MODEL_MAX_TOKENS} tokens")

    @unittest.skipUnless(
        Path("ml/rag/data/processed/pages.jsonl").exists() and real_tok_available(),
        "Corpus o tokenizer no disponibles"
    )
    def test_real_corpus_no_ghost_ids(self):
        chunks_file = Path("ml/rag/data/chunks/chunks.jsonl")
        if not chunks_file.exists():
            self.skipTest("chunks.jsonl no generado aún")
        ghost = {"AGR-PAPA-003", "AGR-YUCA-003", "AGR-GENERAL-003"}
        lines = chunks_file.read_text(encoding="utf-8").strip().splitlines()
        found = {json.loads(l)["document_id"] for l in lines} & ghost
        self.assertEqual(found, set(), f"IDs fantasma en chunks: {found}")

    @unittest.skipUnless(
        Path("ml/rag/data/processed/pages.jsonl").exists() and real_tok_available(),
        "Corpus o tokenizer no disponibles"
    )
    def test_real_corpus_idempotencia_sha256(self):
        """Dos ejecuciones del corpus real producen el mismo chunks.jsonl."""
        chunks_file = Path("ml/rag/data/chunks/chunks.jsonl")
        if not chunks_file.exists():
            self.skipTest("chunks.jsonl no generado aún — ejecutar pipeline primero")
        h1 = hashlib.sha256(chunks_file.read_bytes()).hexdigest()
        # Segunda ejecución (sobreescribe)
        code = run_chunking(
            pages_file=self.PAGES_FILE,
            chunks_dir=Path("ml/rag/data/chunks"),
            metadata_dir=Path("ml/rag/data/metadata"),
            manifest_path=self.MANIFEST,
            config_path=self.CONFIG,
            verbose=False,
        )
        self.assertIn(code, (0, 2))
        h2 = hashlib.sha256(chunks_file.read_bytes()).hexdigest()
        self.assertEqual(h1, h2, "Segunda ejecución produce JSONL diferente")


if __name__ == "__main__":
    unittest.main(verbosity=2)
