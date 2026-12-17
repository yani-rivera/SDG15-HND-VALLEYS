"""Synthetic vegetation-indicator test:  MPLBACKEND=Agg python tests/smoke_vegetation.py

No network: fake scenes stand in for Planetary Computer. The valley floor gets
greener each year (dry NDVI 0.30 -> 0.45), rainy season is greener than dry,
40% of each scene is cloud (garbage values, masked), one scene always fails.
Checks: median recovered through clouds, failure recorded not fatal, years before
the sensor archive skipped, cache reused on a second run, poster written.
"""
import csv
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
from shapely.geometry import box, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from vegetation import vegetation  # noqa: E402

CALLS = {"search": 0}


class FakeReader:
    def __init__(self, scene, w, h):
        self.s, self.w, self.h = scene, w, h
        self.cloud = scene.rng.random((h, w)) > .4          # one cloud pattern per scene

    def __enter__(self):
        if self.s.broken:
            raise OSError("simulated network failure")
        return self

    def __exit__(self, *exc):
        return False

    def band(self, name, win):
        sl = np.s_[win.row_off:win.row_off + win.height, win.col_off:win.col_off + win.width]
        red = np.full((self.h, self.w), .05, "float32")[sl]
        if name == "red":
            return red
        if name == "nir":        # ndvi = (nir-red)/(nir+red) -> nir = red(1+n)/(1-n)
            out = red * (1 + self.s.ndvi) / (1 - self.s.ndvi)
            out[~self.cloud[sl]] = .9                          # cloud: garbage value, must be masked
            return out
        return np.full((self.h, self.w), .15, "float32")[sl]

    def clear(self, win):
        return self.cloud[win.row_off:win.row_off + win.height, win.col_off:win.col_off + win.width]


class FakeScene:
    def __init__(self, sid, ndvi, rng, broken=False):
        self.id, self.ndvi, self.rng, self.broken = sid, ndvi, rng, broken

    def open(self, crs, transform, w, h):
        return FakeReader(self, w, h)


def fake_search(sensor, bbox, start, end, max_cloud, max_items, url):
    CALLS["search"] += 1
    year, wet = int(start[:4]), start[5:7] >= "07"
    base = .30 + .05 * (year - 2017) + (.25 if wet else 0)
    rng = np.random.default_rng(year)
    scenes = [FakeScene(f"{sensor['name']}-{start}-{i}", base, rng) for i in range(5)]
    scenes.append(FakeScene("broken", base, rng, broken=True))
    return scenes, {"items_used": [{"id": s.id} for s in scenes], "items_found": 6}


def main():
    tmp = Path(tempfile.mkdtemp())
    x0, y0 = 600000, 1640000
    valley = box(x0, y0, x0 + 3000, y0 + 1200)
    hexagon = Polygon([(x0 + 500 + 125 * math.cos(math.radians(60 * k)), y0 + 600 + 125 * math.sin(math.radians(60 * k)))
                       for k in range(6)])
    cfg = {"_project_root": str(tmp), "area_id": "TEST", "valley_uid": "V",
           "workflow": {"vegetation_indicators": True, "valley_delineation": True},
           "valley_bottom": {"hexagons": {"enabled": False}},
           "vegetation": {"series": ["sentinel2", "landsat"], "years": [2016, 2020], "buffer_m": 100,
                          "block_px": 64, "min_valid_fraction": .6,
                          "source_notes": [{"sensor": "sentinel2", "year": 2019, "season": "wet",
                                            "note": "test note"}]},
           "render": {"background": "#F3ECDF", "title_color": "#2B261F", "formats": ["png"], "dpi": 60}}
    assert vegetation.configure(cfg)
    bottom = {"polygons": [valley], "cells": [(hexagon, {"hex_uid": "H1"})]}
    paths, summary = vegetation.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic"}, bottom, "EPSG:32616",
                                    tmp, search_fn=fake_search)
    with open(tmp / "vegetation_indicators_valley.csv", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    get = lambda s, y, season, idx: next(float(r["median"]) for r in rows
                                         if r["sensor"] == s and r["year"] == str(y) and r["season"] == season
                                         and r["index"] == idx)
    assert not any(r["sensor"] == "sentinel2" and r["year"] == "2016" for r in rows)       # before archive
    assert math.isclose(get("sentinel2", 2017, "dry", "ndvi"), .30, abs_tol=1e-3)
    assert math.isclose(get("sentinel2", 2020, "dry", "ndvi"), .45, abs_tol=1e-3)
    assert math.isclose(get("landsat", 2016, "dry", "ndvi"), .25, abs_tol=1e-3)
    assert math.isclose(get("landsat", 2019, "wet-dry", "ndvi_swing"), .25, abs_tol=1e-3)
    import json
    meta = json.loads((tmp / "vegetation_metadata.json").read_text(encoding="utf-8"))
    assert all(c["scenes_failed"] == 1 for c in meta["composites"])
    with open(tmp / "vegetation_indicators_hex.csv", encoding="utf-8-sig") as fh:
        assert any(r["hex_uid"] == "H1" for r in csv.DictReader(fh))
    noted = [r for r in rows if r["source_note"]]
    assert noted and all(r["sensor"] == "sentinel2" and r["year"] == "2019" for r in noted), noted
    assert all("source_note" in r["flags"] for r in noted)
    n = CALLS["search"]
    vegetation.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic"}, bottom, "EPSG:32616", tmp,
                   search_fn=fake_search)
    assert CALLS["search"] == n, "cache not reused"
    assert (tmp / "vegetation_TEST.png").is_file()
    print(f"ok  {n} composites built, cache reused on rerun; S2 dry NDVI 2017 {get('sentinel2', 2017, 'dry', 'ndvi'):.3f}"
          f" -> 2020 {get('sentinel2', 2020, 'dry', 'ndvi'):.3f}; skipped: {len(meta['skipped'])}")
    return tmp


if __name__ == "__main__":
    main()
