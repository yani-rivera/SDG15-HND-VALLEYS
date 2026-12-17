"""How to cite:  python tests/smoke_citation.py

The run report and the viewer build "How to cite" from CITATION.cff: author and title from the file, version
from VERSION (the release that ran). Without CITATION.cff the title falls back to the project id, never to
the map engine's name, and the version still comes from VERSION.
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from tanaka_pipeline.report import _author, _citation, cite_title, cite_version, report_config  # noqa: E402
from tanaka_pipeline import web  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp())
    shutil.copy(ROOT / "CITATION.cff", tmp / "CITATION.cff")
    (tmp / "VERSION").write_text("9.8.7\n", encoding="utf-8")
    cfg = {"_project_root": str(tmp), "project": {"id": "SDG15-HND-VALLEYS"}, "report": {}}
    cit = _citation(tmp)
    text = web._cite(cfg)["text"]
    assert _author(cit, report_config(cfg)) == "Yanira A Rivera"
    assert "SDG15-HND-VALLEYS" in text and "(version 9.8.7)" in text and "Illuminated" not in text, text
    (tmp / "CITATION.cff").unlink()
    assert cite_title(cfg, {}) == "SDG15-HND-VALLEYS" and cite_version(cfg, {}) == "9.8.7"
    print("ok citation:", text)


if __name__ == "__main__":
    main()
