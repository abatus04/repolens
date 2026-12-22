"""Independent lexical baseline and normalized dense/sparse score fusion."""
import math
import re
from collections import Counter

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .corpus import CACHE

STOP = set("""a about above after all an and are as at be before by can did do does each
for from get has have how i if in into is it its many much of on one or our should so
that the their then there these this to use used using was what when where which who
why will with would you your syncwave accessforge stackshift code function defined""".split())


def words(text):
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    terms = re.findall(r"[a-zA-Z]{2,}|[0-9]+", split.lower())
    return [t[:-1] if len(t)>4 and t.endswith("s") and not t.endswith("ss") else t
            for t in terms if t not in STOP]


class Encoder:
    def __init__(self):
        self.tokenizer = Tokenizer.from_file(str(CACHE / "tokenizer.json"))
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=256)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        self.session = ort.InferenceSession(str(CACHE / "model.onnx"), opts,
                                            providers=["CPUExecutionProvider"])

    def __call__(self, texts):
        vectors = []
        for start in range(0, len(texts), 16):
            batch = self.tokenizer.encode_batch(texts[start:start+16])
            ids = np.asarray([item.ids for item in batch], dtype=np.int64)
            mask = np.asarray([item.attention_mask for item in batch], dtype=np.int64)
            states = self.session.run(None, {"input_ids": ids, "attention_mask": mask,
                                            "token_type_ids": np.zeros_like(ids)})[0]
            pooled = (states * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            vectors.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
        return np.vstack(vectors).astype(np.float32)


def passage(c):
    return c.path + "\n" + " ".join(words(c.code))


class Index:
    def __init__(self, chunks, vectors, encoder):
        self.chunks, self.matrix, self.encoder = chunks, vectors, encoder
        self.tf = [Counter(words(c.path) * 2 + words(c.code)) for c in chunks]
        self.sizes = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.sizes)/len(chunks)
        counts = Counter(term for t in self.tf for term in t)
        self.idf = {k: math.log(1+(len(chunks)-n+0.5)/(n+0.5)) for k,n in counts.items()}

    def rank(self, question, repo, mode="hybrid", k=5):
        terms = set(words(question))
        if not terms:
            return []
        ids = [i for i,c in enumerate(self.chunks) if c.repo == repo]
        if not ids:
            return []
        raw = []
        for i in ids:
            norm = 1.4 * (0.25 + 0.75 * self.sizes[i]/self.avg)
            raw.append(sum(self.idf.get(t,0) * self.tf[i][t] * 2.4 /
                           (self.tf[i][t]+norm) for t in sorted(terms)))
        lexical = np.array(raw) / max(max(raw), 1e-8)
        if mode == "bm25":
            scores = lexical
        else:
            dense = self.matrix[ids] @ self.encoder([" ".join(words(question))])[0]
            scores = 0.55 * lexical + 0.45 * dense / max(float(dense.max()), 0.1)
        ranked = []
        for j in np.argsort(-scores,kind="stable"):
            i = ids[j]
            c = self.chunks[i]
            if any(c.path == p.path and min(c.end,p.end)-max(c.start,p.start)+1 >
                   0.6*min(p.end-p.start+1, c.end-c.start+1) for p,_ in ranked):
                continue
            coverage = len(terms & self.tf[i].keys()) / len(terms)
            ranked.append((c,coverage))
            if len(ranked)==k:
                break
        return ranked