"""Reuse composites on a new floor:  MPLBACKEND=Agg python tests/smoke_composites_from.py

Floor A is processed (fake scenes, no network) and saved as a GeoPackage. Floor B is
A grown by 60 m (inside the 100 m composite margin). Running B with composites_from=A
must search nothing, report full coverage, and give B's statistics. A season missing
from the cache is skipped and reported, not downloaded.
"""
import csv
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from vegetation import vegetation  # noqa: E402
import smoke_vegetation as sv  # noqa: E402


def main():
    import pyogrio
    tmp = Path(tempfile.mkdtemp())
    A = box(600000, 1640000, 602000, 1641000)
    B = A.buffer(60, join_style=2)
    gp = tmp / "floorA.gpkg"
    pyogrio.raw.write(gp, geometry=np.array([shapely.to_wkb(A)], dtype=object), field_data=[np.array([1])],
                      fields=["id"], layer="valley_bottom", crs="EPSG:32616", geometry_type="Polygon", driver="GPKG")
    cfg = {"_project_root": str(tmp), "area_id": "T", "valley_uid": "V",
           "workflow": {"vegetation_indicators": True, "valley_delineation": True},
           "valley_bottom": {"hexagons": {"enabled": False}},
           "vegetation": {"series": ["sentinel2"], "years": [2018, 2018], "buffer_m": 100, "block_px": 64,
                          "workers": 2},
           "render": {"background": "#F3ECDF", "title_color": "#2B261F", "formats": ["png"], "dpi": 40}}
    vegetation.configure(cfg)
    vegetation.run(cfg, {"title": "T"}, {"polygons": [A], "cells": []}, "EPSG:32616", tmp, search_fn=sv.fake_search)
    n = sv.CALLS["search"]
    cfg["vegetation"]["composites_from"] = str(gp)
    cfg["vegetation"]["years"] = [2018, 2019]                 # 2019 is not cached: must be skipped
    out = tmp / "runB"
    out.mkdir()
    vegetation.run(cfg, {"title": "T"}, {"polygons": [B], "cells": []}, "EPSG:32616", out, search_fn=sv.fake_search)
    assert sv.CALLS["search"] == n, "downloaded in composites_from mode"
    meta = json.loads((out / "vegetation_metadata.json").read_text(encoding="utf-8"))
    cf = meta["composites_from"]
    assert cf["coverage"]["sentinel2"]["pixels_covered"] == 1.0 and cf["current_floor_km2"] > cf["source_floor_km2"]
    assert any("2019" in s and "not cached" in s for s in meta["skipped"])
    with open(out / "vegetation_indicators_valley.csv", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows and all(r["year"] == "2018" for r in rows)
    print(f"ok  floor {cf['source_floor_km2']:.3f} -> {cf['current_floor_km2']:.3f} km2 from cache, coverage 100%, "
          f"no download; uncached 2019 skipped")


if __name__ == "__main__":
    main()
