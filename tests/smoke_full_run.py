"""A complete run of scripts/run.py, offline, in two languages (v0.14.0):
    MPLBACKEND=Agg python tests/smoke_full_run.py

A synthetic valley (a flat floor between two ridges) as a local DEM, three synthetic ICF maps, and the
all-options template with these workflows on: DEM, terrain, Tanaka, valley delineation, profiles,
geomorphometry, ICF land use, land-use change, valley profile. Labels, roads and locator are off (no network).

Checks the run folder layout: data in theme folders, posters in en/ and es/ inside them, records/, the
README index, and that every "Data files" link in the viewer points to a file that exists.
"""
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
import yaml
from pyproj import Transformer
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
W, S, E, N = -86.06, 14.70, -86.00, 14.76          # about 6.5 km x 6.6 km
EPSG = 32616


def project():
    tmp = Path(tempfile.mkdtemp())
    for d in ("config", "catalogs/areas", "catalogs/valley_measures", "catalogs/political_geography", "data/local"):
        (tmp / d).mkdir(parents=True)
    (tmp / "catalogs/areas/areas.csv").write_text(
        "area_id,title,subtitle,west,south,east,north,utm_epsg,interval_m\n"
        f"TEST,Test Valley,Olancho · Honduras,{W},{S},{E},{N},{EPSG},50\n", encoding="utf-8-sig")
    (tmp / "catalogs/valley_measures/valleys.csv").write_text("valley_uid,area_id\nHN-VAL-TEST-0001,TEST\n",
                                                              encoding="utf-8-sig")
    import shutil
    for c in ("land_use", "sources", "labels"):                        # catalogues shipped with the code
        shutil.copytree(ROOT / "catalogs" / c, tmp / "catalogs" / c)
    (tmp / "VERSION").write_text((ROOT / "VERSION").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp / "CITATION.cff").write_text((ROOT / "CITATION.cff").read_text(encoding="utf-8"), encoding="utf-8")
    return tmp


def rasters(tmp):
    tr = Transformer.from_crs("EPSG:4326", f"EPSG:{EPSG}", always_xy=True).transform
    x0, y1 = tr(W - .01, N + .01)
    x1, y0 = tr(E + .01, S - .01)
    res = 30.0
    w, h = int((x1 - x0) / res), int((y1 - y0) / res)
    yy, xx = np.mgrid[0:h, 0:w]
    across = np.abs(xx - w / 2) * res                                     # distance from the valley axis (m)
    z = 350 + yy * 0.3 + np.clip(across - 1500, 0, None) * 0.35          # 3 km wide floor, ridges both sides
    z += 15 * np.sin(yy / 17) * (across > 1500)
    dem = tmp / "data/local/dem.tif"
    with rasterio.open(dem, "w", driver="GTiff", width=w, height=h, count=1, dtype="float32",
                       crs=f"EPSG:{EPSG}", transform=from_origin(x0, y1, res, res), nodata=-9999) as d:
        d.write(z.astype("float32"), 1)
    r10 = 10.0
    w10, h10 = int((x1 - x0) / r10), int((y1 - y0) / r10)
    codes = {2014: (12, 2), 2018: (24, 2), 2024: (14, 4)}                # agriculture/pasture, forest
    for year, (farm, forest) in codes.items():
        a = np.full((h10, w10), farm, "uint8")
        a[: h10 // 3, : w10 // 2] = forest
        if year == 2024:
            a[h10 // 2: h10 // 2 + 40, w10 // 2: w10 // 2 + 40] = 17     # new water
        with rasterio.open(tmp / f"data/local/icf_{year}.tif", "w", driver="GTiff", width=w10, height=h10, count=1,
                           dtype="uint8", crs=f"EPSG:{EPSG}", transform=from_origin(x0, y1, r10, r10), nodata=0) as d:
            d.write(a, 1)
    return dem


def config(tmp, dem):
    cfg = yaml.safe_load((ROOT / "config" / "config_template_all_options.yaml").read_text(encoding="utf-8"))
    cfg["area_id"], cfg["valley_uid"] = "TEST", "HN-VAL-TEST-0001"
    cfg["workflow"].update(land_use_icf=True, land_use_change=True, valley_profile=True)
    cfg["dem"].update(source="local", local_path=str(dem),
                      local_origin={"name": "synthetic", "url": "test", "obtained": "2026-12-17",
                                    "license": "none", "credit": "synthetic"})
    cfg["labels"]["show"] = False
    cfg["roads"]["show"] = False
    cfg["render"].update(dpi=50, figure_width_in=6)
    cfg["render"]["languages"] = ["en", "es"]
    cfg["render"]["elevation_graph"]["profiles"].update(dpi=50, figure_width_in=6, items=[
        {"id": "A", "name": "Test transverse profile", "name_es": "Perfil transversal de prueba", "type": "transverse",
         "enabled": True, "line": {"from": [W + .005, (S + N) / 2], "to": [E - .005, (S + N) / 2]}, "samples": 300}])
    cfg["valley_bottom"]["selection"] = {"mode": "all", "max_snap_distance_m": 750, "seeds": []}
    cfg["land_use"]["sources"] = {y: str(tmp / f"data/local/icf_{y}.tif") for y in (2014, 2018, 2024)}
    cfg["land_use"]["origins"] = {y: {"url": "synthetic", "obtained": "2026-12-17", "credit": "test"}
                                  for y in (2014, 2018, 2024)}
    path = tmp / "config" / "config_TEST.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def main():
    tmp = project()
    path = config(tmp, rasters(tmp))
    env = {**os.environ, "MPLBACKEND": "Agg"}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "run.py"), "--config", str(path)],
                       capture_output=True, text=True, env=env, timeout=900)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    run = next((tmp / "output").glob("TEST_*"))
    files = {p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file()}
    must = ["README.md", "records/provenance.json", "records/data_sources.csv", "records/DATA_SOURCES.md",
            "records/report_TEST.pdf",
            "terrain/tanaka_TEST.gpkg", "terrain/tanaka_TEST.html",
            "terrain/en/tanaka_TEST_terrain.png", "terrain/es/tanaka_TEST_terrain.png",
            "valley/valley_metrics.csv", "valley/valley_profile.csv", "valley/profile_A.csv",
            "valley/en/scientific_profiles.png", "valley/es/scientific_profiles.png",
            "land_use/land_use_2024.tif", "land_use/land_use_groups.csv",
            "land_use/en/land_use_2024.png", "land_use/es/land_use_2024.png",
            "land_use/en/land_use_change_TEST.png", "land_use/es/land_use_change_TEST.png"]
    missing = [m for m in must if m not in files]
    assert not missing, (missing, sorted(files))
    top = [f for f in files if "/" not in f]
    assert top == ["README.md"], top                                    # nothing else loose in the run folder
    assert not any(f.endswith(".png") and f.count("/") == 1 for f in files), \
        [f for f in files if f.endswith(".png") and f.count("/") == 1]   # every poster in a language folder

    # ids and cross-reads in the new layout
    with (run / "valley" / "valley_profile.csv").open(encoding="utf-8-sig") as f:
        prof = next(csv.DictReader(f))
    assert prof["run_id"] == run.name, prof["run_id"]
    with (run / "valley" / "valley_metrics.csv").open(encoding="utf-8-sig") as f:
        assert {r["run_id"] for r in csv.DictReader(f)} == {run.name}
    prov = json.loads((run / "records" / "provenance.json").read_text(encoding="utf-8"))
    assert any(o.endswith("records/report_TEST.pdf") for o in prov["outputs"])
    index = (run / "README.md").read_text(encoding="utf-8")
    assert all(f"## {t}/" in index for t in ("records", "terrain", "valley", "land_use"))

    # every data-file link in the viewer opens an existing file
    html = (run / "terrain" / "tanaka_TEST.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'"files":\s*(\[[^\]]*\])', html).group(1))
    assert data and all((run / "terrain" / f).resolve().is_file() for f in data), \
        [f for f in data if not (run / "terrain" / f).resolve().is_file()]
    assert any(f.startswith("../valley/") for f in data)
    print("ok full run:", run, f"({len(files)} files)")


if __name__ == "__main__":
    main()
