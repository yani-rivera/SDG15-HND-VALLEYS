"""Run only the time-series phases (vegetation and/or rainfall), reusing the valley floor
and hexagons saved by an earlier full run. No DEM, Tanaka or land-use work.

    python scripts/run_series.py --config config/config_CAT.yaml
    python scripts/run_series.py --config config/config_CAT.yaml --only vegetation
    python scripts/run_series.py --config config/config_CAT.yaml --valley output/JCAT_20261215T120000Z/terrain/tanaka_JCAT.gpkg

The valley comes from the GeoPackage of the newest full run for this area (layers
`valley_bottom` and, if present, `valley_hexagons`), unless --valley is given.
Each run writes its own folder output/<area>_series_<time>/ with provenance.json.
"""
import argparse
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from tanaka_pipeline.config import load_config, load_area, resolve  # noqa: E402
from tanaka_pipeline.provenance import file_sha256, _release_version  # noqa: E402

PHASES = ("vegetation", "rainfall")


def find_valley_gpkg(cfg):
    """Newest output/<area_id>_*/[terrain/]tanaka_<area_id>.gpkg that holds a valley_bottom layer
    (v0.14.0 runs keep it in terrain/; earlier runs in the run folder itself)."""
    import pyogrio
    out = resolve(cfg, cfg["output"]["dir"])
    area = cfg["area_id"]
    found = []
    for gp in list(out.glob(f"{area}_*/terrain/tanaka_{area}.gpkg")) + list(out.glob(f"{area}_*/tanaka_{area}.gpkg")):
        try:
            if "valley_bottom" in [l[0] for l in pyogrio.list_layers(gp)]:
                found.append(gp)
        except Exception:
            continue
    if not found:
        raise SystemExit(f"No earlier run with a valley_bottom layer in {out}/{area}_*/. "
                         "Run the full pipeline once with valley_delineation and GPKG export, or pass --valley.")
    return max(found, key=lambda p: p.stat().st_mtime)


from valley.valley_io import read_valley  # noqa: E402  (shared with vegetation)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--area", help="area_id from the catalog (overrides the config)")
    ap.add_argument("--valley", help="GeoPackage with valley_bottom (default: newest full run of this area)")
    ap.add_argument("--composites-from", help="vegetation: reuse the cached composites made for the floor in this "
                                              "GeoPackage and compute statistics on the current floor (no download)")
    ap.add_argument("--only", choices=PHASES, action="append",
                    help="phase to run (repeatable); default: those switched on in workflow")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.area:
        cfg["area_id"] = args.area
    area = load_area(cfg)
    w = cfg.setdefault("workflow", {})
    wanted = args.only or [p for p, key in (("vegetation", "vegetation_indicators"), ("rainfall", "rainfall"))
                           if w.get(key, False)]
    if not wanted:
        sys.exit("Nothing to run: switch on workflow.vegetation_indicators and/or workflow.rainfall, or use --only")
    w["valley_delineation"] = True                     # satisfied by the saved valley
    if args.composites_from:
        cfg.setdefault("vegetation", {})["composites_from"] = args.composites_from
    w["vegetation_indicators"] = "vegetation" in wanted
    w["rainfall"] = "rainfall" in wanted
    cfg.setdefault("valley_bottom", {}).setdefault("hexagons", {"enabled": True})

    try:                                               # signature on the posters (render.signature)
        from common.poster_sign import configure as cfg_sign
        cfg_sign(cfg)
    except ValueError as e:
        sys.exit(str(e))
    try:                                               # load only the phases asked for
        if "vegetation" in wanted:
            from vegetation.vegetation import configure as cfg_veg
            cfg_veg(cfg)
        if "rainfall" in wanted:
            from rain.rainfall import configure as cfg_rain
            cfg_rain(cfg)
    except ModuleNotFoundError as e:
        sys.exit(f"Missing module {e.name}.py in scripts/: merge the update that adds it "
                 "(rainfall: v0.12.0; vegetation: v0.10.0)")
    except ValueError as e:
        sys.exit(str(e))

    gpkg = Path(args.valley) if args.valley else find_valley_gpkg(cfg)
    bottom, crs = read_valley(gpkg)
    print(f"      valley from {gpkg} ({len(bottom['polygons'])} polygons, {len(bottom['cells'])} hexagons, {crs})")

    run_id = f"{cfg['area_id']}_series_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    run_dir = resolve(cfg, cfg["output"]["dir"]) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    from common.paths import theme as theme_dir, write_index       # v0.14.0: one folder per theme
    outputs, stats = [], {}
    if "rainfall" in wanted:
        from rain.rainfall import run as run_rain
        p, stats["rainfall"] = run_rain(cfg, area, bottom, crs, theme_dir(run_dir, "rain"))
        outputs += p
    if "vegetation" in wanted:
        from vegetation.vegetation import run as run_veg
        p, stats["vegetation"] = run_veg(cfg, area, bottom, crs, theme_dir(run_dir, "vegetation"))
        outputs += p

    from common.data_sources import write as write_sources          # v0.12.17: every source, cited
    outputs += write_sources(cfg, theme_dir(run_dir, "records"))
    root = Path(cfg["_project_root"])
    rel = lambda x: str(Path(x).resolve().relative_to(root)) if str(Path(x).resolve()).startswith(str(root)) else str(x)
    record = {
        "run_id": run_id, "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pipeline": "run_series", "release_version": _release_version(root),
        "project_version": (cfg.get("project") if isinstance(cfg.get("project"), dict) else {}).get("version", "unknown"),
        "phases": wanted, "python": platform.python_version(), "platform": f"{platform.system()} {platform.machine()}",
        "config_path": rel(cfg["_config_path"]),
        "config_sha256": hashlib.sha256(Path(cfg["_config_path"]).read_bytes()).hexdigest(),
        "valley_source": rel(gpkg), "valley_source_sha256": file_sha256(gpkg), "crs": str(crs),
        "config": {k: v for k, v in cfg.items() if not k.startswith("_")},
        "outputs": [rel(o) for o in outputs], "stats": stats,
    }
    (theme_dir(run_dir, "records") / "provenance.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    outputs.append(write_index(run_dir, f"{area['title']} · {run_id}", record["release_version"]))
    print("Done:", *outputs, sep="\n  ")


if __name__ == "__main__":
    main()
