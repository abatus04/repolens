"""Verify recorded lines against the pinned Git objects without loading either model."""
import json
from lens.corpus import CACHE, ROOT, REVISIONS, collect, read_commit


def check():
    CACHE.mkdir(exist_ok=True)
    spans = {(c.repo,c.path,c.start,c.end):c for c in collect()}
    files = {(repo,path):data.decode().splitlines() for repo in REVISIONS
             for path,data in read_commit(repo)}
    results = json.loads((ROOT/"evaluation/results.json").read_text(encoding="utf8"))
    count = 0
    exact = 0
    for row in results["rows"]:
        r, case = row["result"], row["case"]
        if case.get("path"):
            assert 1 <= case["line"] <= len(files[(case["repo"],case["path"])])
        if r["status"] == "abstained":
            assert "source" not in r
            continue
        s = r["source"]
        c = spans[(r["repo"], s["path"], s["start"], s["end"])]
        assert s["url"] == c.source()["url"] and s["repo"] == c.repo
        assert c.start <= r["line"] <= c.end
        assert files[(c.repo,c.path)][r["line"]-1].strip() == r["quote"]
        if case.get("path") == c.path and case.get("line") == r["line"]:
            exact += 1
        count += 1
    print(f"{exact} exact reference lines. Verified {count} citations across {len(files)} files and {len(spans)} chunks.")


if __name__ == "__main__":
    check()