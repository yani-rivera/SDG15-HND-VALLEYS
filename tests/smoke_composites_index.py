"""The composite cache index and packing from it (v0.14.3):  python tests/smoke_composites_index.py

A fake cache with two floors, a month made twice (the first copy before the month ended), a seasonal file
without a code in its name, and Landsat. Checks:
- scripts/index_composites.py writes composites_index.csv (utf-8-sig) with one row per composite, the newest
  copy marked current, the early copy marked incomplete, the floor codes from the bounds;
- --floor-of gives the floor code of a run's GeoPackage;
- pack_release `composites:` packs the current composites of one sensor, kind, years and floor (with their
  .json and the chosen index rows), never the older copy or the other floor;
- a vegetation run updates the index of its cache (tests/smoke_languages vegetation run).
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from vegetation import cache_index  # noqa: E402

FLOOR_A = [600000.0, 1640000.0, 602000.0, 1641000.0]
FLOOR_B = [610000.0, 1650000.0, 615000.0, 1652000.0]


def composite(cache, name, sensor, year, season, months, floor, made, end):
    (cache / f"{name}.tif").write_bytes(os.urandom(150_000))
    rec = {"params_hash": name[-8:], "params": {"valley": floor, "dates": [f"{year}-01-01", end]},
           "search": {"items_found": 9, "items_used": [{"id": f"s{i}"} for i in range(4)]}, "failures": [],
           "created_utc": made, "sensor": sensor, "year": year, "season": season, "months": months}
    (cache / f"{name}.json").write_text(json.dumps(rec), encoding="utf-8")


def gpkg_for(path, bounds):
    import numpy as np
    import pyogrio
    import shapely
    from shapely.geometry import box
    pyogrio.raw.write(path, geometry=np.array([shapely.to_wkb(box(*bounds))], dtype=object),
                      field_data=[np.array([1])], fields=["component_id"], layer="valley_bottom",
                      crs="EPSG:32616", geometry_type="Polygon", driver="GPKG")


def main():
    proj = Path(tempfile.mkdtemp())
    (proj / "config").mkdir()
    (proj / "VERSION").write_text("9.9.9", encoding="utf-8")
    cache = proj / "data" / "raw" / "vegetation" / "JCAT"
    cache.mkdir(parents=True)
    composite(cache, "sentinel2_2024_m08_aaaa0001", "sentinel2", 2024, "m08", [8], FLOOR_A, "2024-08-15", "2024-08-31")
    composite(cache, "sentinel2_2024_m08_aaaa0002", "sentinel2", 2024, "m08", [8], FLOOR_A, "2024-09-02", "2024-08-31")
    composite(cache, "sentinel2_2024_m09_aaaa0003", "sentinel2", 2024, "m09", [9], FLOOR_A, "2024-10-01", "2024-09-30")
    composite(cache, "sentinel2_2024_m09_bbbb0004", "sentinel2", 2024, "m09", [9], FLOOR_B, "2024-10-01", "2024-09-30")
    composite(cache, "landsat_2024_m08_aaaa0005", "landsat", 2024, "m08", [8], FLOOR_A, "2024-09-05", "2024-08-31")
    composite(cache, "sentinel2_2019_dry", "sentinel2", 2019, "dry", [2, 3, 4], FLOOR_A, "2026-12-10", "2019-04-30")

    # 1. the index command
    run_dir = proj / "output" / "JCAT_x" / "terrain"
    run_dir.mkdir(parents=True)
    gpkg_for(run_dir / "tanaka_JCAT.gpkg", FLOOR_A)
    env = {**os.environ}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "index_composites.py"), "--area", "JCAT",
                        "--cache-dir", str(proj / "data" / "raw" / "vegetation"),
                        "--floor-of", str(run_dir / "tanaka_JCAT.gpkg")], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    fa, fb = cache_index.floor_id(FLOOR_A), cache_index.floor_id(FLOOR_B)
    assert f"floor of {run_dir / 'tanaka_JCAT.gpkg'}: {fa}" in r.stdout, r.stdout
    assert "1 older copies" in r.stdout and f"floor {fb}" in r.stdout, r.stdout
    raw = (cache / "composites_index.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    with (cache / "composites_index.csv").open(encoding="utf-8-sig") as f:
        idx = {row["file"]: row for row in csv.DictReader(f)}
    assert len(idx) == 6
    assert idx["sentinel2_2024_m08_aaaa0001.tif"]["current"] == "no"
    assert idx["sentinel2_2024_m08_aaaa0001.tif"]["complete"] == "no"
    assert idx["sentinel2_2024_m08_aaaa0002.tif"]["current"] == "yes"
    assert idx["sentinel2_2019_dry.tif"]["kind"] == "season" and idx["sentinel2_2019_dry.tif"]["floor_id"] == fa
    assert idx["sentinel2_2024_m09_bbbb0004.tif"]["floor_id"] == fb and idx["landsat_2024_m08_aaaa0005.tif"]["scenes_used"] == "4"

    # 2. packing from the index, the floor given by a run's GeoPackage
    cfg = ("release:\n  name: S2_v1\n  out_dir: release/s2\n  limit_mb: 1\n  sources:\n"
           "    - {composites: {area: JCAT, sensor: sentinel2, kind: month, years: [2024, 2024], "
           "floor: output/JCAT_x/terrain/tanaka_JCAT.gpkg}, as: sentinel2_monthly}\n")
    (proj / "config" / "pack.yaml").write_text(cfg, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "pack_release.py"), "--config",
                        str(proj / "config" / "pack.yaml")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    inside = set()
    for z in (proj / "release" / "s2").glob("*.zip"):
        inside |= set(zipfile.ZipFile(z).namelist())
    want = {f"sentinel2_monthly/{n}.{e}" for n in ("sentinel2_2024_m08_aaaa0002", "sentinel2_2024_m09_aaaa0003")
            for e in ("tif", "json")} | {"sentinel2_monthly/composites_index.csv"}
    assert inside == want, sorted(inside ^ want)

    # 3. an empty selection says what to check
    (proj / "config" / "pack.yaml").write_text(cfg.replace("sentinel2, kind", "landsat, kind").replace(
        "years: [2024, 2024]", "years: [2030, 2031]"), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "pack_release.py"), "--config",
                        str(proj / "config" / "pack.yaml"), "--dry-run"], capture_output=True, text=True)
    assert r.returncode != 0 and "index_composites.py" in (r.stdout + r.stderr)

    # 4. a vegetation run updates its cache's index
    import smoke_languages
    smoke_languages.vegetation_both()
    caches = list(Path(smoke_languages.OUT).rglob("composites_index.csv"))
    assert caches, "vegetation run did not write the cache index"
    print("ok composite index:", len(idx), "rows; packed", len(want), "files from the index")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "tests"))
    main()
