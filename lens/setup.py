"""Download and hash-check the local GGUF, then build the search index."""
import hashlib
import shutil
from urllib.request import urlopen

from .corpus import CACHE
from .index import build

URL = ("https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/"
       "resolve/main/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf")
SHA = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"


def model():
    CACHE.mkdir(exist_ok=True)
    dest = CACHE / "qwen.gguf"
    src = dest if dest.is_file() else dest.with_suffix(".download")
    if src != dest:
        print("Downloading Qwen2.5-Coder 1.5B Q4_K_M (1.12 GB)", flush=True)
        with urlopen(URL, timeout=180) as data, src.open("wb") as output:
            shutil.copyfileobj(data, output)
    with src.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest() != SHA:
            raise ValueError("Unexpected GGUF checksum. Check the model file before retrying.")
    if src != dest:
        src.replace(dest)


if __name__ == "__main__":
    model()
    build()