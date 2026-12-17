"""Yearly vegetation indicators for the valley floor (optional workflow `vegetation_indicators`).

For each sensor (parallel series, never merged), year and season: a median
composite of NDVI and NDMI over clear observations, then statistics for the
valley floor and each hexagon, plus the NDVI seasonal swing (rainy minus dry).
Imagery: Planetary Computer STAC (no account). Every composite records the
STAC query and the exact scene IDs used.
"""
import csv
import json
from datetime import date
from pathlib import Path

import numpy as np
from rasterio.warp import transform_bounds
from shapely.ops import unary_union

from tanaka_pipeline.config import resolve
from vegetation import veg_composite as vc
from vegetation.veg_sources import sensor_config, search as stac_search, STAC_URL
from vegetation.veg_stats import summarize, hex_masks

DEFAULT_SEASONS = {"dry": {"months": [2, 3, 4]}, "wet": {"months": [9, 10, 11]}}


def _opt(cfg):
    return cfg.get("vegetation") or {}


def source_notes(opt):
    """{(sensor, year, season): note} from vegetation.source_notes; '*' matches any value."""
    out = []
    for n in opt.get("source_notes") or []:
        if not str(n.get("note", "")).strip():
            raise ValueError("vegetation.source_notes: every entry needs a note")
        out.append((str(n.get("sensor", "*")), str(n.get("year", "*")), str(n.get("season", "*")), str(n["note"]),
                    str(n.get("source", ""))))
    return out


def note_for(notes, sensor, year, season):
    hits = [t for s, y, se, t, _ in notes if s in ("*", sensor) and y in ("*", str(year)) and se in ("*", season)]
    return " | ".join(hits)


def year_list(opt):
    """vegetation.years: [first, last] is a range; three or more values (or a single year) are the
    exact years to run, e.g. [2019, 2020, 2026] (v0.12.12)."""
    y = opt.get("years", [2014, date.today().year])
    if isinstance(y, (int, str)):
        y = [y]
    try:
        y = [int(v) for v in y]
    except (TypeError, ValueError):
        raise ValueError(f"vegetation.years: use [first, last] or a list of years, not {y!r}")
    if not y:
        raise ValueError("vegetation.years is empty")
    if len(y) == 2:
        if y[1] < y[0]:
            raise ValueError("vegetation.years [first, last]: last is before first")
        return list(range(y[0], y[1] + 1))
    return sorted(set(y))


def _season_end(year, months):
    import calendar
    return date(year, months[-1], calendar.monthrange(year, months[-1])[1])


def configure(cfg):
    w = cfg.get("workflow", {})
    if not w.get("vegetation_indicators", False):
        return False
    if not w.get("valley_delineation", False):
        raise ValueError("vegetation_indicators requires workflow.valley_delineation")
    opt = _opt(cfg)
    series = opt.get("series", ["sentinel2", "landsat"])
    if not series:
        raise ValueError("vegetation.series is empty")
    for s in series:
        sensor_config(cfg, s)
    year_list(opt)
    if str(opt.get("incomplete_seasons", "flag")) not in ("flag", "skip"):
        raise ValueError("vegetation.incomplete_seasons: use flag or skip")
    for pair in opt.get("change_maps") or []:
        if len(pair) != 2:
            raise ValueError("vegetation.change_maps: each entry is [earlier_season, later_season]")
    seasons = opt.get("seasons", DEFAULT_SEASONS)
    for pair in opt.get("change_maps") or []:
        for name in pair:
            if name not in seasons:
                raise ValueError(f"vegetation.change_maps: season {name!r} is not in vegetation.seasons")
    for name, s in seasons.items():
        m = [int(v) for v in s["months"]]
        if not m or m != sorted(m) or m[0] < 1 or m[-1] > 12:
            raise ValueError(f"vegetation.seasons.{name}: months must be ascending within one year (1-12)")
    monthly = all(len(v["months"]) == 1 for v in seasons.values())
    if not monthly and ("dry" not in seasons or "wet" not in seasons):
        print("      note: seasonal swing needs seasons named 'dry' and 'wet'")
    cfg["valley_bottom"]["hexagons"]["enabled"] = True
    return True


def _season_dates(year, months):
    import calendar
    last = calendar.monthrange(year, months[-1])[1]
    return f"{year}-{months[0]:02d}-01", f"{year}-{months[-1]:02d}-{last:02d}"


def _csv(path, header, rows):
    with Path(path).open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return Path(path)


def build_composite(cfg, sensor, year, season, months, grid, crs, need, valley, search_fn, cache):
    opt = _opt(cfg)
    transform, w, h = grid
    bbox_ll = transform_bounds(crs, "EPSG:4326", transform.c, transform.f - h * transform.a,
                               transform.c + w * transform.a, transform.f, densify_pts=21)
    start, end = _season_dates(year, months)
    params = {"collection": sensor["collection"], "assets": sensor["assets"], "res": sensor["res_m"],
              "bbox": [round(v, 6) for v in bbox_ll], "dates": [start, end],
              "max_cloud": opt.get("max_cloud", 40), "max_items": opt.get("max_items", 25),
              "buffer_m": opt.get("buffer_m", 300), "valley": [round(v, 1) for v in valley.bounds],
              "clear": sensor.get("clear_scl") or sensor.get("qa_bits")}
    ph = vc.params_hash(params)
    # v0.12.7: new composites are named with their settings hash, so different valley floors or settings
    # never overwrite each other. Older files without the hash in the name are still reused if they match.
    path = cache / f"{sensor['name']}_{year}_{season}_{ph[:8]}.tif"
    legacy = cache / f"{sensor['name']}_{year}_{season}.tif"
    reuse = cfg.get("execution", {}).get("reuse_cached_data", True)
    for cand in (path, legacy):
        cside = cand.with_suffix(".json")
        if reuse and cand.is_file() and cside.is_file():
            rec = json.loads(cside.read_text(encoding="utf-8"))
            made = str(rec.get("created_utc", ""))[:10]
            if rec.get("params_hash") == ph and made and made <= end and date.today().isoformat() > end:
                print(f"      vegetation: {sensor['name']} {year} {season}: cached composite was made before the "
                      f"season ended ({made}); rebuilding with the full season", flush=True)
                continue
            if rec.get("params_hash") == ph:
                print(f"      vegetation: {sensor['name']} {year} {season}: cached ({cand.name})", flush=True)
                ndvi, ndmi, count = vc.read(cand)
                return ndvi, ndmi, count, rec, cand
    side = path.with_suffix(".json")
    print(f"      vegetation: {sensor['name']} {year} {season}: searching {start}..{end}", flush=True)
    scenes, record = search_fn(sensor, bbox_ll, start, end, params["max_cloud"], params["max_items"],
                               opt.get("stac_url", STAC_URL))
    failures = []
    cache.mkdir(parents=True, exist_ok=True)
    print(f"      vegetation: {sensor['name']} {year} {season}: {len(scenes)} scenes "
          f"(of {record.get('items_found', '?')} found), downloading valley window", flush=True)
    if scenes:
        ndvi, ndmi, count, failed = vc.composite(scenes, crs, transform, w, h, need,
                                                 int(opt.get("block_px", 512)), failures, workdir=cache,
                                                 label=f"{sensor['name']} {year} {season}",
                                                 workers=int(opt.get("workers", 4)))
    else:
        ndvi = np.full((h, w), np.nan, "float32"); ndmi = ndvi.copy(); count = np.zeros((h, w), "int16")
    rec = {"params_hash": ph, "params": params, "search": record, "failures": failures,
           "created_utc": date.today().isoformat(), "sensor": sensor["name"], "year": year, "season": season,
           "months": months}
    print(f"      vegetation: {sensor['name']} {year} {season}: done"
          + (f", {len(failures)} scenes failed (see {side.name})" if failures else ""), flush=True)
    vc.write(path, ndvi, ndmi, count, crs, transform, {"params_hash": ph, "sensor": sensor["name"],
                                                       "year": year, "season": season})
    side.write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return ndvi, ndmi, count, rec, path


def run(cfg, area, bottom, crs, out, search_fn=None):
    search_fn = search_fn or stac_search
    opt, out, uid = _opt(cfg), Path(out), cfg["valley_uid"]
    valley = unary_union(bottom["polygons"])
    # v0.12.9: composites made for another floor (e.g. an earlier delineation) can be reused without download;
    # the grid and cache keys follow that floor, every statistic uses the current floor.
    source_valley, source_info = valley, None
    if opt.get("composites_from"):
        from valley.valley_io import read_valley
        from tanaka_pipeline.provenance import file_sha256
        src_path = resolve(cfg, opt["composites_from"])
        src_bottom, src_crs = read_valley(src_path)
        from rasterio.crs import CRS
        if CRS.from_user_input(src_crs) != CRS.from_user_input(crs):
            raise ValueError(f"composites_from floor is in {src_crs}, current floor in {crs}")
        source_valley = unary_union(src_bottom["polygons"])
        source_info = {"gpkg": str(opt["composites_from"]), "sha256": file_sha256(src_path),
                       "source_floor_km2": source_valley.area / 1e6, "current_floor_km2": valley.area / 1e6}

        def search_fn(*a, **k):                        # never download in this mode
            raise RuntimeError("composite not in cache for the composites_from floor; "
                               "run without composites_from (or on that floor) to download it")
    seasons = opt.get("seasons", DEFAULT_SEASONS)
    years = year_list(opt)
    y0, y1 = years[0], years[-1]
    incomplete_mode = str(opt.get("incomplete_seasons", "flag"))
    pairs = [tuple(p) for p in (opt.get("change_maps") or [])]
    keep = {"dry", "wet"} | {n for p in pairs for n in p}          # seasons held in memory for swing/change
    change_rows, change_paths = [], []
    min_valid = float(opt.get("min_valid_fraction", 0.6))
    notes = source_notes(opt)
    from common.events import parse as parse_events, as_records
    events = parse_events(cfg)
    cache = resolve(cfg, opt.get("cache_dir", "data/raw/vegetation")) / cfg["area_id"]
    vrows, hrows, records, paths, skipped = [], [], [], [], []
    ytxt = f"{y0}-{y1}" if years == list(range(y0, y1 + 1)) else ", ".join(map(str, years))
    print(f"      vegetation: {', '.join(opt.get('series', ['sentinel2', 'landsat']))}, {ytxt}, "
          f"seasons {', '.join(seasons)}; cache {cache}", flush=True)
    for sname in opt.get("series", ["sentinel2", "landsat"]):
        sensor = sensor_config(cfg, sname)
        res = float(sensor["res_m"])
        grid = vc.target_grid(source_valley, res, float(opt.get("buffer_m", 300)))
        transform, w, h = grid
        need = vc.floor_mask(source_valley, transform, w, h, float(opt.get("buffer_m", 300)))
        floor = vc.floor_mask(valley, transform, w, h)
        if source_info is not None:
            inside = valley.difference(source_valley.buffer(float(opt.get("buffer_m", 300)))).area
            cov = float((floor & need).sum() / floor.sum()) if floor.sum() else 0.0
            source_info.setdefault("coverage", {})[sname] = {"pixels_covered": cov,
                                                             "floor_km2_outside_composites": inside / 1e6}
            print(f"      vegetation: {sname}: current floor covered by reused composites: {100 * cov:.2f}%",
                  flush=True)
            floor = floor & need
        hexes = list(hex_masks(bottom.get("cells", []), transform, (h, w), floor))
        for year in years:
            if year < int(sensor["first_year"]):
                skipped.append(f"{sname} {year}: before sensor archive")
                continue
            per_season = {}
            for season, s in seasons.items():
                months = [int(m) for m in s["months"]]
                if date(year, months[0], 1) > date.today():
                    skipped.append(f"{sname} {year} {season}: season not started")
                    continue
                incomplete = _season_end(year, months) >= date.today()
                if incomplete and incomplete_mode == "skip":
                    skipped.append(f"{sname} {year} {season}: season not finished")
                    continue
                try:
                    ndvi, ndmi, count, rec, cpath = build_composite(cfg, sensor, year, season, months, grid, crs,
                                                                    need, source_valley, search_fn, cache)
                except RuntimeError as e:
                    if source_info is None:
                        raise
                    skipped.append(f"{sname} {year} {season}: not cached for the composites_from floor")
                    print(f"      vegetation: {sname} {year} {season}: not cached for the reused floor, skipped",
                          flush=True)
                    continue
                if season in keep:
                    per_season[season] = ndvi
                n_used = len(rec["search"].get("items_used", []))
                records.append({"sensor": sname, "year": year, "season": season, "composite": str(cpath),
                                "scenes_used": n_used, "scenes_failed": len(rec.get("failures", [])),
                                "search": rec["search"]})
                obs = count[floor]
                note = note_for(notes, sname, year, season)
                for index, arr in (("ndvi", ndvi), ("ndmi", ndmi)):
                    st = summarize(arr, floor)
                    flag = ";".join(f for f in ("low_coverage" if (st["valid_fraction"] or 0) < min_valid else "",
                                                "source_note" if note else "",
                                                "incomplete" if incomplete else "") if f)
                    vrows.append([uid, sname, year, season, index, st["median"], st["mean"], st["p10"], st["p90"],
                                  st["valid_pixels"], st["valid_fraction"], float(np.median(obs)) if obs.size else 0,
                                  n_used, flag, note])
                for huid, sl, m in hexes:
                    st = summarize(ndvi[sl], m)
                    hrows.append([uid, huid, sname, year, season, "ndvi", st["median"], st["valid_fraction"]])
            for a, b in pairs:
                if a in per_season and b in per_season:
                    from vegetation import veg_change
                    row, cp = veg_change.write_one(out, cfg["area_id"], sname, year, a, b, per_season[a],
                                                   per_season[b], floor, crs, transform, uid,
                                                   float(opt.get("change_threshold", 0.1)))
                    change_rows.append(row)
                    change_paths.append((sname, year, a, b, cp))
            if "dry" in per_season and "wet" in per_season:
                amp = per_season["wet"] - per_season["dry"]
                st = summarize(amp, floor)
                flag = "low_coverage" if (st["valid_fraction"] or 0) < min_valid else ""
                note = note_for(notes, sname, year, "wet") or note_for(notes, sname, year, "dry")
                if note:
                    flag = ";".join(f for f in (flag, "source_note") if f)
                vrows.append([uid, sname, year, "wet-dry", "ndvi_swing", st["median"], st["mean"], st["p10"],
                              st["p90"], st["valid_pixels"], st["valid_fraction"], "", "", flag, note])
                for huid, sl, m in hexes:
                    st = summarize(amp[sl], m)
                    hrows.append([uid, huid, sname, year, "wet-dry", "ndvi_swing", st["median"], st["valid_fraction"]])
    paths.append(_csv(out / "vegetation_indicators_valley.csv",
                      ["valley_uid", "sensor", "year", "season", "index", "median", "mean", "p10", "p90",
                       "valid_pixels", "valid_fraction", "median_clear_obs", "scenes_used", "flags", "source_note"],
                      vrows))
    if hrows:
        paths.append(_csv(out / "vegetation_indicators_hex.csv",
                          ["valley_uid", "hex_uid", "sensor", "year", "season", "index", "median",
                           "valid_fraction"], hrows))
    if change_rows:
        from vegetation import veg_change
        paths.append(_csv(out / "vegetation_change_valley.csv", veg_change.HEADER, change_rows))
        paths.extend(c[-1] for c in change_paths)
    meta = {"series": opt.get("series", ["sentinel2", "landsat"]), "years": [y0, y1], "year_list": years,
            "seasons": seasons, "incomplete_seasons": incomplete_mode, "change_maps": [list(p) for p in pairs],
            "min_valid_fraction": min_valid, "cache_dir": str(cache), "skipped": skipped, "composites": records,
            "source_notes": [{"sensor": a, "year": b, "season": c, "note": d, "source": e} for a, b, c, d, e in notes],
            "events": as_records(events),
            "composites_from": source_info,
            "method": {"composite": "per-pixel median over clear observations; NDVI=(NIR-red)/(NIR+red), "
                                    "NDMI=(NIR-SWIR1)/(NIR+SWIR1)",
                       "series": "sensors are separate series; never spliced into one line",
                       "zones": "valley floor (selected polygons) and hexagons; composites computed on the floor "
                                "plus buffer_m"}}
    p = out / "vegetation_metadata.json"
    p.write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    paths.append(p)
    if cfg.get("render", {}).get("posters", {}).get("vegetation", {}).get("enabled", True) and vrows:
        from vegetation.veg_poster import render
        paths.extend(render(cfg, area, vrows, meta, out / f"vegetation_{cfg['area_id']}"))
        from vegetation.veg_calendar import render as render_calendar, is_monthly as cal_ok
        if cal_ok(meta):
            paths.extend(render_calendar(cfg, area, vrows, meta, out / f"vegetation_calendar_{cfg['area_id']}"))
        if change_paths:
            from vegetation import veg_change
            paths.extend(veg_change.render(cfg, area, change_rows, change_paths, valley, crs,
                                           out / f"vegetation_change_{cfg['area_id']}"))
    summary = {"composites": len(records), "skipped": len(skipped),
               "low_coverage_rows": sum(1 for r in vrows if "low_coverage" in r[-2]),
               "incomplete_rows": sum(1 for r in vrows if "incomplete" in r[-2]),
               "change_maps": len(change_paths),
               "source_notes": len(notes)}
    if cache.is_dir():                                   # v0.14.3: the cache keeps its own index
        from vegetation import cache_index
        idx, rows = cache_index.write(cache)
        summary["cache_index"] = str(idx)
        print(f"      vegetation: cache index updated ({len(rows)} composites, {idx.name})", flush=True)
    return paths, summary
