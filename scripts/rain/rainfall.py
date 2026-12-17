"""Monthly rainfall for the valley floor from CHIRPS v3.0 (optional workflow `rainfall`).

Each month's global GeoTIFF is read over HTTP for the valley window only (a few
0.05 deg pixels) and cached as a small clip with its source URL. The valley value is
the overlap-area-weighted mean of the pixels touching the floor. Months not yet
published are recorded as unavailable, not errors.

Outputs: monthly series, monthly normals (baseline years in config), a per-year
rain calendar (onset, end, wettest/driest three months, canícula dip) and a poster.
"""
import csv
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
from shapely.geometry import box
from shapely.ops import transform as shp_transform, unary_union

from tanaka_pipeline.config import resolve

DEFAULTS = {
    "dataset": "CHIRPS v3.0 monthly, global, final",
    "url_template": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/chirps-v3.0.{year}.{month:02d}.tif",
    "doi": "10.15780/G2JQ0P",
    "license": "Public domain (CC0), Climate Hazards Center, UC Santa Barbara",
    "years": [1981, date.today().year],
    "nodata": -9999,
    "baseline": [1991, 2020],
    "onset_mm": 100,
    "cache_dir": "data/raw/rainfall",
}
GDAL_HTTP = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_TIMEOUT": "60",
             "GDAL_HTTP_CONNECTTIMEOUT": "20", "GDAL_HTTP_MAX_RETRY": "3", "GDAL_HTTP_RETRY_DELAY": "3"}


def options(cfg):
    return {**DEFAULTS, **(cfg.get("rainfall") or {})}


def configure(cfg):
    if not cfg.get("workflow", {}).get("rainfall", False):
        return False
    if not cfg.get("workflow", {}).get("valley_delineation", False):
        raise ValueError("rainfall requires workflow.valley_delineation")
    o = options(cfg)
    y0, y1 = (int(v) for v in o["years"])
    b0, b1 = (int(v) for v in o["baseline"])
    if y1 < y0 or not (y0 <= b0 <= b1 <= y1):
        raise ValueError("rainfall.years must contain rainfall.baseline")
    if "{year}" not in o["url_template"] or "{month" not in o["url_template"]:
        raise ValueError("rainfall.url_template needs {year} and {month:02d}")
    return True


# -------------------------------------------------------------------- reading
class NotPublished(Exception):
    pass


def http_reader(url, bounds_ll):
    """Read the window covering bounds_ll (lon/lat) from a remote GeoTIFF. Returns (array, transform, crs)."""
    import rasterio as rio
    from rasterio.windows import from_bounds, Window
    with rio.Env(**GDAL_HTTP):
        try:
            src = rio.open(url)
        except Exception as e:                              # 404 and friends
            if "404" in str(e) or "not recognized" in str(e) or "does not exist" in str(e):
                raise NotPublished(url) from e
            raise
        with src:
            w = from_bounds(*bounds_ll, transform=src.transform)
            c0, r0 = max(0, math.floor(w.col_off) - 1), max(0, math.floor(w.row_off) - 1)
            c1 = min(src.width, math.ceil(w.col_off + w.width) + 1)
            r1 = min(src.height, math.ceil(w.row_off + w.height) + 1)
            win = Window(c0, r0, c1 - c0, r1 - r0)
            return src.read(1, window=win).astype("float32"), src.window_transform(win), src.crs


def cached_month(cfg, o, year, month, bounds_ll, cache, reader):
    import rasterio as rio
    path = cache / f"chirps_{year}_{month:02d}.tif"
    url = o["url_template"].format(year=year, month=month)
    if path.is_file():
        with rio.open(path) as src:
            return src.read(1).astype("float32"), src.transform, src.crs, url, "cached"
    arr, aff, crs = reader(url, bounds_ll)
    with rio.open(path, "w", driver="GTiff", width=arr.shape[1], height=arr.shape[0], count=1, dtype="float32",
                  crs=crs, transform=aff, nodata=float(o["nodata"])) as dst:
        dst.write(arr, 1)
        dst.update_tags(source_url=url, dataset=o["dataset"], doi=o["doi"], read_utc=date.today().isoformat())
    return arr, aff, crs, url, "downloaded"


def pixel_weights(aff, shape, src_crs, valley, crs):
    """Overlap area (m2) of each source pixel with the valley floor, computed in the valley CRS."""
    from pyproj import Transformer
    fwd = Transformer.from_crs(src_crs, crs, always_xy=True).transform
    wts = np.zeros(shape, "float64")
    for i in range(shape[0]):
        for j in range(shape[1]):
            x0, y0 = aff * (j, i)
            x1, y1 = aff * (j + 1, i + 1)
            cell = shp_transform(fwd, box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)).segmentize(abs(x1 - x0) / 8))
            if cell.intersects(valley):
                wts[i, j] = cell.intersection(valley).area
    return wts


# ----------------------------------------------------------------- statistics
def calendar_stats(series, onset_mm):
    """series: {month: mm} for one year (1-12). Onset/end = first/last month from March on with >= onset_mm."""
    vals = [series.get(m) for m in range(1, 13)]
    if any(v is None for v in vals):
        return None
    rainy = [m for m in range(3, 13) if series[m] >= onset_mm]
    three = [(sum(series[(m + k - 1) % 12 + 1] for k in range(3)), m) for m in range(1, 11)]
    wet3, dry3 = max(three), min(three)
    dip = (series[6] + series[9]) / 2 - (series[7] + series[8]) / 2
    return {"total_mm": sum(vals), "onset_month": rainy[0] if rainy else None,
            "end_month": rainy[-1] if rainy else None, "wettest_3m_start": wet3[1], "wettest_3m_mm": wet3[0],
            "driest_3m_start": dry3[1], "driest_3m_mm": dry3[0], "canicula_dip_mm": dip}


def _csv(path, header, rows):
    with Path(path).open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return Path(path)


def run(cfg, area, bottom, crs, out, reader=None):
    from rasterio.warp import transform_bounds
    reader = reader or http_reader
    o, out, uid = options(cfg), Path(out), cfg["valley_uid"]
    valley = unary_union(bottom["polygons"])
    bounds_ll = transform_bounds(crs, "EPSG:4326", *valley.bounds, densify_pts=21)
    cache = resolve(cfg, o["cache_dir"]) / cfg["area_id"]
    cache.mkdir(parents=True, exist_ok=True)
    y0, y1 = (int(v) for v in o["years"])
    today = date.today()
    nod = float(o["nodata"])
    monthly, unavailable, weights, sources = {}, [], None, []
    print(f"      rainfall: {o['dataset']}, {y0}-{y1}; cache {cache}", flush=True)
    for year in range(y0, y1 + 1):
        got = 0
        for month in range(1, 13):
            if date(year, month, 1) >= date(today.year, today.month, 1):
                continue
            try:
                arr, aff, scrs, url, how = cached_month(cfg, o, year, month, bounds_ll, cache, reader)
            except NotPublished:
                unavailable.append(f"{year}-{month:02d}")
                continue
            if weights is None or weights.shape != arr.shape:
                weights = pixel_weights(aff, arr.shape, scrs, valley, crs)
            ok = (arr != nod) & np.isfinite(arr) & (arr >= 0)
            w = weights * ok
            monthly[(year, month)] = (float((arr * w).sum() / w.sum()) if w.sum() else None,
                                      float(w.sum() / weights.sum()) if weights.sum() else 0.0)
            sources.append({"year": year, "month": month, "url": url, "how": how})
            got += 1
        print(f"      rainfall: {year}: {got} months", flush=True)
    rows = [[uid, y, m, v, vf] for (y, m), (v, vf) in sorted(monthly.items())]
    paths = [_csv(out / "rainfall_monthly_valley.csv", ["valley_uid", "year", "month", "rain_mm", "valid_fraction"],
                  rows)]
    b0, b1 = (int(v) for v in o["baseline"])
    normals = {}
    for m in range(1, 13):
        v = [monthly[(y, m)][0] for y in range(b0, b1 + 1) if (y, m) in monthly and monthly[(y, m)][0] is not None]
        normals[m] = (float(np.mean(v)), float(np.percentile(v, 10)), float(np.percentile(v, 90)), len(v)) if v else None
    paths.append(_csv(out / "rainfall_normals.csv", ["valley_uid", "month", "mean_mm", "p10_mm", "p90_mm", "years", "baseline"],
                      [[uid, m, *(normals[m] or ("", "", "", 0)), f"{b0}-{b1}"] for m in range(1, 13)]))
    cal = {}
    for y in range(y0, y1 + 1):
        st = calendar_stats({m: monthly[(y, m)][0] for m in range(1, 13) if (y, m) in monthly}, float(o["onset_mm"]))
        if st:
            cal[y] = st
    ntot = sum(n[0] for n in normals.values() if n) if all(normals.values()) else None
    paths.append(_csv(out / "rainfall_calendar.csv",
                      ["valley_uid", "year", "total_mm", "total_vs_normal_pct", "onset_month", "end_month",
                       "wettest_3m_start", "wettest_3m_mm", "driest_3m_start", "driest_3m_mm", "canicula_dip_mm"],
                      [[uid, y, s["total_mm"], 100 * (s["total_mm"] / ntot - 1) if ntot else "", s["onset_month"],
                        s["end_month"], s["wettest_3m_start"], s["wettest_3m_mm"], s["driest_3m_start"],
                        s["driest_3m_mm"], s["canicula_dip_mm"]] for y, s in sorted(cal.items())]))
    from common.events import parse as parse_events, as_records
    meta = {"events": as_records(parse_events(cfg)), "dataset": o["dataset"], "doi": o["doi"], "license": o["license"], "url_template": o["url_template"],
            "years": [y0, y1], "baseline": [b0, b1], "onset_mm": o["onset_mm"], "nodata": nod,
            "cache_dir": str(cache), "months_read": len(monthly), "months_unavailable": unavailable,
            "valley_pixels": int((weights > 0).sum()) if weights is not None else 0,
            "method": "overlap-area-weighted mean of 0.05 deg pixels touching the valley floor; "
                      "onset/end = first/last month from March with >= onset_mm; canícula dip = mean(Jun, Sep) - mean(Jul, Aug)",
            "sources": sources}
    p = out / "rainfall_metadata.json"
    p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    paths.append(p)
    if cfg.get("render", {}).get("posters", {}).get("rainfall", {}).get("enabled", True) and cal:
        from rain.rain_poster import render
        paths.extend(render(cfg, area, monthly, normals, cal, meta, out / f"rainfall_{cfg['area_id']}"))
    return paths, {"months_read": len(monthly), "months_unavailable": len(unavailable), "years_complete": len(cal)}
