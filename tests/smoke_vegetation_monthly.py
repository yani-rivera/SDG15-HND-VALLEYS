"""Monthly poster test:  MPLBACKEND=Agg python tests/smoke_vegetation_monthly.py

Fake scenes with a valley-like yearly cycle (brown in April, green-up in May-June,
canícula dip in Jul-Aug, peak Sep-Oct); 2024 greens up one month later.
Checks the monthly curve is recovered and the year-round poster is drawn.
"""
import csv
import sys
import tempfile
from pathlib import Path

import numpy as np
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from vegetation import vegetation  # noqa: E402
from smoke_vegetation import FakeScene  # noqa: E402

CYCLE = {1: .40, 2: .33, 3: .27, 4: .22, 5: .35, 6: .55, 7: .52, 8: .50, 9: .64, 10: .66, 11: .58, 12: .48}


def fake_search(sensor, bbox, start, end, max_cloud, max_items, url):
    y, m = int(start[:4]), int(start[5:7])
    v = CYCLE[m] if not (y == 2024 and m == 5) else .24        # late green-up in 2024
    rng = np.random.default_rng(y * 100 + m)
    return [FakeScene(f"{y}-{m}-{i}", v, rng) for i in range(4)], {"items_used": [1, 2, 3, 4], "items_found": 4}


def main():
    tmp = Path(tempfile.mkdtemp())
    seasons = {f"m{m:02d}": {"months": [m]} for m in range(1, 13)}
    cfg = {"_project_root": str(tmp), "area_id": "TEST", "valley_uid": "V",
           "workflow": {"vegetation_indicators": True, "valley_delineation": True},
           "valley_bottom": {"hexagons": {"enabled": False}},
           "vegetation": {"series": ["sentinel2"], "years": [2023, 2024], "seasons": seasons, "buffer_m": 100,
                          "block_px": 64, "workers": 2},
           "render": {"background": "#F3ECDF", "title_color": "#2B261F", "formats": ["png"], "dpi": 60}}
    vegetation.configure(cfg)
    x0, y0 = 600000, 1640000
    vegetation.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic"}, {"polygons": [box(x0, y0, x0 + 2000, y0 + 1000)],
                   "cells": []}, "EPSG:32616", tmp, search_fn=fake_search)
    with open(tmp / "vegetation_indicators_valley.csv", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if r["index"] == "ndvi"]
    get = lambda y, m: float(next(r["median"] for r in rows if r["year"] == str(y) and r["season"] == f"m{m:02d}"))
    assert abs(get(2023, 4) - .22) < 1e-3 and abs(get(2023, 10) - .66) < 1e-3 and get(2024, 5) < get(2023, 5)
    assert (tmp / "vegetation_TEST.png").is_file()
    print(f"ok  2023: Apr {get(2023, 4):.2f} -> Oct {get(2023, 10):.2f}; May 2023 {get(2023, 5):.2f} vs 2024 {get(2024, 5):.2f} (late green-up)")
    return tmp


if __name__ == "__main__":
    main()
