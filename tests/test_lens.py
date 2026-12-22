import json
import unittest
from unittest.mock import Mock, patch

import httpx
import numpy as np
from fastapi.testclient import TestClient

from evaluation.run import metrics, score
from lens.answer import ask, verify
from lens.api import app
from lens.corpus import Chunk, ROOT, REVISIONS, chunks, selected
from lens.search import Index, words

A = Chunk("syncwave", "server/foo.js", 8, 9, "// grace\nconst graceMs = 42;")
B = Chunk("syncwave", "server/bar.js", 1, 1, "const delay = 5;")
C = Chunk("accessforge", "src/core.ts", 1, 1, "const graceMs = 10;")
GOOD = {"quote": "graceMs = 42", "answer": "42 ms."}


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.idx = Index([A, B, C], np.eye(3), lambda _: np.array([[1, 0, 0]]))

    def test_chunks_match_original_lines(self):
        lines = ["// comment", "function solve() {"] + [f"  f({i})" for i in range(80)] + ["}"]
        spans = list(chunks("syncwave", "a.js", "\n".join(lines).encode()))
        self.assertGreater(len(spans), 2)
        for span in spans:
            self.assertEqual(span.code, "\n".join(lines[span.start-1:span.end]))
        self.assertEqual(spans[-1].end, len(lines))

    def test_source_selection(self):
        self.assertTrue(selected("accessforge", "src/core.ts"))
        for path in ("src/docs.ts","web/src/sample.ts","test/api.test.ts",".env"):
            self.assertFalse(selected("accessforge", path))

    def test_normalization(self):
        self.assertEqual(words("What is graceMs?"), ["grace","ms"])

    def test_repo_filter_and_baseline(self):
        for mode in ["bm25","hybrid"]:
            self.assertEqual(self.idx.rank("graceMs","accessforge",mode)[0][0], C)
            self.assertEqual(self.idx.rank("graceMs","syncwave",mode)[0][0], A)
            self.assertEqual(self.idx.rank("what is it","syncwave",mode), [])

    def test_dense_signal(self):
        self.assertEqual(self.idx.rank("latency","syncwave")[0][0], A)

    def test_pinned_source(self):
        r = ask(self.idx, "graceMs", "syncwave", Mock(return_value=GOOD))
        self.assertEqual(r["line"], 9)
        self.assertIn(REVISIONS["syncwave"],r["source"]["url"])
        self.assertTrue(r["source"]["url"].endswith("foo.js#L8-L9"))

    def test_unsupported_skips_model(self):
        model = Mock(side_effect=AssertionError)
        for question in ("beer", "CUDA graceMs", "S3 graceMs", "what is it"):
            self.assertEqual(ask(self.idx, question, "syncwave", model)["status"], "abstained")
        model.assert_not_called()

    def test_fabricated_evidence(self):
        for bad in [None, [], {}, {"quote":42}, {**GOOD,"quote":"graceMs = 88"},
                    {**GOOD,"quote":"graceMs"}, {**GOOD,"answer":"https://example.com"}]:
            self.assertIsNone(verify(bad, [A]))

    def test_retry_bounded(self):
        model = Mock(return_value={**GOOD,"quote":"delay = 95"})
        self.assertEqual(ask(self.idx, "graceMs", "syncwave", model)["reason"], "invalid_quote")
        self.assertEqual(model.call_count,2)

    def test_api_validation(self):
        client = TestClient(app)
        for body in [{"repo":"../", "question":"hello"}, {"repo":"syncwave","question":"   "},
                     {"repo":"syncwave","question":"a"*301},
                     {"repo":"syncwave","question":"hello","url":"other"}]:
            self.assertEqual(client.post("/api/ask",json=body).status_code,422)

    @patch("lens.api.get_index")
    @patch("lens.api.ask")
    def test_live_endpoint(self, query, index):
        body = {"repo":"syncwave","question":"graceMs"}
        client = TestClient(app)
        query.return_value = {"status":"abstained"}
        self.assertEqual(client.post("/api/ask",json=body).json(),query.return_value)
        query.side_effect = httpx.ConnectError("unavailable")
        self.assertEqual(client.post("/api/ask",json=body).status_code,503)

    def test_benchmark_integrity(self):
        data = json.loads((ROOT / "evaluation/results.json").read_text(encoding="utf8"))
        cases = json.loads((ROOT / "evaluation/questions.json").read_text(encoding="utf8"))
        self.assertEqual(len(cases),30)
        self.assertEqual(data["revisions"], REVISIONS)
        self.assertEqual([row["case"] for row in data["rows"]], cases)
        self.assertEqual(data["metrics"],metrics(data["rows"]))
        for row in data["rows"]:
            result = row["result"]
            self.assertEqual(row["pass"], score(row["case"],result))
            self.assertEqual(row["case"]["question"],result["question"])
            self.assertEqual(row["case"]["repo"],result["repo"])