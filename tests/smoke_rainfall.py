"""Synthetic rainfall test:  MPLBACKEND=Agg python tests/smoke_rainfall.py

No network: a fake reader returns 0.05 deg rain grids. Rains start in May until
2000 and one month later each decade after (shift to be detected); one month is
"not yet published". Checks onset detection, valley weighting, nodata, cache reuse.
"""
import csv
import sys
import tempfile
from pathlib import Path

import numpy as np
from rasterio.transform import from_origin
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rain import rainfall  # noqa: E402

CALLS = {"n": 0}


def rain(year, month):
    start = 5 + max(0, (year - 2000) // 10)             # May, then June from 2010, July from 2020
    return 220.0 if start <= month <= 10 else 20.0


def fake_reader(url, bounds):
    CALLS["n"] += 1
    y, m = (int(v) for v in url.rsplit("chirps-v3.0.", 1)[1].split(".")[:2])
    if (y, m) == (2005, 3):
        raise rainfall.NotPublished(url)
    arr = np.full((6, 6), rain(y, m), "float32")
    arr[0, 0] = -9999                                     # nodata pixel (outside valley anyway)
    return arr, from_origin(-86.2, 14.95, .05, .05), "EPSG:4326"


def main():
    tmp = Path(tempfile.mkdtemp())
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", "EPSG:32616", always_xy=True).transform
    x0, y0 = t(-86.1, 14.75)
    valley = box(x0, y0, x0 + 8000, y0 + 4000)
    cfg = {"_project_root": str(tmp), "area_id": "TEST", "valley_uid": "V",
           "workflow": {"rainfall": True, "valley_delineation": True},
           "rainfall": {"years": [1995, 2024], "baseline": [1995, 2020]},
           "render": {"background": "#F3ECDF", "title_color": "#2B261F", "formats": ["png"], "dpi": 60}}
    assert rainfall.configure(cfg)
    paths, summary = rainfall.run(cfg, {"title": "Test Valley"}, {"polygons": [valley]}, "EPSG:32616", tmp,
                                  reader=fake_reader)
    with open(tmp / "rainfall_calendar.csv", encoding="utf-8-sig") as fh:
        cal = {int(r["year"]): r for r in csv.DictReader(fh)}
    assert cal[1999]["onset_month"] == "5" and cal[2015]["onset_month"] == "6" and cal[2022]["onset_month"] == "7", cal
    assert cal[2022]["end_month"] == "10"
    assert 2005 not in cal                               # incomplete year (March unavailable)
    with open(tmp / "rainfall_monthly_valley.csv", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert abs(float(next(r["rain_mm"] for r in rows if r["year"] == "1999" and r["month"] == "7")) - 220) < 1e-6
    n = CALLS["n"]
    rainfall.run(cfg, {"title": "Test Valley"}, {"polygons": [valley]}, "EPSG:32616", tmp, reader=fake_reader)
    assert CALLS["n"] - n == 1, CALLS["n"] - n            # only the unpublished month is asked again
    assert (tmp / "rainfall_TEST.png").is_file()
    print("ok  onset May (1999) -> June (2015) -> July (2022); unpublished month skipped; cache reused")
    return tmp


if __name__ == "__main__":
    main()
