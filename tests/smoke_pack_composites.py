"""Packing the satellite composites that published runs used (v0.14.2):  python tests/smoke_pack_composites.py

Two runs (one in the v0.14 layout, one in the old flat layout) list the composites they used in their
vegetation_metadata.json. `composites_of` packs exactly those (with their .json), once each even when
both runs used one, filtered by sensor; a composite in the cache that no run used stays out; a recorded
composite that is missing stops the packing.
"""
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pack(proj, sources, *extra):
    cfg = "release:\n  name: COMP_v1\n  out_dir: release/comp\n  limit_mb: 1\n  sources:\n" + \
          "".join(f"    - {s}\n" for s in sources)
    (proj / "config" / "pack.yaml").write_text(cfg, encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "pack_release.py"), "--config",
                           str(proj / "config" / "pack.yaml"), *extra], capture_output=True, text=True)


def main():
    proj = Path(tempfile.mkdtemp())
    (proj / "config").mkdir()
    (proj / "VERSION").write_text("9.9.9", encoding="utf-8")
    cache = proj / "data" / "raw" / "vegetation" / "JCAT"
    cache.mkdir(parents=True)
    names = ["sentinel2_2024_m08_aaaa1111", "sentinel2_2024_m09_bbbb2222", "landsat_2024_m08_cccc3333",
             "sentinel2_2019_dry", "sentinel2_2025_m01_unused00"]
    for n in names:
        (cache / f"{n}.tif").write_bytes(os.urandom(200_000))
        (cache / f"{n}.json").write_text('{"search": "x"}', encoding="utf-8")

    def meta(folder, used):
        folder.mkdir(parents=True)
        recs = [{"sensor": n.split("_")[0], "year": 2024, "season": "m08",
                 "composite": str(cache / f"{n}.tif") if i % 2 else f"data/raw/vegetation/JCAT/{n}.tif"}
                for i, n in enumerate(used)]
        (folder / "vegetation_metadata.json").write_text(json.dumps({"composites": recs}), encoding="utf-8")
    meta(proj / "output" / "JCAT_new" / "vegetation", names[:3])            # v0.14 layout
    meta(proj / "output" / "JCAT_series_old", [names[0], names[3]])        # old flat layout, one shared

    r = pack(proj, ["{composites_of: [output/JCAT_new, output/JCAT_series_old], sensor: sentinel2, as: sentinel2}",
                    "{composites_of: [output/JCAT_new], sensor: landsat, as: landsat}"])
    assert r.returncode == 0, r.stdout + r.stderr
    inside = set()
    for z in (proj / "release" / "comp").glob("*.zip"):
        inside |= set(zipfile.ZipFile(z).namelist())
    want = {f"sentinel2/{n}.{e}" for n in (names[0], names[1], names[3]) for e in ("tif", "json")} | \
           {f"landsat/{names[2]}.{e}" for e in ("tif", "json")}
    assert inside == want, sorted(inside ^ want)                          # unused composite left out
    assert not any("unused" in n for n in inside)

    (cache / f"{names[1]}.tif").unlink()                                   # a used composite went missing
    r = pack(proj, ["{composites_of: [output/JCAT_new], as: all}"], "--dry-run")
    assert r.returncode != 0 and "not found" in (r.stdout + r.stderr), r.stdout + r.stderr
    sys.path.insert(0, str(ROOT / "scripts"))
    import pack_release
    line = pack_release.describe_run(proj / "output" / "JCAT_new")
    assert "v0.14 layout" in line and "monthly sentinel2 2024 (2 composites)" in line, line
    print("ok composites packed from the runs that used them:", len(want), "files")


if __name__ == "__main__":
    main()
