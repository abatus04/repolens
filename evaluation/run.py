"""Run against the local server. Keep retrieval labels out of the answer pipeline."""
import json
import re
import statistics
from pathlib import Path

from lens.answer import ask
from lens.corpus import REVISIONS
from lens.index import load

ROOT = Path(__file__).parent


def covers(case, source):
    return bool(case.get("path") and source and source["path"] == case["path"] and
                source["start"] <= case["line"] <= source["end"])


def score(case, result):
    if not case.get("path"):
        return result["status"] == "abstained"
    plain = re.sub(r"[\s,_*\x60]", "", result["answer"].lower())
    return covers(case, result.get("source")) and bool(re.search(case["pattern"], plain))


def metrics(rows):
    known = [r for r in rows if r["case"].get("path")]
    unknown = [r for r in rows if not r["case"].get("path")]
    return {
        "answerable": len(known), "unsupported": len(unknown),
        **{f"{method}_hit{k}": sum((r[method] or 99) <= k for r in known)
           for method in ("bm25","hybrid") for k in (1, 2, 5)},
        "cited": sum(covers(r["case"], r["result"].get("source")) for r in known),
        "pattern_and_citation": sum(r["pass"] for r in known),
        "correct_abstentions": sum(r["pass"] for r in unknown),
        "median_ms": statistics.median(r["result"]["total_ms"] for r in rows),
    }


def run():
    idx = load()
    rows = []
    for i, case in enumerate(json.loads((ROOT/"questions.json").read_text(encoding="utf8"))):
        q, repo = case["question"], case["repo"]
        row = {"case": case}
        for mode in ("bm25","hybrid"):
            ranked = idx.rank(q, repo, mode)
            row[mode] = next((j for j,(c,_) in enumerate(ranked,1)
                              if covers(case, c.source())), None)
        result = ask(idx, q, repo)
        row["result"] = result
        row["pass"] = score(case, result)
        if "source" in result:
            del result["source"]["code"]
        rows.append(row)
        print(i+1, row["pass"], result.get("line",result.get("reason")), result["answer"],
              result.get("quote",""), result["total_ms"], flush=True)
    summary = metrics(rows)
    print(summary)
    (ROOT.parent/".cache"/"rerun.json").write_text(json.dumps(
        {"revisions": REVISIONS, "metrics": summary, "rows": rows}, indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    run()