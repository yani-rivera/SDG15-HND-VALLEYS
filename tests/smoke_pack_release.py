"""Release packer test:  python tests/smoke_pack_release.py

Fake outputs (incompressible bytes) packed with a 1 MB limit: every part stays under the limit,
sources stay apart, a file over the limit is left out and listed, the manifest checksums match,
nothing is overwritten, and too many parts for one Zenodo record stops the run.
"""
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(proj, cfg_text, *extra):
    (proj / "config" / "pack.yaml").write_text(cfg_text, encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "pack_release.py"), "--config",
                           str(proj / "config" / "pack.yaml"), *extra], capture_output=True, text=True)


def main():
    proj = Path(tempfile.mkdtemp())
    (proj / "config").mkdir()
    (proj / "VERSION").write_text("9.9.9", encoding="utf-8")
    for src, n, kb in (("runA", 7, 300), ("runB", 3, 200)):
        d = proj / "output" / src / "sub"
        d.mkdir(parents=True)
        for i in range(n):
            (d / f"f{i}.png").write_bytes(os.urandom(kb * 1000))
        (proj / "output" / src / "table.csv").write_text("a,b\n1,ñ\n", encoding="utf-8-sig")
    (proj / "output" / "runA" / "huge.tif").write_bytes(os.urandom(1_500_000))
    (proj / "output" / "runA" / ".DS_Store").write_bytes(b"x")
    cfg = """release:
  name: TEST_v1
  out_dir: release/v1
  limit_mb: 1
  sources:
    - {path: output/runA, as: full_run}
    - {path: output/runB, as: rainfall}
  exclude: [".DS_Store"]
"""
    r = run(proj, cfg, "--dry-run")
    assert r.returncode == 0 and "TOO LARGE" in r.stdout and not (proj / "release").exists(), r.stdout + r.stderr
    r = run(proj, cfg)
    assert r.returncode == 1, r.stdout + r.stderr                 # exit 1: a file was left out
    out = proj / "release" / "v1"
    parts = sorted(out.glob("TEST_v1_part*.zip"))
    assert parts and all(p.stat().st_size <= 1_000_000 for p in parts), [p.stat().st_size for p in parts]
    names = [n for p in parts for n in zipfile.ZipFile(p).namelist()]
    assert "full_run/sub/f0.png" in names and "rainfall/table.csv" in names
    assert not any("huge.tif" in n or ".DS_Store" in n for n in names)
    for p in parts:                                                # sources kept apart (runA is large)
        srcs = {n.split("/")[0] for n in zipfile.ZipFile(p).namelist()}
        assert len(srcs) == 1, (p.name, srcs)
    man = json.loads((out / "TEST_v1_manifest.json").read_text(encoding="utf-8"))
    assert man["release_version"] == "9.9.9" and man["too_large"][0]["path"] == "full_run/huge.tif"
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == rec["sha256"] for p, rec in zip(parts, man["parts"]))
    with open(out / "TEST_v1_manifest.csv", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    z = zipfile.ZipFile(next(p for p in parts if "rainfall/table.csv" in zipfile.ZipFile(p).namelist()))
    want = next(r for r in rows if r["path_in_release"] == "rainfall/table.csv")["sha256"]
    assert hashlib.sha256(z.read("rainfall/table.csv")).hexdigest() == want
    r = run(proj, cfg)                                             # never overwrite an earlier release
    assert r.returncode != 0 and "already holds" in (r.stdout + r.stderr)
    r = run(proj, cfg.replace("out_dir: release/v1", "out_dir: release/v2") + "  max_files: 3\n")
    assert r.returncode != 0 and "ZENODO LIMIT" in r.stdout and not (proj / "release" / "v2").exists()
    print(f"ok pack_release: {len(parts)} parts <= 1 MB, sources apart, oversize file listed, checksums match")


if __name__ == "__main__":
    main()
