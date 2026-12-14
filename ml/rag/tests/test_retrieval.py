"""
Pruebas — AgroDecide Incremento 05: Retrieval
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ml.rag.embeddings import EMBED_DIM, DTYPE, l2_normalize, sha256_text


def _make_fake_index(n=20):
    """Genera matriz y índice sintéticos."""
    matrix = l2_normalize(np.random.randn(n, EMBED_DIM).astype(DTYPE))
    index = [
        {"row_index": i, "chunk_id": f"DOC-{i%3+1:03d}__p{i:04d}__c0000",
         "document_id": f"AGR-TEST-{i%3+1:03d}",
         "crop": ["papa", "yuca", "aguacate"][i % 3],
         "page_start": i + 1, "page_end": i + 1,
         "content_hash": sha256_text(f"text {i}"),
         "document_sha256": "abc"}
        for i in range(n)
    ]
    chunks = {
        entry["chunk_id"]: {
            **entry,
            "chunk_text": f"Texto de prueba para el chunk {i} sobre cultivos agrícolas " * 5,
            "title": f"Documento {i%3+1}",
            "source_url": None,
            "license": "CC BY 4.0",
        }
        for i, entry in enumerate(index)
    }
    manifest = {
        "model_name": "intfloat/multilingual-e5-small",
        "model_revision": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
        "embed_dim": EMBED_DIM,
        "dtype": "float32",
    }
    return matrix, index, chunks, manifest


class TestRetrievalIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.matrix, self.index, self.chunks, self.manifest = _make_fake_index(20)

        np.save(self.tmp / "embeddings.npy", self.matrix)
        with open(self.tmp / "index.jsonl", "w") as f:
            for entry in self.index:
                f.write(json.dumps(entry) + "\n")
        self.chunks_file = self.tmp / "chunks.jsonl"
        with open(self.chunks_file, "w") as f:
            for c in self.chunks.values():
                f.write(json.dumps(c) + "\n")
        (self.tmp / "manifest.json").write_text(json.dumps(self.manifest))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _get_index(self):
        from ml.rag.retrieval import RetrievalIndex
        return RetrievalIndex(
            self.tmp / "embeddings.npy",
            self.tmp / "index.jsonl",
            self.chunks_file,
            self.tmp / "manifest.json",
        )

    def test_loads_correctly(self):
        idx = self._get_index()
        self.assertEqual(idx.matrix.shape, (20, EMBED_DIM))
        self.assertEqual(len(idx.index), 20)
        self.assertEqual(len(idx.chunks), 20)

    def test_search_returns_top_k(self):
        idx = self._get_index()
        q_vec = l2_normalize(np.random.randn(1, EMBED_DIM).astype(DTYPE))
        results = idx.search(q_vec, top_k=5)
        self.assertEqual(len(results), 5)

    def test_search_scores_descending(self):
        idx = self._get_index()
        q_vec = l2_normalize(np.random.randn(1, EMBED_DIM).astype(DTYPE))
        results = idx.search(q_vec, top_k=5)
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_crop_filter(self):
        idx = self._get_index()
        q_vec = l2_normalize(np.random.randn(1, EMBED_DIM).astype(DTYPE))
        results = idx.search(q_vec, top_k=10, crop_filter="papa")
        for r in results:
            self.assertIn(r["crop"], ("papa", "general"))

    def test_exact_match_known_vector(self):
        """Un vector idéntico al del corpus debe tener score ≈ 1.0."""
        idx = self._get_index()
        q_vec = self.matrix[0:1].copy()
        results = idx.search(q_vec, top_k=1)
        self.assertAlmostEqual(results[0]["score"], 1.0, places=4)

    def test_required_fields_in_results(self):
        idx = self._get_index()
        q_vec = l2_normalize(np.random.randn(1, EMBED_DIM).astype(DTYPE))
        results = idx.search(q_vec, top_k=3)
        for r in results:
            for field in ("chunk_id", "document_id", "crop", "page_start", "score"):
                self.assertIn(field, r)

    def test_no_ghost_ids(self):
        idx = self._get_index()
        q_vec = l2_normalize(np.random.randn(1, EMBED_DIM).astype(DTYPE))
        results = idx.search(q_vec, top_k=10)
        ghost = {"AGR-PAPA-003", "AGR-YUCA-003", "AGR-GENERAL-003"}
        for r in results:
            self.assertNotIn(r["document_id"], ghost)


class TestRetrieveFunction(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        matrix, index, chunks, manifest = _make_fake_index(20)
        np.save(self.tmp / "embeddings.npy", matrix)
        with open(self.tmp / "index.jsonl", "w") as f:
            for e in index: f.write(json.dumps(e) + "\n")
        cf = self.tmp / "chunks.jsonl"
        with open(cf, "w") as f:
            for c in chunks.values(): f.write(json.dumps(c) + "\n")
        (self.tmp / "manifest.json").write_text(json.dumps(manifest))
        from ml.rag.retrieval import RetrievalIndex
        self.idx = RetrievalIndex(
            self.tmp / "embeddings.npy", self.tmp / "index.jsonl",
            cf, self.tmp / "manifest.json",
        )

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _mock_embed(self, query, **kw):
        return l2_normalize(np.random.randn(1, EMBED_DIM).astype(DTYPE))

    def test_empty_query_returns_error(self):
        from ml.rag.retrieval import retrieve
        result = retrieve("", self.idx)
        self.assertEqual(result["status"], "error")

    def test_whitespace_query_returns_error(self):
        from ml.rag.retrieval import retrieve
        result = retrieve("   ", self.idx)
        self.assertEqual(result["status"], "error")

    @patch("ml.rag.retrieval.embed_query")
    def test_ok_status_with_evidence(self, mock_embed):
        mock_embed.side_effect = self._mock_embed
        from ml.rag.retrieval import retrieve
        result = retrieve("¿Cómo fertilizar la papa?", self.idx, min_score=0.0)
        self.assertEqual(result["status"], "ok")
        self.assertGreater(len(result["evidence"]), 0)

    @patch("ml.rag.retrieval.embed_query")
    def test_insufficient_evidence_low_score(self, mock_embed):
        # Usar min_score=2.0 (imposible) → insufficient
        mock_embed.side_effect = self._mock_embed
        from ml.rag.retrieval import retrieve
        result = retrieve("pregunta", self.idx, min_score=2.0)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["evidence"], [])

    @patch("ml.rag.retrieval.embed_query")
    def test_max_frags_for_gen(self, mock_embed):
        from ml.rag.retrieval import MAX_FRAGS_FOR_GEN
        mock_embed.side_effect = self._mock_embed
        from ml.rag.retrieval import retrieve
        result = retrieve("¿Cómo manejar plagas?", self.idx, top_k=10, min_score=0.0)
        self.assertLessEqual(len(result["evidence"]), MAX_FRAGS_FOR_GEN)

    @patch("ml.rag.retrieval.embed_query")
    def test_backend_field(self, mock_embed):
        mock_embed.side_effect = self._mock_embed
        from ml.rag.retrieval import retrieve
        result = retrieve("pregunta", self.idx, min_score=0.0)
        self.assertEqual(result["backend"], "numpy")

    @patch("ml.rag.retrieval.embed_query")
    def test_latency_ms_present(self, mock_embed):
        mock_embed.side_effect = self._mock_embed
        from ml.rag.retrieval import retrieve
        result = retrieve("pregunta", self.idx, min_score=0.0)
        self.assertIn("latency_ms", result)
        self.assertGreaterEqual(result["latency_ms"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
