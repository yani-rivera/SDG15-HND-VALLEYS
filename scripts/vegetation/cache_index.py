"""The index of the satellite composite cache (v0.14.3): data/raw/vegetation/<AREA>/composites_index.csv

The cache, not the run folders, knows which composites exist. The index is rebuilt from the .json written
next to every composite (its request, the floor it was made for, scenes, failures, date), so it can always be
regenerated: by each vegetation run, or by hand with `python scripts/index_composites.py --area JCAT`.

One row per composite:
  file            composite file name (its .json has the same name)
  sensor, year    sentinel2 | landsat; the year
  period, kind    dry / wet (kind season) or m01..m12 (kind month)
  months          months covered, e.g. 2;3;4
  floor_id        8 characters identifying the valley floor the composite was made for (from its bounds)
  floor_bounds    that floor's bounds, UTM metres (west;south;east;north)
  params_hash     the full request's code (sensor, window, dates, cloud limit, floor, clear-pixel rule)
  scenes_found, scenes_used, scenes_failed
  created_utc     date the composite was made
  period_end      last day of its period
  complete        yes if made after its period ended, no if made before (it is rebuilt once the period ends)
  current         yes for the newest composite of each sensor/year/period/floor; no for an older one kept in
                  the cache (e.g. made before the month ended). Releases take current rows only.
  size_mb
"""
import csv
import hashlib
import json
import os
from pathlib import Path

INDEX = "composites_index.csv"
COLUMNS = ["file", "sensor", "year", "period", "kind", "months", "floor_id", "floor_bounds", "params_hash",
           "scenes_found", "scenes_used", "scenes_failed", "created_utc", "period_end", "complete", "current",
           "size_mb"]


def floor_id(bounds):
    """Short stable code for a floor from its bounds (the rounded values stored in each composite's request)."""
    if not bounds:
        return ""
    key = ";".join(f"{float(v):.1f}" for v in bounds)
    return hashlib.sha256(key.encode()).hexdigest()[:8]


def floor_id_of_gpkg(path):
    """floor_id of the valley floor in a run's GeoPackage (as the vegetation code rounds it)."""
    from shapely.ops import unary_union
    from valley.valley_io import read_valley
    bottom, _ = read_valley(path)
    return floor_id([round(v, 1) for v in unary_union(bottom["polygons"]).bounds])


def _period_end(rec):
    try:
        return str(rec.get("params", {}).get("dates", ["", ""])[1] or rec.get("search", {}).get("datetime", "/").split("/")[1])
    except (IndexError, AttributeError):
        return ""


def rows(cache):
    """Index rows for every composite with a .json in this cache folder."""
    cache = Path(cache)
    out = []
    for side in sorted(cache.glob("*.json")):
        tif = side.with_suffix(".tif")
        if not tif.is_file():
            continue
        try:
            rec = json.loads(side.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        params = rec.get("params") or {}
        season = str(rec.get("season", ""))
        kind = "month" if len(season) == 3 and season[0] == "m" and season[1:].isdigit() else "season"
        valley = params.get("valley")
        search = rec.get("search") or {}
        end = _period_end(rec)
        made = str(rec.get("created_utc", ""))[:10]
        out.append({
            "file": tif.name, "sensor": rec.get("sensor", ""), "year": rec.get("year", ""), "period": season,
            "kind": kind, "months": ";".join(str(m) for m in rec.get("months") or []),
            "floor_id": floor_id(valley), "floor_bounds": ";".join(f"{float(v):.1f}" for v in valley) if valley else "",
            "params_hash": rec.get("params_hash", ""), "scenes_found": search.get("items_found", ""),
            "scenes_used": len(search.get("items_used") or []), "scenes_failed": len(rec.get("failures") or []),
            "created_utc": made, "period_end": end,
            "complete": "" if not (made and end) else ("yes" if made > end else "no"),
            "current": "", "size_mb": round(tif.stat().st_size / 1e6, 2)})
    newest = {}
    for r in out:                       # the newest composite per sensor / year / period / floor is current
        k = (r["sensor"], str(r["year"]), r["period"], r["floor_id"])
        if k not in newest or (r["created_utc"], r["file"]) > (newest[k]["created_utc"], newest[k]["file"]):
            newest[k] = r
    for r in out:
        r["current"] = "yes" if newest[(r["sensor"], str(r["year"]), r["period"], r["floor_id"])] is r else "no"
    return out


def write(cache):
    """Rebuild <cache>/composites_index.csv (utf-8-sig); returns its path and rows."""
    cache = Path(cache)
    data = rows(cache)
    path = cache / INDEX
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(data)
    os.replace(tmp, path)
    return path, data


def read(cache):
    path = Path(cache) / INDEX
    if not path.is_file():
        return write(cache)[1]
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def select(data, sensor=None, kind=None, years=None, floor=None, current_only=True):
    """Index rows matching the filters. years: [first, last] or an explicit list (as in vegetation.years)."""
    ys = None
    if years:
        ys = set(range(int(years[0]), int(years[1]) + 1)) if len(years) == 2 else {int(y) for y in years}
    out = []
    for r in data:
        if current_only and r.get("current") != "yes":
            continue
        if sensor and r["sensor"] != sensor:
            continue
        if kind and r["kind"] != kind:
            continue
        if ys is not None and int(r["year"]) not in ys:
            continue
        if floor and r["floor_id"] != floor:
            continue
        out.append(r)
    return out


def summary(data):
    """Lines: one per floor, then per sensor and kind, with years and counts."""
    lines = []
    for fid in sorted({r["floor_id"] for r in data}):
        fr = [r for r in data if r["floor_id"] == fid]
        lines.append(f"floor {fid or '(unknown)'}  bounds {fr[0]['floor_bounds'] or '?'}  "
                     f"{len(fr)} composites, {sum(float(r['size_mb']) for r in fr) / 1000:.2f} GB")
        for sensor in sorted({r["sensor"] for r in fr}):
            for kind in ("season", "month"):
                kr = [r for r in fr if r["sensor"] == sensor and r["kind"] == kind]
                if not kr:
                    continue
                ys = sorted({int(r["year"]) for r in kr})
                cur = [r for r in kr if r["current"] == "yes"]
                old = len(kr) - len(cur)
                inc = sum(1 for r in cur if r["complete"] == "no")
                lines.append(f"    {sensor:<9} {kind:<6} {ys[0]}-{ys[-1]}  {len(cur)} current"
                             + (f", {old} older copies" if old else "")
                             + (f", {inc} made before their period ended" if inc else "")
                             + f", {sum(float(r['size_mb']) for r in cur) / 1000:.2f} GB")
    return lines

