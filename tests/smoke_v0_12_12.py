"""v0.12.12 features:  MPLBACKEND=Agg python tests/smoke_v0_12_12.py

- vegetation.years as a range [first, last] or an explicit list [2019, 2020, 2026];
- a month that is not finished is flagged "incomplete", and its cached composite is rebuilt once
  the month is over (it was made with only part of the month);
- lines break at missing months instead of bridging them;
- a short config with no render colours, formats or dpi still draws every poster;
- the green calendar (years x months) and the change maps (m08 -> m09: GeoTIFF, CSV, poster).
No network: fake scenes as in smoke_vegetation_monthly.
"""
import csv
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from vegetation import vegetation  # noqa: E402
from smoke_vegetation import FakeScene  # noqa: E402
from smoke_vegetation_monthly import CYCLE  # noqa: E402
from vegetation.veg_poster import _with_gaps  # noqa: E402

SEARCHES = []


def fake_search(sensor, bbox, start, end, max_cloud, max_items, url):
    y, m = int(start[:4]), int(start[5:7])
    SEARCHES.append((y, m))
    if (y, m) == (2022, 7):                                    # a month with no clear scene at all
        return [], {"items_used": [], "items_found": 0}
    rng = np.random.default_rng(y * 100 + m)
    return [FakeScene(f"{y}-{m}-{i}", CYCLE[m], rng) for i in range(3)], {"items_used": [1, 2, 3], "items_found": 3}


def with_today(day):
    class D(date):
        @classmethod
        def today(cls):
            return day
    vegetation.date = D


def run(tmp, years, today):
    with_today(today)
    seasons = {f"m{m:02d}": {"months": [m]} for m in range(1, 13)}
    cfg = {"_project_root": str(tmp), "area_id": "TEST", "valley_uid": "V", "project": "SDG15-HND-VALLEYS",
           "workflow": {"vegetation_indicators": True, "valley_delineation": True},
           "valley_bottom": {"hexagons": {"enabled": False}},
           "vegetation": {"series": ["sentinel2"], "years": years, "seasons": seasons, "buffer_m": 100,
                          "block_px": 64, "workers": 1, "change_maps": [["m08", "m09"]]},
           "render": {"posters": {"vegetation": {"enabled": True}}}}    # no colours, formats or dpi
    assert vegetation.configure(cfg)
    out = tmp / f"out_{today.isoformat()}"
    out.mkdir()
    x0, y0 = 600000, 1640000
    paths, summary = vegetation.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic"},
                                    {"polygons": [box(x0, y0, x0 + 2000, y0 + 1000)], "cells": []},
                                    "EPSG:32616", out, search_fn=fake_search)
    return out, paths, summary


def main():
    # years: range or explicit list
    assert vegetation.year_list({"years": [2019, 2020, 2026]}) == [2019, 2020, 2026]
    assert vegetation.year_list({"years": [2023, 2026]}) == [2023, 2024, 2025, 2026]
    assert vegetation.year_list({"years": 2024}) == [2024]
    try:
        vegetation.year_list({"years": [2026, 2023]})
        raise AssertionError("reversed range accepted")
    except ValueError:
        pass
    # gaps
    xs, ys = _with_gaps([1, 2, 4, 5], [.1, .2, .4, .5])
    assert np.isnan(ys[2]) and xs == [1, 2, 3, 4, 5]

    tmp = Path(tempfile.mkdtemp())
    # run 1: "today" is 15 Dec 2024 -> Dec 2024 is incomplete; years given as a list
    out1, paths1, s1 = run(tmp, [2020, 2022, 2024], date(2024, 12, 15))
    assert not any(y in (2021, 2023) for y, _ in SEARCHES), "years [2020, 2022, 2024] must skip 2021 and 2023"
    with open(out1 / "vegetation_indicators_valley.csv", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if r["index"] == "ndvi"]
    dec = next(r for r in rows if r["year"] == "2024" and r["season"] == "m12")
    assert "incomplete" in dec["flags"], dec
    assert s1["incomplete_rows"] == 2                          # ndvi + ndmi of Dec 2024
    names = {Path(p).name for p in paths1}
    assert "vegetation_TEST.png" in names and "vegetation_calendar_TEST.png" in names, names
    assert "vegetation_change_TEST_m08_m09.png" in names, names
    assert "vegetation_change_TEST_sentinel2_2022_m08_m09.tif" in names
    with open(out1 / "vegetation_change_valley.csv", encoding="utf-8-sig") as fh:
        ch = list(csv.DictReader(fh))
    want = CYCLE[9] - CYCLE[8]
    assert len(ch) == 3 and all(abs(float(c["median_change"]) - want) < 1e-3 for c in ch), ch
    assert all(float(c["share_greened"]) > .99 for c in ch)
    import rasterio
    with rasterio.open(out1 / "vegetation_change_TEST_sentinel2_2024_m08_m09.tif") as src:
        a = src.read(1)
    assert np.isfinite(a).any() and abs(np.nanmedian(a) - want) < 1e-3

    # run 2: "today" is 5 Jan 2025 -> only Dec 2024 is downloaded again (the rest comes from the cache)
    SEARCHES.clear()
    out2, _, s2 = run(tmp, [2020, 2022, 2024], date(2025, 1, 5))
    assert SEARCHES == [(2024, 12)], SEARCHES
    assert s2["incomplete_rows"] == 0
    # July 2022 had no clear scene: no value, so the line breaks there
    with open(out2 / "vegetation_indicators_valley.csv", encoding="utf-8-sig") as fh:
        jul = [r for r in csv.DictReader(fh) if r["year"] == "2022" and r["season"] == "m07" and r["index"] == "ndvi"]
    assert not jul or jul[0]["median"] in ("", "None"), jul
    print("ok v0.12.12: year lists, incomplete month flagged then rebuilt, gaps, defaults, calendar, change maps")
    return out2


if __name__ == "__main__":
    main()
