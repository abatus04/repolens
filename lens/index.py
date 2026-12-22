"""Run python -m lens.index to fetch the three public snapshots and build the index."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .corpus import CACHE, REVISIONS, Chunk, collect, embeddings_model
from .search import Encoder, Index, passage


def build(local=None):
    CACHE.mkdir(exist_ok=True)
    embeddings_model()
    chunks = collect(local)
    print(f"Embedding {len(chunks)} chunks from {len(set((c.repo,c.path) for c in chunks))} files",flush=True)
    matrix = Encoder()([passage(c) for c in chunks])
    np.savez_compressed(CACHE / "index.npz", vectors=matrix, revisions=json.dumps(REVISIONS),
                        chunks=json.dumps([asdict(c) for c in chunks]))


def load():
    with np.load(CACHE / "index.npz",allow_pickle=False) as data:
        if json.loads(str(data["revisions"])) != REVISIONS:
            raise RuntimeError("Rebuild the index for these revisions")
        return Index([Chunk(**row) for row in json.loads(str(data["chunks"]))],
                     data["vectors"], Encoder())


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", type=Path, help="Parent directory of existing Git checkouts")
    build(parser.parse_args().local)