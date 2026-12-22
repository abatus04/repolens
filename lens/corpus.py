"""Build immutable, line-addressable code chunks from Git objects, never working files."""
import hashlib
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.request import urlopen

from tree_sitter import Language, Parser
import tree_sitter_javascript as js
import tree_sitter_typescript as ts
import tree_sitter_cpp as cpp

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
REVISIONS = {
    "syncwave": "e51cf396f94de5aaf3efe18aadd0bb199ef45ad5",
    "stackshift": "3e9ff3719fed6da1dee8e637c7553b86210db856",
    "accessforge": "f87686e94e946f91d7157f2f17cff924b1d50f04",
}
PARSERS = {suffix: Parser(Language(grammar())) for suffix, grammar in {
    ".js": js.language, ".jsx": js.language, ".ts": ts.language_typescript,
    ".tsx": ts.language_tsx, ".cpp": cpp.language, ".hpp": cpp.language,
}.items()}
BASE = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
FILES = {
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
    "onnx/model_quantized.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
}


@dataclass(frozen=True)
class Chunk:
    repo: str
    path: str
    start: int
    end: int
    code: str

    def source(self):
        url = f"https://github.com/abatus04/{self.repo}/blob/{REVISIONS[self.repo]}"
        return {**asdict(self), "url": f"{url}/{self.path}#L{self.start}-L{self.end}"}


def embeddings_model():
    for name, sha in FILES.items():
        dest = CACHE / ("model.onnx" if name.endswith(".onnx") else name)
        if not dest.exists():
            with urlopen(BASE + name, timeout=120) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError(f"Download failed verification: {name}")
            dest.write_bytes(data)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Invalid cached file: {name}")


def selected(repo, path):
    if Path(path).suffix not in PARSERS or "test" in Path(path).parts:
        return False
    if repo == "syncwave":
        return path.startswith("client/src/") or (path.startswith("server/") and
                path.count("/") == 1 and path != "server/testUtils.js")
    if repo == "accessforge":
        return path.startswith(("src/", "web/src/")) and path not in (
            "web/src/sample.ts", "src/docs.ts")
    return path.startswith(("src/", "include/", "web/"))


def read_commit(repo, local=None):
    sha = REVISIONS[repo]
    folder = (local or CACHE) / repo

    def git(*args):
        return subprocess.check_output(["git", "-C", str(folder), *args])

    if not local:
        folder.mkdir(exist_ok=True)
        if not (folder / "HEAD").exists():
            git("init", "--bare", "-q")
        if subprocess.run(["git", "-C", str(folder), "cat-file", "-e", sha],
                          stderr=subprocess.DEVNULL).returncode:
            git("fetch", "--quiet", "--depth=1", f"https://github.com/abatus04/{repo}.git", sha)
    for path in git("ls-tree", "--name-only", "-r", sha).decode().splitlines():
        if selected(repo, path):
            data = git("show", f"{sha}:{path}")
            if len(data) <= 300_000:
                yield path, data


def chunks(repo, path, data):
    """Split around declarations, include nearby comments, window long bodies."""
    tree = PARSERS[Path(path).suffix].parse(data)
    lines = data.decode().splitlines()
    starts = {0, len(lines)}
    pending = [tree.root_node]
    while pending:
        node = pending.pop()
        if node.type in {"function_declaration", "function_definition", "method_definition",
                          "class_declaration", "struct_specifier", "interface_declaration"} or (
            node.type in {"expression_statement", "lexical_declaration"} and
            node.end_point.row - node.start_point.row >= 6
        ):
            first = node.start_point.row
            while first > 0 and lines[first-1].lstrip().startswith("//"):
                first -= 1
            starts.add(first)
        pending.extend(node.named_children)
    boundaries = [0]
    for start in sorted(starts):
        if start - boundaries[-1] >= 6:
            boundaries.append(start)
    if boundaries[-1] != len(lines):
        boundaries.append(len(lines))
    for lo, hi in zip(boundaries, boundaries[1:]):
        while lo < hi:
            end = min(lo + 32, hi)
            while end > lo + 1 and len("\n".join(lines[lo:end])) > 1650:
                end -= 1
            first, last = lo, end
            while first < last and not lines[first].strip():
                first += 1
            while last > first and not lines[last-1].strip():
                last -= 1
            if first < last and any(ch.isalpha() for ch in "".join(lines[first:last])):
                yield Chunk(repo, path, first+1, last, "\n".join(lines[first:last]))
            if end == hi:
                break
            lo = max(lo+1, end-5)


def collect(local=None):
    return [c for repo in REVISIONS for path, data in read_commit(repo, local)
            for c in chunks(repo, path, data)]