"""Packer, sizes inside the zip and oversize files (v0.14.4):  python tests/smoke_pack_oversize.py

With a 1 MB limit:
- a 3 MB CSV that compresses well is measured compressed and packed in a normal part (not "too large");
- a 1.5 MB random .tif cannot fit: left out by default, in a part of its own with oversize: alone;
- every normal part stays under the limit; the part of its own holds exactly one file; checksums match;
- a missing source stops with one plain line (no Python traceback).
"""
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pack(proj, extra_cfg="", *args):
    cfg = ("release:\n  name: OV_v1\n  out_dir: release/ov\n  limit_mb: 1\n"
           "  sources:\n    - {path: output/run, as: run}\n" + extra_cfg)
    (proj / "config" / "pack.yaml").write_text(cfg, encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "pack_release.py"), "--config",
                           str(proj / "config" / "pack.yaml"), *args], capture_output=True, text=True)


def main():
    proj = Path(tempfile.mkdtemp())
    (proj / "config").mkdir()
    (proj / "VERSION").write_text("9.9.9", encoding="utf-8")
    run = proj / "output" / "run"
    run.mkdir(parents=True)
    with (run / "hex.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        for i in range(120000):
            w.writerow([f"HN-VAL-JCAT-0001-{i % 900:04d}", 2024, "PASTURE", round(i % 97 / 7, 3), "ñ"])
    assert (run / "hex.csv").stat().st_size > 3_000_000
    (run / "big.tif").write_bytes(os.urandom(1_500_000))
    for i in range(3):
        (run / f"p{i}.png").write_bytes(os.urandom(300_000))

    r = pack(proj, "", "--dry-run")                                     # default: big file left out
    assert r.returncode == 0, r.stdout + r.stderr
    assert "TOO LARGE, left out: run/big.tif" in r.stdout and "hex.csv" not in r.stdout.split("TOO LARGE")[-1]
    assert "oversize: alone would give it a part of its own" in r.stdout

    r = pack(proj, "  oversize: alone\n")                               # big file in a part of its own
    assert r.returncode == 0, r.stdout + r.stderr
    zips = sorted((proj / "release" / "ov").glob("*.zip"))
    names = {}
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            names[z.name] = zf.namelist()
            for n in zf.namelist():
                src = run / n.split("/", 1)[1]
                assert hashlib.sha256(zf.read(n)).hexdigest() == hashlib.sha256(src.read_bytes()).hexdigest()
    own = [z for z in zips if names[z.name] == ["run/big.tif"]]
    assert len(own) == 1, names
    assert all(z.stat().st_size <= 1_000_000 for z in zips if z not in own), [(z.name, z.stat().st_size) for z in zips]
    assert any("run/hex.csv" in n for n in names.values())               # compressed CSV fitted

    (proj / "release").rename(proj / "old")
    cfg = ("release:\n  name: OV_v2\n  out_dir: release/ov2\n  sources:\n    - {path: output/nope, as: x}\n")
    (proj / "config" / "pack.yaml").write_text(cfg, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "pack_release.py"), "--config",
                        str(proj / "config" / "pack.yaml"), "--dry-run"], capture_output=True, text=True)
    assert r.returncode != 0 and "Nothing packed:" in r.stderr and "Traceback" not in r.stderr, r.stderr
    print("ok packer: compressed CSV fits,", len(zips), "parts, big file on its own, plain error message")


if __name__ == "__main__":
    main()
