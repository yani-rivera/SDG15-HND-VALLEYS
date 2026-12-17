"""Run the Tanaka pipeline:  python scripts/run.py --config config/config.yaml"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

from tanaka_pipeline.config import load_config, load_area, resolve          # noqa: E402
from tanaka_pipeline.fetch_dem import get_dem, dem_origin                    # noqa: E402
from tanaka_pipeline.preprocess import prepare                               # noqa: E402
from tanaka_pipeline.contours import contour_lines, contour_levels           # noqa: E402
from tanaka_pipeline.tanaka import segment_facing, pixel_to_map, style_segments  # noqa: E402
from tanaka_pipeline.render import render_map, render_map_image              # noqa: E402
from tanaka_pipeline.web import build_viewer, viewer_config                   # noqa: E402
from tanaka_pipeline.roads import get_roads, CREDIT as ROADS_CREDIT            # noqa: E402
from tanaka_pipeline.report import build_report                               # noqa: E402
from tanaka_pipeline.graph import graph_config, build as build_graph, write_csv, summary as elevation_graph_summary
from tanaka_pipeline import export as vec                                     # noqa: E402
from tanaka_pipeline.interval import resolve_interval                         # noqa: E402
from tanaka_pipeline.provenance import write_provenance, append_run_log      # noqa: E402
from tanaka_pipeline.colors import resolve_colors, PaletteError               # noqa: E402
from tanaka_pipeline.theme import apply_theme                                 # noqa: E402
from tanaka_pipeline.palettes.sources import SHORT_CITATIONS                  # noqa: E402
from tanaka_pipeline import locator as loc                                    # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=str(PROJECT_ROOT / "config" / "config.yaml"))
    ap.add_argument("--area", help="area_id from the catalog (overrides area_id in the config)")
    ap.add_argument("--refresh-dem", action="store_true",
                    help="download the DEM again even if it is cached")
    ap.add_argument("--check", action="store_true",
                    help="check the config (every workflow switched on) and stop before any download")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.area:
        cfg["area_id"] = args.area
    area = load_area(cfg)
    from tanaka_pipeline.provenance import _release_version
    release = _release_version(cfg["_project_root"])
    declared = str((cfg.get("project") if isinstance(cfg.get("project"), dict) else {}).get("version", ""))
    if declared and declared != release:
        print(f"      note: config project.version {declared} differs from VERSION {release}; "
              "provenance records both")
    known = {"catalogue_validation", "dem_acquisition", "terrain_preparation", "valley_delineation", "profiles",
             "geomorphometry", "terrain_characterization", "geomorphological_classification", "land_use_icf",
             "land_use_satellite", "land_use_comparison", "land_use_change", "geological_characterization",
             "administrative_intersections", "tanaka", "comparative_analysis", "publish_dem",
             "valley_profile", "vegetation_indicators", "rainfall"}
    for k, v in (cfg.get("workflow") or {}).items():
        if k in ("methane", "atmospheric_methane", "livestock_density") and v:   # v0.13.0
            sys.exit(f"workflow.{k}: methane moved out of SDG15-HND-VALLEYS in v0.13.0 (a separate project, "
                     "methane with wind). Set it to false or remove it.")
        if k not in known and v:
            sys.exit(f"workflow.{k} is switched on but this release has no such phase")
        if k not in known:
            print(f"      note: workflow.{k} is not a phase in this release (ignored while false)")
    from valley.valley_analysis import validate, profiles
    workflow = cfg.get("workflow", {})
    from valley.valley_bottom import configure_characterization
    characterize = configure_characterization(cfg)
    from valley.spatial_grid import configure as configure_grid
    neutral_grid = configure_grid(cfg)
    from land_use.land_use import configure as configure_land_use
    icf_enabled = configure_land_use(cfg)
    from land_use.land_use_change import configure as configure_change
    change_enabled = configure_change(cfg)
    from valley.valley_profile import configure as configure_profile
    profile_enabled = configure_profile(cfg)
    from vegetation.vegetation import configure as configure_vegetation
    vegetation_enabled = configure_vegetation(cfg)
    from rain.rainfall import configure as configure_rainfall
    rainfall_enabled = configure_rainfall(cfg)
    valley = validate(cfg) if workflow.get("catalogue_validation", True) else {"valley_uid":cfg["valley_uid"]}
    for phase in ("geological_characterization","administrative_intersections","comparative_analysis"):
        if workflow.get(phase,False): raise NotImplementedError(f"Phase {phase} is not implemented")
    if workflow.get("geomorphometry",False) and not workflow.get("valley_delineation",False):
        raise ValueError("Geomorphometry requires valley_delineation")
    if workflow.get("geomorphological_classification", False) and not all(workflow.get(k, False) for k in ("geomorphometry", "profiles", "valley_delineation")):
        raise ValueError("Assisted classification requires geomorphometry, profiles and valley_delineation")
    if not workflow.get("tanaka", True):
        raise ValueError("This release requires the Tanaka phase; independent phase execution is pending")
    try:
        if workflow.get("valley_delineation",False):
            from valley.valley_bottom import validate_visualization
            validate_visualization(cfg)
        gcfg = graph_config(cfg["render"])          # checked before any download
        ecfg = vec.export_config(cfg)
        origin = dem_origin(cfg)                     # where the elevation data comes from
        lcfg = loc.locator_config(cfg)               # boundary file + its origin
        from tanaka_pipeline import signature        # signature on posters and viewer
        signature.configure(cfg)
    except ValueError as e:
        sys.exit(str(e))
    try:
        resolve_colors(cfg)          # palette names -> hex lists (+ citation, check)
        theme = apply_theme(cfg)     # 'auto' background / title colour from the palette
    except (PaletteError, ValueError) as e:
        sys.exit(str(e))
    if theme:
        print(f"      theme: background {cfg['render']['background']}, "
              f"text {cfg['render']['title_color']}"
              + (f" (contrast {theme['title_color']['contrast']}:1)" if 'title_color' in theme else ""))
    fill = cfg["_palette_info"].get("render.fill_colormap", {})
    if fill.get("source") in SHORT_CITATIONS:      # credit the palette on the map itself
        base = " ".join(cfg["render"]["credits"].split()).rstrip()
        sep = " " if base.endswith((".", "!", "?")) else ". "
        cfg["render"]["credits"] = (f"{base}{sep}Colours: {fill['name']}, "
                                    f"{SHORT_CITATIONS[fill['source']]}.")
    if lcfg["_on"]:                                # credit the boundaries on the map
        base = " ".join(cfg["render"]["credits"].split()).rstrip()
        sep = " " if base.endswith((".", "!", "?")) else ". "
        cfg["render"]["credits"] = f"{base}{sep}{loc.credit_line(lcfg)}"
    for where, rec in cfg["_palette_info"].items():
        for w in (rec.get("check") or {}).get("warnings", []):
            print(f"      palette check ({where}): {w}")
    if args.check:                                   # v0.13.0: all checks above passed, nothing downloaded
        on = [k for k, v in (cfg.get("workflow") or {}).items() if v]
        print(f"config OK: {args.config}\n      area {cfg['area_id']}, valley {cfg['valley_uid']}; "
              f"workflows on: {', '.join(on)}")
        return
    run_id = f"{cfg['area_id']}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    run_dir = resolve(cfg, cfg["output"]["dir"]) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    from common.paths import theme as theme_dir, write_index       # v0.14.0: one folder per theme (see common/paths.py)
    T = lambda name: theme_dir(run_dir, name)             # noqa: E731

    print(f"[1/5] DEM ({cfg['dem']['source']})")
    dem_path, dem_sources, dem_cache = get_dem(cfg, area, args.refresh_dem)

    print("[2/5] Reproject, fill, smooth")
    dem, transform, crs = prepare(dem_path, area, cfg)

    print("[3/5] Contours")
    interval, interval_source, interval_details = resolve_interval(cfg, area, dem)
    print(f"      interval {interval:g} m ({interval_source})")
    lines = contour_lines(dem, interval, cfg["contours"]["min_vertices"])
    extra = cfg["contours"].get("extra_levels_m") or []
    if extra:                           # extra lines on flat ground, e.g. a valley floor
        from tanaka_pipeline.contours import extra_lines
        more = extra_lines(dem, extra, contour_levels(dem, interval),
                           cfg["contours"]["min_vertices"])
        lines = lines + more
        print(f"      extra contour levels {', '.join(f'{float(v):g}' for v in extra)} m: "
              f"{len(more)} lines")
    from tanaka_pipeline.render import water_config, water_mask
    wcfg = water_config(cfg["render"])
    if wcfg["show"]:                    # no contours on the water (incl. the 0 m line at sea)
        n0 = len(lines)
        lines = [ln for ln in lines if ln[0] > float(wcfg["max_m"])]
        print(f"      water at or below {float(wcfg['max_m']):g} m: {n0 - len(lines)} contour lines dropped")
        wmask = water_mask(dem, cfg["render"])
        if wcfg.get("coastline", True) and wmask is not None:
            from tanaka_pipeline.contours import coast_lines
            coast = coast_lines(wmask, float(wcfg["max_m"]), cfg["contours"]["min_vertices"])
            lines = lines + coast
            print(f"      coastline: {len(coast)} lines with Tanaka shading")

    print("[4/5] Tanaka shading")
    segs_px, facing = segment_facing(dem, lines, cfg["tanaka"]["light_azimuth_deg"])
    segs_map = pixel_to_map(segs_px, transform)
    colors, widths = style_segments(facing, cfg["tanaka"])

    levels = contour_levels(dem, interval)
    locator = None
    if lcfg["_on"]:
        try:
            locator = {"bnd": loc.load_boundaries(lcfg, crs), "lc": lcfg}
        except (ValueError, OSError) as e:
            sys.exit(f"locator: {e}")
    scientific_outputs, scientific_stats, scientific_graphs = profiles(cfg, area, dem_path, T("valley")) if workflow.get("profiles", True) else ([], [], [])
    graph, graph_csv = None, None
    if gcfg["show"] and scientific_graphs:
        graph = {"kind":"profiles", "items":scientific_graphs}
    elif gcfg["show"]:
        try:
            graph = build_graph(dem, transform, crs, levels, gcfg)
        except ValueError as e:
            sys.exit(str(e))
        graph_csv = write_csv(graph, T("terrain") / f"{gcfg['kind']}_{cfg['area_id']}.csv")
        print(f"      elevation graph: {gcfg['kind']}")

    from tanaka_pipeline.labels import get_labels, CREDIT as LABELS_CREDIT
    labels, labels_src = get_labels(cfg, area, args.refresh_dem)
    labels_osm = any(f["properties"].get("place") != "manual" for f in labels)
    if labels_osm:                      # credit OSM on the poster (and in the viewer below)
        base = " ".join(cfg["render"]["credits"].split()).rstrip()
        sep = " " if base.endswith((".", "!", "?")) else ". "
        cfg["render"]["credits"] = base + sep + LABELS_CREDIT

    bottom, bottom_layers, bottom_outputs, bottom_stats = None, {}, [], {}
    if workflow.get("valley_delineation", False):
        from valley.valley_bottom import run as delineate
        bottom, bottom_layers, bottom_outputs, bottom_stats = delineate(cfg, area, dem_path, T("valley"))
    if workflow.get("geomorphological_classification", False):
        from valley.valley_classification import assess
        bottom_outputs.append(assess(cfg, T("valley"), scientific_stats))
    from valley.valley_summary import prepare as prepare_summary
    summary = prepare_summary(cfg, T("valley"))
    print("[5/5] Render")
    outputs = []
    variants = [("terrain", None)]
    if characterize and bottom is not None and bottom['style']['show']:
        variants.append(("classified_" + bottom['style'].get('color_by','uniform'), bottom))
    from common.i18n import languages, poster_path
    from common.tanaka_poster_lang import localize
    for lang in languages(cfg):                 # v0.13.0: one map poster per language (English name unchanged)
        l_area, l_render, l_graph = localize(cfg, area, cfg["render"], graph, lang)
        for variant, overlay in variants:
            poster_area = dict(l_area)
            if overlay is not None:
                poster_area['subtitle'] = l_area['subtitle'] + l_area['_morph_suffix']
            outputs.extend(render_map(dem, transform, segs_map, colors, widths, facing,
                             levels, poster_area, l_render,
                             cfg.get("shadow"), cfg["tanaka"]["light_azimuth_deg"],
                             poster_path(cfg, T("terrain") / f"tanaka_{cfg['area_id']}_{variant}", lang),
                             graph=l_graph, graph_h=float(gcfg["height_in"]) * (len(scientific_graphs) if scientific_graphs else 1), locator=locator,
                             labels=labels, crs=crs, bottom=overlay, summary=summary))
    if neutral_grid:
        from valley.spatial_grid import render as render_grid
        outputs.extend(render_grid(cfg, area, bottom, crs, labels, T("valley") / f"spatial_grid_{cfg['area_id']}"))
    if icf_enabled:
        from land_use.land_use import run as run_land_use
        outputs.extend(run_land_use(cfg, area, bottom, crs, labels, T("land_use")))
    change_summary = None
    if change_enabled:
        from land_use.land_use_change import run as run_change
        c_paths, change_summary = run_change(cfg, area, bottom, crs, labels, T("land_use"))
        outputs.extend(c_paths)
    rainfall_summary = None
    if rainfall_enabled:
        from rain.rainfall import run as run_rainfall
        r_paths, rainfall_summary = run_rainfall(cfg, area, bottom, crs, T("rain"))
        outputs.extend(r_paths)
    vegetation_summary = None
    if vegetation_enabled:
        from vegetation.vegetation import run as run_vegetation
        v_paths, vegetation_summary = run_vegetation(cfg, area, bottom, crs, T("vegetation"))
        outputs.extend(v_paths)
    profile_summary = None
    if profile_enabled:
        from valley.valley_profile import run as run_profile
        p_paths, profile_summary = run_profile(cfg, T("valley"), land_use_dir=T("land_use"))
        outputs.extend(p_paths)
    outputs += scientific_outputs + bottom_outputs
    if graph_csv:
        outputs = list(outputs) + [graph_csv]
    if locator is not None:
        h, w = dem.shape
        frame = (transform.c, transform.c + w * transform.a, transform.f + h * transform.e,
                 transform.f)
        if lcfg["standalone"]:
            paths, locator["info"] = loc.standalone(locator["bnd"], lcfg, frame, area,
                                                    cfg["render"],
                                                    T("terrain") / f"locator_{cfg['area_id']}")
            outputs = list(outputs) + paths
        hl = locator.get("info", {}).get("highlight")
        hl = ", ".join(hl) if hl else ("no unit highlighted" if "info" in locator else "viewer only")
        print(f"      locator: {hl}"
              f" ({'inset' if lcfg['show'] else 'no inset'}"
              f"{', standalone figure' if lcfg['standalone'] else ''})")

    vector_counts = {}
    if ecfg["formats"]:
        print(f"      vector layers: {', '.join(ecfg['formats'])}")
        layers = dict(bottom_layers)
        if "contours" in ecfg["layers"]:
            layers["contours"] = vec.contours_layer(lines, transform, interval, ecfg["index_every"])
        if "bands" in ecfg["layers"]:
            layers["bands"] = vec.bands_layer(dem, transform, levels,
                                              cfg["render"]["fill_colormap"],
                                              cfg["render"].get("sea_colors"))
        if "tanaka" in ecfg["layers"]:
            layers["tanaka"] = vec.tanaka_layer(segs_map, facing, colors, widths,
                                                vec.segment_levels(lines))
        if "profile" in ecfg["layers"] and (scientific_graphs or (graph is not None and graph["kind"] == "profile")):
            layers["profile"] = vec.profile_layer({"kind":"profiles","items":scientific_graphs} if scientific_graphs else graph)
        if "extent" in ecfg["layers"]:
            layers["extent"] = vec.extent_layer(dem, transform, area)
        try:
            vpaths, vector_counts = vec.write_layers(layers, crs, T("terrain"), cfg["area_id"], ecfg)
            outputs = list(outputs) + vpaths
        except vec.ExportError as e:
            raise RuntimeError(f"Enabled GIS export failed: {e}") from e

    vcfg = viewer_config(cfg)
    viewer_info = {}
    if vcfg["make"]:
        from matplotlib.colors import BoundaryNorm
        print("      interactive viewer")
        roads_fc, roads_src = get_roads(cfg, area, args.refresh_dem)
        map_rgb = render_map_image(dem, transform, segs_map, colors, widths, facing, levels,
                                   cfg["render"], cfg.get("shadow"),
                                   cfg["tanaka"]["light_azimuth_deg"], int(vcfg["max_px"]), bottom=bottom)
        from tanaka_pipeline.colors import fill_cmap
        cmap = fill_cmap(cfg["render"]["fill_colormap"], levels, cfg["render"].get("sea_colors"))
        vnorm = BoundaryNorm(levels, cmap.N, extend="both")
        base = " ".join(cfg["render"]["credits"].split()).rstrip()
        sep = " " if base.endswith((".", "!", "?")) else ". "
        credits = base + (f"{sep}{ROADS_CREDIT}" if roads_fc else "")
        vloc = None
        if locator is not None and loc.viewer_on(lcfg):
            h, w = dem.shape
            vframe = (transform.c, transform.c + w * transform.a, transform.f + h * transform.e,
                      transform.f)
            vloc, vinfo = loc.viewer_image(locator["bnd"], lcfg, vframe, area, cfg["render"])
            locator.setdefault("info", vinfo)
            print(f"      locator in the viewer: {', '.join(vinfo['highlight']) or 'no unit highlighted'}")
        viewer = build_viewer(cfg, area, dem, transform, map_rgb, lines, interval, levels, cmap,
                              vnorm, graph, T("terrain"), outputs, credits, crs=crs, roads_fc=roads_fc,
                              locator=vloc)
        if viewer:
            outputs = list(outputs) + [viewer]
            viewer_info = {"file": Path(viewer).name,
                           "roads_source": roads_src,
                           "roads": len(roads_fc["features"]) if roads_fc else 0}

    if cfg["render"].get("poster_check"):   # colour blindness, greyscale, phone size
        from tanaka_pipeline.palettes.poster_check import poster_sheet
        for png in [str(p) for p in outputs if str(p).endswith(".png")
                    and not Path(p).name.startswith("locator_")]:
            files = poster_sheet(png, T("checks"))
            outputs = list(outputs) + [files["sheet"], files["phone"]]

    if workflow.get("publish_dem", False):
        import shutil
        target = T("terrain") / "source_dem.tif"
        shutil.copy2(dem_path, target)
        outputs.append(target)
    stats = {
        "project": "SDG15-HND-VALLEYS",
        "valley": valley,
        "scientific_profiles": scientific_stats,
        "valley_bottom": bottom_stats,
        "scientific_surface": "UTM bilinear reprojected, unsmoothed, no gap filling",
        "dem_cache": dem_cache,
        "crs": crs,
        "dem_shape": list(dem.shape),
        "elev_min_m": float(dem.min()),
        "elev_max_m": float(dem.max()),
        "interval_m": interval,
        "interval_source": interval_source,
        **interval_details,
        "n_contour_lines": len(lines),
        "n_segments": int(len(facing)),
        "palette_sources": cfg["_palette_info"],
        "dem_origin": origin,
        "theme": theme,
    }
    if rainfall_summary is not None:
        stats["rainfall"] = rainfall_summary
    if vegetation_summary is not None:
        stats["vegetation"] = vegetation_summary
    if profile_summary is not None:
        stats["valley_profile"] = profile_summary
    if change_summary is not None:
        stats["land_use_change"] = change_summary
    if graph is not None:
        stats["elevation_graph"] = elevation_graph_summary(graph)
    if vector_counts:
        stats["vector_features"] = vector_counts
    if viewer_info:
        stats["viewer"] = viewer_info
    if labels:
        stats["labels"] = {"source": labels_src,
                           "credit": LABELS_CREDIT if labels_osm else "",
                           "places": [{"name": f["properties"]["name"],
                                       "osm_id": f["properties"]["osm_id"],
                                       "place": f["properties"]["place"],
                                       "population": f["properties"]["population"],
                                       "lon": f["geometry"]["coordinates"][0],
                                       "lat": f["geometry"]["coordinates"][1],
                                       "origin": f["properties"].get("source", "OpenStreetMap")}
                                      for f in labels]}
    if locator is not None:
        from tanaka_pipeline.provenance import file_sha256
        stats["locator"] = {
            "inset": bool(lcfg["show"]), "corner": lcfg["corner"] if lcfg["show"] else None,
            "standalone": bool(lcfg["standalone"]),
            "viewer": bool(vcfg["make"] and loc.viewer_on(lcfg)),
            "highlight": locator.get("info", {}).get("highlight", []),
            "boundaries_file": Path(lcfg["_path"]).name,
            "boundaries_sha256": file_sha256(lcfg["_path"]),
            "boundaries_layer": lcfg["boundaries"].get("layer"),
            "name_field": locator["bnd"]["name_field"],
            "boundaries_origin": {k: str(v) for k, v in lcfg["boundaries"]["origin"].items()
                                  if v is not None},
        }
    from common.data_sources import write as write_sources          # v0.12.17: every source, cited
    outputs = list(outputs) + write_sources(cfg, T("records"))
    record = write_provenance(cfg, area, run_id, T("records"), dem_path, dem_sources,
                              [str(p) for p in outputs], stats)
    poster = next((str(p) for p in outputs if str(p).endswith(".png") and "checks" not in str(p)
                   and not Path(p).name.startswith("locator_")), None)
    report = build_report(record, cfg, T("records"), poster)
    if report:                          # list the report in provenance.json too
        import json
        prov = T("records") / "provenance.json"
        rec = json.loads(prov.read_text(encoding="utf-8"))
        rec["outputs"].append(Path(report).relative_to(Path(cfg["_project_root"])).as_posix())
        prov.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        record["outputs"] = rec["outputs"]
        outputs = list(outputs) + [report]
    outputs = list(outputs) + [write_index(run_dir, f"{area['title']} · {run_id}", record.get("release_version", ""))]
    append_run_log(resolve(cfg, cfg["output"]["run_log"]), record)
    print("Done:", *outputs, sep="\n  ")


if __name__ == "__main__":
    main()
