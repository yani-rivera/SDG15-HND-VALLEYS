"""Harmonized ICF land-cover comparison (optional workflow `land_use_change`).

Native ICF classes from each year are mapped to common groups with the
catalogue crosswalk (catalogs/land_use/classification_crosswalk.csv), then
compared on the shared 10 m valley grid written by land_use.py:

* group areas per year (valley) and group shares per hexagon with first-to-last change
* transition matrices between consecutive years and first-to-last
* a key-transition raster (stable / selected transitions / other change)
* flags: connected patches of selected transitions larger than a threshold,
  with coordinates, to be checked against imagery before being trusted

An optional minimum mapping unit (sieve) is applied equally to every year, so
pixel speckle in one product is not counted as change. The crosswalk is a draft;
its status is recorded in every output.
"""
import csv
import json
import math
from pathlib import Path

import numpy as np
import rasterio as rio
from rasterio.features import geometry_mask, sieve
from rasterio.windows import from_bounds

from tanaka_pipeline.config import resolve

DEFAULT_COLORS = {"FOR": "#2F6B3A", "AGR_PAS": "#E8D96A", "SHR": "#A9B98F", "SAV": "#EFE6C6",
                  "WAT": "#3A78B5", "SET": "#A3201A", "SAN": "#E9D8B4", "BAR": "#9A948A",
                  "WET": "#5FB3A8", "AQU": "#26407A", "OTHER": "#B08BB0"}
DEFAULT_HIGHLIGHT = [["AGR_PAS", "FOR"], ["FOR", "AGR_PAS"], ["AGR_PAS", "SHR"], ["SHR", "AGR_PAS"],
                     ["*", "SET"], ["*", "WAT"]]


# ------------------------------------------------------------------ catalogues
def _rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def catalogue_dir(cfg):
    return resolve(cfg, cfg.get("land_use_change", {}).get("catalogue_dir", "catalogs/land_use"))


def load_catalogues(cfg, years):
    d = catalogue_dir(cfg)
    groups = [r["group_id"] for r in _rows(d / "harmonized_classes.csv")]
    labels = {r["group_id"]: r["label_en"] for r in _rows(d / "harmonized_classes.csv")}
    if len(groups) > 254:
        raise ValueError("Too many harmonized groups")
    cw, status = {}, set()
    for r in _rows(d / "classification_crosswalk.csv"):
        cw.setdefault(int(r["year"]), {})[int(r["code"])] = r["group_id"]
        status.add(r.get("status", ""))
    for y in years:
        codes = {int(r["code"]) for r in _rows(d / f"icf_{y}_classes.csv")}
        missing = sorted(codes - set(cw.get(y, {})))
        if missing:
            raise ValueError(f"Crosswalk has no group for ICF {y} codes {missing}")
        unknown = sorted(set(cw[y].values()) - set(groups))
        if unknown:
            raise ValueError(f"Crosswalk groups not in harmonized_classes.csv: {unknown}")
    return {"groups": groups, "labels": labels, "crosswalk": cw, "status": sorted(status), "dir": d}


def configure(cfg):
    w = cfg.get("workflow", {})
    if not w.get("land_use_change", False):
        return False
    if not w.get("land_use_icf", False):
        raise ValueError("land_use_change requires workflow.land_use_icf")
    years = sorted(int(y) for y in (cfg.get("land_use", {}).get("sources") or {}))
    if len(years) < 2:
        raise ValueError("land_use_change needs at least two land_use.sources years")
    opt = cfg.setdefault("land_use_change", {})
    mmu = opt.get("mmu_ha")
    if mmu is not None and (not math.isfinite(float(mmu)) or float(mmu) < 0):
        raise ValueError("land_use_change.mmu_ha must be >= 0 or null")
    cat = load_catalogues(cfg, years)
    for pair in opt.get("highlight", DEFAULT_HIGHLIGHT):
        for g in pair:
            if g != "*" and g not in cat["groups"]:
                raise ValueError(f"land_use_change.highlight: unknown group {g}")
    for k in opt.get("known_changes") or []:
        missing = [f for f in ("id", "name", "cause", "transition", "date", "source", "lon", "lat", "radius_km")
                   if k.get(f) in (None, "")]
        if missing:
            raise ValueError(f"known_changes {k.get('id', '?')}: missing {', '.join(missing)}")
        for g in k["transition"]:
            if g != "*" and g not in cat["groups"]:
                raise ValueError(f"known_changes {k['id']}: unknown group {g}")
    return True


def known_change_mask(kc, first, last, groups, res, aff, crs):
    """Connected patches of kc's transition that lie within radius_km of its point and are >= min_ha."""
    from scipy import ndimage
    from pyproj import Transformer
    a, b = kc["transition"]
    fa = np.isin(first, [i + 1 for i, g in enumerate(groups) if _match(a, g)])
    lb = np.isin(last, [i + 1 for i, g in enumerate(groups) if _match(b, g)])
    m = (first > 0) & (last > 0) & (first != last) & fa & lb
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    if not n:
        return np.zeros_like(m)
    x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(float(kc["lon"]), float(kc["lat"]))
    inv = ~aff
    col, row = inv * (x, y)
    rr, cc = np.ogrid[:m.shape[0], :m.shape[1]]
    near = (rr - row) ** 2 + (cc - col) ** 2 <= (float(kc["radius_km"]) * 1000 / res) ** 2
    sizes = np.bincount(lab.ravel())
    keep = set(np.unique(lab[near & m])) - {0}
    min_px = float(kc.get("min_ha", 10)) * 1e4 / res ** 2
    keep = [k for k in keep if sizes[k] >= min_px]
    return np.isin(lab, keep)


# ------------------------------------------------------------------- rasters
def to_groups(arr, year_map, gindex):
    lut = np.zeros(256, dtype="uint8")
    for code, g in year_map.items():
        lut[code] = gindex[g]
    return lut[arr]


def apply_mmu(g, mmu_ha, res):
    """Sieve patches smaller than the minimum mapping unit into their neighbours (8-connected)."""
    if not mmu_ha:
        return g, 0
    px = int(round(float(mmu_ha) * 1e4 / res ** 2))
    if px < 2:
        return g, px
    out = sieve(g, size=px, connectivity=8, mask=g > 0)
    out[g == 0] = 0
    return out, px


def read_year(path):
    with rio.open(path) as src:
        return src.read(1), src.transform, src.crs, src.res[0]


def _match(pattern, gid):
    return pattern == "*" or pattern == gid


def key_raster(first, last, groups, highlight):
    """0 NoData, 1 stable, 2.. highlighted transitions in order, last code other change."""
    out = np.zeros(first.shape, dtype="uint8")
    valid = (first > 0) & (last > 0)
    out[valid & (first == last)] = 1
    changed = valid & (first != last)
    taken = np.zeros_like(changed)
    for i, (a, b) in enumerate(highlight):
        fa = np.isin(first, [k + 1 for k, g in enumerate(groups) if _match(a, g)])
        lb = np.isin(last, [k + 1 for k, g in enumerate(groups) if _match(b, g)])
        m = changed & fa & lb & ~taken
        out[m] = i + 2
        taken |= m
    out[changed & ~taken] = len(highlight) + 2
    return out


# ---------------------------------------------------------------- statistics
def transitions(a, b, n, res):
    m = (a > 0) & (b > 0)
    counts = np.bincount(a[m].astype(np.int64) * (n + 1) + b[m], minlength=(n + 1) ** 2).reshape(n + 1, n + 1)
    return counts, res ** 2


def patch_flags(key, highlight, min_ha, res, aff, crs, year_a, year_b):
    from scipy import ndimage
    from pyproj import Transformer
    to_ll = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform
    min_px = max(1, int(math.ceil(float(min_ha) * 1e4 / res ** 2)))
    rows = []
    for i, (a, b) in enumerate(highlight):
        lab, n = ndimage.label(key == i + 2, structure=np.ones((3, 3)))
        if not n:
            continue
        sizes = np.bincount(lab.ravel())
        big = [k for k in range(1, n + 1) if sizes[k] >= min_px]
        if not big:
            continue
        centres = ndimage.center_of_mass(np.ones_like(lab), lab, big)
        for k, (r, c) in zip(big, centres):
            x, y = aff * (c + .5, r + .5)
            lon, lat = to_ll(x, y)
            rows.append([f"{a}->{b}", year_a, year_b, sizes[k] * res ** 2 / 1e4, x, y, lon, lat, "pending"])
    rows.sort(key=lambda r: -r[3])
    return rows


def hex_shares(cells, rasters, aff, shape, n):
    """Yield (hex_uid, {year: counts per group index}) for each hexagon."""
    h, w = shape
    for p, a in cells:
        win = from_bounds(*p.bounds, transform=aff)
        c0, r0 = max(0, math.floor(win.col_off)), max(0, math.floor(win.row_off))
        c1, r1 = min(w, math.ceil(win.col_off + win.width)), min(h, math.ceil(win.row_off + win.height))
        if c1 <= c0 or r1 <= r0:
            continue
        sl = np.s_[r0:r1, c0:c1]
        m = geometry_mask([p], out_shape=(r1 - r0, c1 - c0), transform=aff * rio.Affine.translation(c0, r0),
                          invert=True)
        yield a["hex_uid"], {y: np.bincount(g[sl][m & (g[sl] > 0)], minlength=n + 1) for y, g in rasters.items()}


# --------------------------------------------------------------------- writing
def _csv(path, header, rows):
    with Path(path).open("w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(header)
        wr.writerows(rows)
    return Path(path)


def _hex_color(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def write_raster(path, arr, aff, crs, cmap, tags):
    with rio.open(path, "w", driver="GTiff", width=arr.shape[1], height=arr.shape[0], count=1, dtype="uint8",
                  crs=crs, transform=aff, nodata=0, compress="lzw") as dst:
        dst.write(arr, 1)
        dst.write_colormap(1, {0: (0, 0, 0, 0), **cmap})
        dst.update_tags(**tags)
    return Path(path)


def run(cfg, area, bottom, crs, labels, out):
    from tanaka_pipeline.provenance import file_sha256
    out, opt, uid = Path(out), cfg["land_use_change"], cfg["valley_uid"]
    years = sorted(int(y) for y in cfg["land_use"]["sources"])
    cat = load_catalogues(cfg, years)
    groups, n = cat["groups"], len(cat["groups"])
    gindex = {g: i + 1 for i, g in enumerate(groups)}
    colors = {**DEFAULT_COLORS, **(opt.get("group_colors") or {})}
    highlight = [tuple(p) for p in opt.get("highlight", DEFAULT_HIGHLIGHT)]
    paths, rasters, aff, res, mmu_px, raw_counts = [], {}, None, None, 0, {}
    for y in years:
        arr, a, c, r = read_year(out / f"land_use_{y}.tif")
        if aff is not None and (a != aff or arr.shape != shape):
            raise ValueError("ICF year rasters are not on the same grid; use one land_use.resolution_m")
        aff, res, shape = a, r, arr.shape
        raw = to_groups(arr, cat["crosswalk"][y], gindex)
        raw_counts[y] = np.bincount(raw[raw > 0], minlength=n + 1)
        g, mmu_px = apply_mmu(raw, opt.get("mmu_ha"), res)
        rasters[y] = g
        paths.append(write_raster(out / f"land_use_groups_{y}.tif", g, aff, crs,
                                  {gindex[k]: _hex_color(colors.get(k, "#999999")) for k in groups},
                                  {"groups": ";".join(f"{gindex[k]}={k}" for k in groups),
                                   "crosswalk_status": ";".join(cat["status"]), "mmu_ha": str(opt.get("mmu_ha"))}))
    px_m2 = res ** 2

    # group areas per year
    rows, area_tab = [], {}
    for y, g in rasters.items():
        cnt = np.bincount(g[g > 0], minlength=n + 1)
        valid = cnt.sum()
        area_tab[y] = {k: cnt[gindex[k]] * px_m2 / 1e6 for k in groups}
        rc = raw_counts[y]
        for k in groups:
            rows.append([uid, y, k, cat["labels"][k], int(cnt[gindex[k]]), cnt[gindex[k]] * px_m2 / 1e6,
                         100 * cnt[gindex[k]] / valid if valid else "",
                         rc[gindex[k]] * px_m2 / 1e6, 100 * rc[gindex[k]] / rc.sum() if rc.sum() else ""])
    paths.append(_csv(out / "land_use_groups.csv",
                      ["valley_uid", "year", "group_id", "label_en", "pixels", "area_km2", "pct_valid",
                       "area_km2_no_mmu", "pct_valid_no_mmu"], rows))

    # transitions
    pairs = list(zip(years[:-1], years[1:]))
    if (years[0], years[-1]) not in pairs:
        pairs.append((years[0], years[-1]))
    trans_summary = {}
    for a_y, b_y in pairs:
        counts, _ = transitions(rasters[a_y], rasters[b_y], n, res)
        rows = []
        for i, ga in enumerate(groups, 1):
            tot = counts[i].sum()
            for j, gb in enumerate(groups, 1):
                if counts[i, j]:
                    rows.append([uid, a_y, b_y, ga, gb, counts[i, j] * px_m2 / 1e6, 100 * counts[i, j] / tot])
        paths.append(_csv(out / f"land_use_transitions_{a_y}_{b_y}.csv",
                          ["valley_uid", "from_year", "to_year", "from_group", "to_group", "area_km2",
                           "pct_of_from_group"], rows))
        changed = counts.sum() - np.trace(counts)
        trans_summary[f"{a_y}-{b_y}"] = {"changed_km2": float(changed * px_m2 / 1e6),
                                         "changed_pct": float(100 * changed / counts.sum()) if counts.sum() else None}

    # key transitions first -> last, and patches to check
    first, last = rasters[years[0]], rasters[years[-1]]
    key = key_raster(first, last, groups, highlight)
    key_labels = ["stable"] + [f"{a}->{b}" for a, b in highlight] + ["other change"]
    key_colors = opt.get("key_colors") or ["#E7E1D3", "#2F6B3A", "#C9A227", "#8FA876", "#B5853B",
                                           "#C4473A", "#3A78B5", "#8A8178"]
    if len(key_colors) < len(key_labels):
        raise ValueError(f"land_use_change.key_colors needs {len(key_labels)} colours")
    paths.append(write_raster(out / f"land_use_key_change_{years[0]}_{years[-1]}.tif", key, aff, crs,
                              {i + 1: _hex_color(c) for i, c in enumerate(key_colors[:len(key_labels)])},
                              {"classes": ";".join(f"{i + 1}={k}" for i, k in enumerate(key_labels)),
                               "crosswalk_status": ";".join(cat["status"])}))
    flags = patch_flags(key, highlight, opt.get("flag_min_ha", 25), res, aff, crs, years[0], years[-1])
    known_rows, known_summary = [], []
    for kc in opt.get("known_changes") or []:
        km = known_change_mask(kc, first, last, groups, res, aff, crs)
        tot = km.sum() * px_m2 / 1e6
        known_summary.append({"id": kc["id"], "name": kc["name"], "area_km2": float(tot),
                              **{k: v for k, v in kc.items() if str(k).startswith("name_")}})   # name_es for posters
        for i, g in enumerate(groups, 1):
            a = (km & (first == i)).sum() * px_m2 / 1e6
            if a:
                known_rows.append([uid, kc["id"], kc["name"], kc["cause"], kc["date"], kc["source"],
                                   years[0], years[-1], g, a])
        from pyproj import Transformer
        x0, y0 = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(float(kc["lon"]), float(kc["lat"]))
        pat = f"{kc['transition'][0]}->{kc['transition'][1]}"
        for f in flags:
            if f[0] == pat and (f[4] - x0) ** 2 + (f[5] - y0) ** 2 <= (float(kc["radius_km"]) * 1000) ** 2:
                f[8] = f"known: {kc['name']} ({kc['date']})"
    if opt.get("known_changes"):
        paths.append(_csv(out / "land_use_change_known.csv",
                          ["valley_uid", "known_id", "name", "cause", "date", "source", "from_year", "to_year",
                           "from_group", "area_km2"], known_rows))
    paths.append(_csv(out / "land_use_change_flags.csv",
                      ["transition", "from_year", "to_year", "patch_ha", "x", "y", "lon", "lat",
                       "imagery_check"], flags))

    # hexagons
    long_rows, delta_rows = [], []
    for huid, per_year in hex_shares(bottom.get("cells", []), rasters, aff, shape, n):
        for y, c in per_year.items():
            v = c.sum()
            for k in groups:
                long_rows.append([uid, huid, y, k, 100 * c[gindex[k]] / v if v else ""])
        c0, c1 = per_year[years[0]], per_year[years[-1]]
        if c0.sum() and c1.sum():
            for k in groups:
                p0, p1 = 100 * c0[gindex[k]] / c0.sum(), 100 * c1[gindex[k]] / c1.sum()
                if p0 or p1:
                    delta_rows.append([uid, huid, k, years[0], p0, years[-1], p1, p1 - p0])
    if long_rows:
        paths.append(_csv(out / "land_use_groups_hex.csv",
                          ["valley_uid", "hex_uid", "year", "group_id", "pct_valid"], long_rows))
        paths.append(_csv(out / "land_use_change_hex.csv",
                          ["valley_uid", "hex_uid", "group_id", "year_first", "pct_first", "year_last",
                           "pct_last", "delta_pp"], delta_rows))

    # notes the crosswalk itself creates: groups present only in some years
    present = {y: {k for k in groups if area_tab[y][k] > 0} for y in years}
    only_some = sorted({k for y in years for k in present[y]} - set.intersection(*present.values()))
    meta = {
        "years": years, "resolution_m": res, "crosswalk_dir": str(cat["dir"]),
        "crosswalk_status": cat["status"],
        "crosswalk_sha256": file_sha256(cat["dir"] / "classification_crosswalk.csv"),
        "mmu_ha": opt.get("mmu_ha"), "mmu_pixels": mmu_px, "flag_min_ha": opt.get("flag_min_ha", 25),
        "highlight": key_labels, "group_area_km2": area_tab, "transitions": trans_summary,
        "groups_absent_in_some_years": {k: [y for y in years if k not in present[y]] for k in only_some},
        "flag_count": len(flags),
        "flags_known": sum(1 for f in flags if str(f[8]).startswith("known")),
        "known_changes": known_summary,
        "caveats": [
            "Crosswalk is a draft; group changes can come from product differences, not the ground.",
            "AGR_PAS joins pasture and crops: pasture alone cannot be compared before 2024.",
            "A group mapped in only some years (see groups_absent_in_some_years) changes by definition.",
            "Flagged patches must be checked against imagery before being reported.",
        ],
    }
    p = out / "land_use_change_metadata.json"
    p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    paths.append(p)
    if cfg.get("render", {}).get("posters", {}).get("land_use_change", {}).get("enabled", True):
        from land_use.land_use_change_poster import render
        paths.extend(render(cfg, area, rasters, key, key_labels, key_colors, aff, res, groups, cat["labels"],
                            colors, area_tab, meta, labels, crs, out / f"land_use_change_{cfg['area_id']}"))
    return paths, meta
