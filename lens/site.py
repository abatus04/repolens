"""Export a read-only replay. No model, uploads or credentials on Pages."""
import shutil

from .corpus import ROOT


def export():
    site = ROOT / "site"
    site.mkdir(exist_ok=True)
    for name in ["style.css", "app.js", "index.html"]:
        shutil.copyfile(ROOT / "web" / name, site / name)
    html = site / "index.html"
    html.write_text(html.read_text(encoding="utf8").replace('data-mode="local"', 'data-mode="replay"'),
                    encoding="utf8")
    shutil.copyfile(ROOT / "evaluation/results.json", site / "results.json")


if __name__ == "__main__":
    export()