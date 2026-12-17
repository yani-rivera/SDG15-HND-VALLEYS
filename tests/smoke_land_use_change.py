"""Synthetic harmonized-change test:  MPLBACKEND=Agg python tests/smoke_land_use_change.py

Uses the real catalogues in catalogs/land_use/ and invented 10 m rasters with
known answers: a forest patch that grows, a new water body (must be flagged),
and single-pixel speckle in 2024 (must disappear with mmu_ha). Not real ICF data.
"""
import csv
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from land_use import land_use_change as luc  # noqa: E402

RES, X0, Y0, N = 10.0, 600000.0, 1640000.0, 300      # 3 km x 3 km, UTM 16N


def write(path, arr):
    with rasterio.open(path, "w", driver="GTiff", width=N, height=N, count=1, dtype="uint8",
                       crs="EPSG:32616", transform=from_origin(X0, Y0, RES, RES), nodata=0) as dst:
        dst.write(arr, 1)


def hexagon(cx, cy, d):
    return Polygon([(cx + d / 2 * math.cos(math.radians(60 * k)), cy + d / 2 * math.sin(math.radians(60 * k)))
                    for k in range(6)])


def main(languages=None):
    tmp = Path(tempfile.mkdtemp())
    a14 = np.full((N, N), 12, "uint8"); a14[:50, :50] = 2               # Pastos/Cultivos, forest 0.25 km2
    a18 = np.full((N, N), 24, "uint8"); a18[:100, :50] = 2              # forest grows to 0.5 km2
    a24 = np.full((N, N), 14, "uint8"); a24[:, 150:] = 6                # Pastizales + Cultivos ciclo corto
    a24[:100, :50] = 4                                                   # forest (Latifoliado Deciduo)
    a24[200:260, 200:260] = 17                                           # new water body, 36 ha
    a24[150, 60:120:4] = 4                                               # 15 single forest pixels (speckle)
    for y, a in ((2014, a14), (2018, a18), (2024, a24)):
        write(tmp / f"land_use_{y}.tif", a)
    from pyproj import Transformer
    lon_res, lat_res = Transformer.from_crs("EPSG:32616", "EPSG:4326", always_xy=True).transform(
        X0 + 2300, Y0 - 2300)                                            # centre of the water patch
    cfg = {"_project_root": str(tmp), "area_id": "TEST", "valley_uid": "HND-VAL-TEST",
           "workflow": {"land_use_icf": True, "land_use_change": True, "valley_delineation": True},
           "land_use": {"sources": {2014: "a", 2018: "b", 2024: "c"}},
           "land_use_change": {"catalogue_dir": str(ROOT / "catalogs" / "land_use"), "mmu_ha": 0.5,
                               "flag_min_ha": 25,
                               "known_changes": [{"id": "res", "name": "Test reservoir", "cause": "reservoir",
                                                  "transition": ["*", "WAT"], "date": "2020", "source": "synthetic",
                                                  "lon": lon_res, "lat": lat_res, "radius_km": 1, "min_ha": 10}]},
           "render": {"background": "#F3ECDF", "title_color": "#2B261F", "formats": ["png"], "dpi": 60}}
    if languages:
        cfg["render"]["languages"] = languages
    assert luc.configure(cfg)
    cells = [(hexagon(X0 + 500, Y0 - 500, 250), {"hex_uid": "H1"}),
             (hexagon(X0 + 2300, Y0 - 2300, 250), {"hex_uid": "H2"})]
    paths, meta = luc.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic"},
                          {"cells": cells, "polygons": []}, "EPSG:32616", [], tmp)

    t = meta["group_area_km2"]
    assert math.isclose(t[2014]["FOR"], .25) and math.isclose(t[2024]["FOR"], .5), t   # speckle removed
    assert math.isclose(t[2024]["WAT"], .36)
    with open(tmp / "land_use_transitions_2014_2024.csv", encoding="utf-8-sig") as fh:
        tr = {(r["from_group"], r["to_group"]): float(r["area_km2"]) for r in csv.DictReader(fh)}
    assert math.isclose(tr[("AGR_PAS", "FOR")], .25) and math.isclose(tr[("AGR_PAS", "WAT")], .36), tr
    with open(tmp / "land_use_change_flags.csv", encoding="utf-8-sig") as fh:
        flags = list(csv.DictReader(fh))
    assert len(flags) == 2 and flags[0]["transition"] == "*->WAT", flags      # water 36 ha, forest 25 ha
    with open(tmp / "land_use_change_hex.csv", encoding="utf-8-sig") as fh:
        hx = {(r["hex_uid"], r["group_id"]): float(r["delta_pp"]) for r in csv.DictReader(fh)}
    assert math.isclose(hx[("H2", "WAT")], 100) and math.isclose(hx[("H1", "FOR")], 25), hx
    posters = [tmp / lang / "land_use_change_TEST.png" for lang in languages] if languages and len(languages) > 1 \
        else [tmp / "land_use_change_TEST.png"]
    assert all(p.is_file() for p in posters), posters
    assert flags[0]["imagery_check"].startswith("known: Test reservoir"), flags[0]
    assert flags[1]["imagery_check"] == "pending"
    assert math.isclose(meta["known_changes"][0]["area_km2"], .36)
    with open(tmp / "land_use_groups.csv", encoding="utf-8-sig") as fh:
        g = {(r["year"], r["group_id"]): r for r in csv.DictReader(fh)}
    assert float(g[("2024", "FOR")]["area_km2_no_mmu"]) > float(g[("2024", "FOR")]["area_km2"])   # speckle counted

    print("ok  forest", t[2014]["FOR"], "->", t[2024]["FOR"], "km2; water flag", flags[0]["patch_ha"], "ha;",
          "speckle removed by", meta["mmu_pixels"], "px sieve")
    print("outputs:", *[p.name for p in paths])
    return tmp


if __name__ == "__main__":
    main()
