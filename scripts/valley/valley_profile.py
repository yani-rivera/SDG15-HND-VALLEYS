"""Valley profile (optional workflow `valley_profile`): the first two items of
the valley inventory record.

1. Type of valley — shape from the DEM (centreline elongation, arms), via
   valley_shape.form_label. Shape only: geological origin needs external evidence.
2. Use — shares of 2024 ICF use classes on the valley floor (use_crosswalk_2024.csv),
   scored against rule types in config (valley_profile.use_types).

Writes valley_profile.csv (one row) and valley_use_shares.csv. Labels are
automatic drafts (status `automatic_draft`) until reviewed.
"""
import csv
import json
from pathlib import Path

import numpy as np

from tanaka_pipeline.config import resolve

DEFAULT_TYPES = {
    "RANCHING": {"uses": ["PASTURE"], "min_pct": 40},
    "CROPPING": {"uses": ["ANNUAL_CROPS", "RICE", "SUGARCANE"], "min_pct": 40},
    "PLANTATION": {"uses": ["PALM", "FRUIT_BANANA"], "min_pct": 30},
    "COFFEE": {"uses": ["COFFEE"], "min_pct": 30},
    "URBAN": {"uses": ["SETTLEMENT"], "min_pct": 25},
    "FORESTED": {"uses": ["FOREST"], "min_pct": 50},
}
DEFAULT_FALLBACK = {"MIXED_FARMING": {"uses": ["PASTURE", "ANNUAL_CROPS", "RICE", "SUGARCANE", "PALM",
                                               "FRUIT_BANANA", "COFFEE"], "min_pct": 50}}


def _rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _csv(path, header, rows):
    with Path(path).open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return Path(path)


def configure(cfg):
    w = cfg.get("workflow", {})
    if not w.get("valley_profile", False):
        return False
    for need in ("geomorphometry", "land_use_icf", "valley_delineation"):
        if not w.get(need, False):
            raise ValueError(f"valley_profile requires workflow.{need}")
    opt = cfg.setdefault("valley_profile", {})
    year = int(opt.get("use_year", 2024))
    if year not in {int(y) for y in cfg.get("land_use", {}).get("sources", {})}:
        raise ValueError(f"valley_profile.use_year {year} is not in land_use.sources")
    d = resolve(cfg, opt.get("catalogue_dir", "catalogs/land_use"))
    uses = {r["use_id"] for r in _rows(d / "use_classes.csv")}
    cw = {int(r["code"]) for r in _rows(d / f"use_crosswalk_{year}.csv")}
    codes = {int(r["code"]) for r in _rows(d / f"icf_{year}_classes.csv")}
    if codes - cw:
        raise ValueError(f"use_crosswalk_{year}.csv lacks ICF codes {sorted(codes - cw)}")
    for name, t in {**opt.get("use_types", DEFAULT_TYPES), **opt.get("fallback_types", DEFAULT_FALLBACK)}.items():
        bad = set(t["uses"]) - uses
        if bad:
            raise ValueError(f"valley_profile type {name}: unknown uses {sorted(bad)}")
    measures = cfg.get("geomorphometry", {}).get("measures", [])
    for m in ("FLOOR_ELONGATION_CL", "FLOOR_ARM_COUNT", "FLOOR_ENCLOSURE", "FLOOR_DROP", "FLOOR_REGIONAL_POSITION",
              "FLOOR_ELEV_MEAN"):
        if m not in measures:
            raise ValueError(f"valley_profile needs geomorphometry.measures to include {m}")
    return True


def use_shares(cfg, out, year):
    import rasterio as rio
    d = resolve(cfg, cfg["valley_profile"].get("catalogue_dir", "catalogs/land_use"))
    cw = {int(r["code"]): r["use_id"] for r in _rows(d / f"use_crosswalk_{year}.csv")}
    labels = {r["use_id"]: r["label_en"] for r in _rows(d / "use_classes.csv")}
    with rio.open(Path(out) / f"land_use_{year}.tif") as src:
        arr = src.read(1)
        res = src.res[0]
    counts = np.bincount(arr[arr > 0], minlength=256)
    valid = counts.sum()
    shares = {u: 0.0 for u in labels}
    for code, u in cw.items():
        shares[u] += 100 * counts[code] / valid if valid else 0.0
    area = {u: 0.0 for u in labels}
    for code, u in cw.items():
        area[u] += counts[code] * res ** 2 / 1e6
    return shares, area, labels


def classify_use(shares, opt):
    types = opt.get("use_types", DEFAULT_TYPES)
    fallback = opt.get("fallback_types", DEFAULT_FALLBACK)
    scores = {k: sum(shares.get(u, 0) for u in t["uses"]) for k, t in types.items()}
    passing = sorted((k for k in types if scores[k] >= float(types[k]["min_pct"])), key=lambda k: -scores[k])
    if passing:
        main = passing[0]
    else:
        fb = [k for k, t in fallback.items() if sum(shares.get(u, 0) for u in t["uses"]) >= float(t["min_pct"])]
        main = fb[0] if fb else "UNCLASSIFIED"
        for k, t in fallback.items():
            scores[k] = sum(shares.get(u, 0) for u in t["uses"])
    sec_from = opt.get("secondary_from", ["RANCHING", "CROPPING", "PLANTATION", "COFFEE", "URBAN"])
    sec_min = float(opt.get("secondary_min_pct", 15))
    others = sorted((k for k in sec_from if k != main and scores.get(k, 0) >= sec_min), key=lambda k: -scores[k])
    secondary = others[0] if others else ""
    ranked = sorted((v for k, v in scores.items() if k != main), reverse=True)
    clarity = scores.get(main, 0) - (ranked[0] if ranked else 0)
    return main, secondary, scores, clarity


def run(cfg, out, valley_stats=None, land_use_dir=None):
    """out: the valley folder; land_use_dir: where land_use_<year>.tif is (default: out). v0.14.0"""
    from valley.valley_shape import form_label
    opt, out, uid = cfg["valley_profile"], Path(out), cfg["valley_uid"]
    year = int(opt.get("use_year", 2024))
    metrics = {r["metric_code"]: r for r in _rows(out / "valley_metrics.csv")}
    num = {k: float(v["value"]) for k, v in metrics.items() if v["value"] not in ("", "None")}
    shape_in = dict(num)
    if "FLOOR_ARM_COUNT" in shape_in:
        shape_in["FLOOR_ARM_COUNT"] = int(shape_in["FLOOR_ARM_COUNT"])
    form, form_ev, landform = form_label(shape_in, cfg.get("geomorphometry", {}).get("shape", {}))
    shares, area, labels = use_shares(cfg, land_use_dir or out, year)
    main, secondary, scores, clarity = classify_use(shares, opt)
    pretty = lambda k: k.replace("_", " ").lower() if k else ""
    label = f"{form} · {pretty(main)}" + (f" with {pretty(secondary)}" if secondary else "")
    top = sorted(shares.items(), key=lambda kv: -kv[1])[:4]
    quality = metrics.get("FLOOR_ELONGATION_CL", {}).get("quality_flag", "")
    from common.paths import run_id
    row = [uid, run_id(out), label, landform, form, form_ev, num.get("FLOOR_CENTERLINE_LENGTH"), num.get("FLOOR_MEAN_WIDTH"),
           main, round(scores.get(main, 0), 2), secondary, round(scores.get(secondary, 0), 2) if secondary else "",
           round(clarity, 2), year, "; ".join(f"{labels[u]} {v:.1f}%" for u, v in top), quality, "automatic_draft"]
    paths = [_csv(out / "valley_profile.csv",
                  ["valley_uid", "run_id", "profile_label", "landform_type", "type_label", "type_evidence", "centerline_km",
                   "mean_width_km", "use_main", "use_main_pct", "use_secondary", "use_secondary_pct",
                   "use_clarity_pp", "use_year", "top_uses", "shape_quality_flag", "status"], [row]),
             _csv(out / "valley_use_shares.csv", ["valley_uid", "year", "use_id", "label_en", "area_km2", "pct"],
                  [[uid, year, u, labels[u], area[u], shares[u]] for u in labels])]
    meta = {"profile_label": label, "type": {"landform": landform, "label": form, "evidence": form_ev,
                                             "note": "Shape and setting (enclosure by higher ground) from the DEM; geological origin (alluvial, fault-controlled) needs external evidence."},
            "use": {"year": year, "main": main, "secondary": secondary, "scores_pct": scores, "clarity_pp": clarity,
                    "rules": opt.get("use_types", DEFAULT_TYPES), "fallback": opt.get("fallback_types", DEFAULT_FALLBACK),
                    "note": "Native ICF pixels (no minimum patch); use crosswalk is a draft."},
            "status": "automatic_draft"}
    p = out / "valley_profile.json"
    p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    paths.append(p)
    print(f"      valley profile: {label}")
    return paths, meta
