"""
Pruebas — AgroDecide Incremento 03: Embeddings
Incluye tests unitarios con dobles y smoke test real del modelo.
"""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ml.rag.embeddings import (
    EMBED_DIM, DTYPE, MODEL_MAX_TOKENS, PASSAGE_PREFIX, QUERY_PREFIX,
    l2_normalize, mean_pooling, prepare_passage, prepare_query,
    sha256_text, validate_embeddings,
)


# ---------------------------------------------------------------------------
# Tests unitarios sin descarga de red
# ---------------------------------------------------------------------------

class TestPrepareText(unittest.TestCase):
    def test_passage_prefix(self):
        self.assertTrue(prepare_passage("texto").startswith(PASSAGE_PREFIX))

    def test_query_prefix(self):
        self.assertTrue(prepare_query("consulta").startswith(QUERY_PREFIX))

    def test_passage_contains_original(self):
        self.assertIn("nitrógeno", prepare_passage("nitrógeno 50 kg/ha"))


class TestMeanPooling(unittest.TestCase):
    def _run(self, hidden, mask):
        import torch
        h = torch.tensor(hidden, dtype=torch.float32)
        m = torch.tensor(mask, dtype=torch.long)
        return mean_pooling(h, m).numpy()

    def test_full_mask(self):
        # B=1, T=3, D=4 — todos válidos
        hidden = [[[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]]
        mask = [[1, 1, 1]]
        result = self._run(hidden, mask)
        expected = np.array([[1/3, 1/3, 1/3, 0]], dtype=np.float32)
        np.testing.assert_allclose(result, expected, atol=1e-6)

    def test_padding_excluded(self):
        # B=1, T=3, D=2 — tercer token es padding
        hidden = [[[1, 0], [0, 1], [9, 9]]]
        mask = [[1, 1, 0]]
        result = self._run(hidden, mask)
        expected = np.array([[0.5, 0.5]], dtype=np.float32)
        np.testing.assert_allclose(result, expected, atol=1e-6)

    def test_all_padding_no_nan(self):
        # Todos padding — no debe producir NaN por clamp
        hidden = [[[1, 2], [3, 4]]]
        mask = [[0, 0]]
        result = self._run(hidden, mask)
        self.assertFalse(np.isnan(result).any())


class TestL2Normalize(unittest.TestCase):
    def test_unit_norm(self):
        vecs = np.array([[3.0, 4.0]], dtype=np.float32)
        norm = l2_normalize(vecs)
        np.testing.assert_allclose(np.linalg.norm(norm, axis=1), [1.0], atol=1e-6)

    def test_batch(self):
        vecs = np.random.randn(10, EMBED_DIM).astype(np.float32)
        norm = l2_normalize(vecs)
        norms = np.linalg.norm(norm, axis=1)
        np.testing.assert_allclose(norms, np.ones(10), atol=1e-5)

    def test_zero_vector_no_nan(self):
        vecs = np.zeros((1, EMBED_DIM), dtype=np.float32)
        result = l2_normalize(vecs)
        self.assertFalse(np.isnan(result).any())

    def test_dtype_preserved(self):
        vecs = np.ones((5, EMBED_DIM), dtype=np.float32)
        self.assertEqual(l2_normalize(vecs).dtype, DTYPE)


class TestValidateEmbeddings(unittest.TestCase):
    def _good_matrix(self, n=10):
        m = np.random.randn(n, EMBED_DIM).astype(np.float32)
        return l2_normalize(m)

    def test_valid_no_warnings(self):
        warnings = validate_embeddings(self._good_matrix())
        self.assertEqual(warnings, [])

    def test_wrong_dim(self):
        m = np.ones((5, 128), dtype=np.float32)
        warnings = validate_embeddings(m)
        self.assertTrue(any("dimensión" in w for w in warnings))

    def test_nan_detected(self):
        m = self._good_matrix()
        m[0, 0] = float("nan")
        warnings = validate_embeddings(m)
        self.assertTrue(any("NaN" in w for w in warnings))

    def test_inf_detected(self):
        m = self._good_matrix()
        m[1, 1] = float("inf")
        warnings = validate_embeddings(m)
        self.assertTrue(any("Inf" in w for w in warnings))


class TestSha256Text(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(sha256_text("hola"), sha256_text("hola"))

    def test_unicode(self):
        h = sha256_text("nitrógeno 50 kg/ha")
        self.assertEqual(len(h), 64)


# ---------------------------------------------------------------------------
# Tests de pipeline con mock del modelo
# ---------------------------------------------------------------------------

class TestRunEmbeddingsMock(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        # chunks fixture
        self.chunks_dir = self.tmp / "chunks"
        self.chunks_dir.mkdir()
        chunks_file = self.chunks_dir / "chunks.jsonl"
        chunks = [
            {"chunk_id": f"DOC-001__p0001__c{i:04d}", "document_id": "DOC-001",
             "crop": "papa", "page_start": 1, "page_end": 1,
             "chunk_text": f"texto de prueba número {i} " * 10,
             "token_count": 30, "content_hash": sha256_text(f"texto {i}"),
             "document_sha256": "abc123", "chunk_index": i,
             "relative_path": "raw/papa/test.pdf", "page_count": 10,
             "title": "Test doc", "source_url": None, "license": None, "language": "es",
             "publication_year": 2024}
            for i in range(5)
        ]
        with open(chunks_file, "w") as f:
            for c in chunks:
                f.write(json.dumps(c) + "\n")
        self.chunks_file = chunks_file

        # config
        cfg = self.tmp / "config.yaml"
        cfg.write_text("embedding_model: intfloat/multilingual-e5-small\n")
        self.cfg = cfg

        self.output_dir = self.tmp / "embeddings"
        self.metadata_dir = self.tmp / "metadata"
        self.metadata_dir.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _mock_load(self, *a, **kw):
        """Tokenizer y modelo mock."""
        import torch
        tok = MagicMock()
        tok.encode.side_effect = lambda t, add_special_tokens=False: list(range(10))
        enc = MagicMock()
        enc.__getitem__ = lambda s, k: (
            torch.ones(1, 10, dtype=torch.long) if k == "attention_mask"
            else torch.zeros(1, 10, dtype=torch.long)
        )
        enc["attention_mask"] = torch.ones(1, 10, dtype=torch.long)
        tok.return_value = enc
        tok.side_effect = lambda texts, **kw: MagicMock(
            **{"attention_mask": torch.ones(len(texts), 10, dtype=torch.long),
               "__getitem__": lambda s, k: (
                   torch.ones(len(texts), 10, dtype=torch.long)
                   if k == "attention_mask" else torch.zeros(len(texts), 10, dtype=torch.long)
               )}
        )

        model = MagicMock()

        def _forward(**inputs):
            attn = inputs.get("attention_mask")
            B = attn.shape[0] if attn is not None else 1
            m = MagicMock()
            m.last_hidden_state = torch.randn(B, 10, EMBED_DIM)
            return m

        model.side_effect = _forward
        model.eval.return_value = model
        return tok, model

    @patch("ml.rag.embeddings.load_model_and_tokenizer")
    def test_produces_npy(self, mock_load):
        mock_load.side_effect = self._mock_load
        from ml.rag.embeddings import run_embeddings
        code = run_embeddings(
            chunks_file=self.chunks_file,
            output_dir=self.output_dir,
            metadata_dir=self.metadata_dir,
            config_path=self.cfg,
            batch_size=2,
            verbose=False,
        )
        self.assertIn(code, (0, 2))
        self.assertTrue((self.output_dir / "embeddings.npy").exists())
        m = np.load(self.output_dir / "embeddings.npy", allow_pickle=False)
        self.assertEqual(m.shape, (5, EMBED_DIM))
        self.assertEqual(m.dtype, DTYPE)

    @patch("ml.rag.embeddings.load_model_and_tokenizer")
    def test_index_aligned(self, mock_load):
        mock_load.side_effect = self._mock_load
        from ml.rag.embeddings import run_embeddings
        run_embeddings(
            chunks_file=self.chunks_file, output_dir=self.output_dir,
            metadata_dir=self.metadata_dir, config_path=self.cfg,
            batch_size=2, verbose=False,
        )
        idx = [(json.loads(l)) for l in open(self.output_dir / "index.jsonl")]
        self.assertEqual(len(idx), 5)
        for i, entry in enumerate(idx):
            self.assertEqual(entry["row_index"], i)
            self.assertIn("chunk_id", entry)
            self.assertIn("document_id", entry)

    @patch("ml.rag.embeddings.load_model_and_tokenizer")
    def test_manifest_fields(self, mock_load):
        mock_load.side_effect = self._mock_load
        from ml.rag.embeddings import run_embeddings
        run_embeddings(
            chunks_file=self.chunks_file, output_dir=self.output_dir,
            metadata_dir=self.metadata_dir, config_path=self.cfg,
            batch_size=2, verbose=False,
        )
        mf = json.loads((self.output_dir / "manifest.json").read_text())
        for field in ("model_name", "model_revision", "embed_dim", "dtype",
                      "n_chunks", "embeddings_sha256", "input_chunks_sha256"):
            self.assertIn(field, mf)
        self.assertEqual(mf["embed_dim"], 384)
        self.assertEqual(mf["n_chunks"], 5)

    @patch("ml.rag.embeddings.load_model_and_tokenizer")
    def test_dry_run_no_output(self, mock_load):
        mock_load.side_effect = self._mock_load
        from ml.rag.embeddings import run_embeddings
        code = run_embeddings(
            chunks_file=self.chunks_file, output_dir=self.output_dir,
            metadata_dir=self.metadata_dir, config_path=self.cfg,
            dry_run=True, verbose=False,
        )
        self.assertEqual(code, 3)
        self.assertFalse((self.output_dir / "embeddings.npy").exists())

    @patch("ml.rag.embeddings.load_model_and_tokenizer")
    def test_idempotencia_reuse(self, mock_load):
        mock_load.side_effect = self._mock_load
        from ml.rag.embeddings import run_embeddings
        run_embeddings(
            chunks_file=self.chunks_file, output_dir=self.output_dir,
            metadata_dir=self.metadata_dir, config_path=self.cfg,
            batch_size=2, verbose=False,
        )
        h1 = hashlib.sha256((self.output_dir / "embeddings.npy").read_bytes()).hexdigest()
        code2 = run_embeddings(
            chunks_file=self.chunks_file, output_dir=self.output_dir,
            metadata_dir=self.metadata_dir, config_path=self.cfg,
            batch_size=2, reuse=True, verbose=False,
        )
        self.assertEqual(code2, 3)  # reutilizado sin recomputar
        h2 = hashlib.sha256((self.output_dir / "embeddings.npy").read_bytes()).hexdigest()
        self.assertEqual(h1, h2)


# ---------------------------------------------------------------------------
# Smoke test real del modelo (requiere pesos descargados)
# ---------------------------------------------------------------------------

class TestEmbeddingSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from transformers import AutoTokenizer, AutoModel
            cls.tok = AutoTokenizer.from_pretrained(
                "intfloat/multilingual-e5-small", local_files_only=True
            )
            cls.model = AutoModel.from_pretrained(
                "intfloat/multilingual-e5-small", local_files_only=True
            )
            cls.model.eval()
            cls.available = True
        except Exception:
            cls.available = False

    def _skip_if_unavailable(self):
        if not self.available:
            self.skipTest("Modelo no disponible localmente")

    def test_embedding_shape(self):
        self._skip_if_unavailable()
        from ml.rag.embeddings import embed_batch
        texts = [prepare_passage("El cultivo de papa requiere pH entre 5.5 y 6.5.")]
        result = embed_batch(self.tok, self.model, texts)
        self.assertEqual(result.shape, (1, EMBED_DIM))
        self.assertEqual(result.dtype, DTYPE)

    def test_embedding_normalized(self):
        self._skip_if_unavailable()
        from ml.rag.embeddings import embed_batch
        texts = [prepare_passage("nitrógeno fósforo potasio")]
        result = embed_batch(self.tok, self.model, texts)
        norm = float(np.linalg.norm(result[0]))
        self.assertAlmostEqual(norm, 1.0, places=4)

    def test_no_nan_inf(self):
        self._skip_if_unavailable()
        from ml.rag.embeddings import embed_batch
        texts = [prepare_passage("Solanum tuberosum, pH 6.0, 50 kg/ha N")]
        result = embed_batch(self.tok, self.model, texts)
        self.assertFalse(np.isnan(result).any())
        self.assertFalse(np.isinf(result).any())

    def test_different_texts_different_embeddings(self):
        self._skip_if_unavailable()
        from ml.rag.embeddings import embed_batch
        t1 = [prepare_passage("cultivo de papa")]
        t2 = [prepare_passage("cultivo de yuca")]
        v1 = embed_batch(self.tok, self.model, t1)
        v2 = embed_batch(self.tok, self.model, t2)
        sim = float(v1 @ v2.T)
        self.assertLess(sim, 0.999)

    def test_query_embedding(self):
        self._skip_if_unavailable()
        from ml.rag.embeddings import embed_batch
        q = [prepare_query("¿Cuándo fertilizar el aguacate Hass?")]
        result = embed_batch(self.tok, self.model, q)
        self.assertEqual(result.shape, (1, EMBED_DIM))


if __name__ == "__main__":
    unittest.main(verbosity=2)
