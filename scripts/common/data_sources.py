"""Every data source a run used, with its citation, link, licence and credit line (v0.12.17).

Built from two places:
  - catalogs/sources/data_sources.csv: the public datasets (Copernicus DEM, Sentinel-2, Landsat, Planetary
    Computer, CHIRPS, OpenStreetMap) with their citation and licence;
  - the config: local files and their origins (DEM when local, each ICF year in land_use.origins, locator
    boundaries) and the sources of the events and source notes drawn on the posters.
Only what the run actually used is listed (by its workflow switches and settings).

Each run writes data_sources.csv (utf-8-sig) and DATA_SOURCES.md into its folder, and the run report prints
the same list. Local inputs must say where they came from: a missing origin stops the run before any work.
"""
import csv
from pathlib import Path

FIELDS = ["group", "id", "name", "provider", "citation", "link", "licence", "credit", "used_for", "obtained"]
ICF_YEARS_TEXT = {2014: "2014 (RapidEye, 0.5 ha minimum unit)", 2018: "2018", 2024: "2024"}


def _catalog(cfg):
    rel = Path("catalogs") / "sources" / "data_sources.csv"
    p = Path(cfg["_project_root"]) / rel
    if not p.is_file():                                  # the copy that ships with the code
        p = Path(__file__).resolve().parents[2] / rel
    if not p.is_file():
        raise FileNotFoundError(f"{rel} is missing (it ships with the project)")
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return {r["id"]: r for r in csv.DictReader(fh)}


def _row(group, cat_row=None, **over):
    r = {k: "" for k in FIELDS}
    r["group"] = group
    if cat_row:
        r.update({k: cat_row.get(k, "") for k in FIELDS if k in cat_row})
    r.update({k: ("" if v is None else str(v)) for k, v in over.items()})
    return r


def _origin_text(o):
    return {"link": o.get("url", ""), "licence": o.get("license", ""), "credit": o.get("credit", ""),
            "obtained": o.get("obtained", "")}


def check_origins(cfg):
    """Stop early if a local input does not say where it came from. Returns the list of problems."""
    w = cfg.get("workflow", {})
    problems = []
    if w.get("land_use_icf"):
        origins = (cfg.get("land_use") or {}).get("origins") or {}
        for year in (cfg.get("land_use") or {}).get("sources", {}):
            o = origins.get(year) or origins.get(int(year)) or origins.get(str(year)) or {}
            if not o.get("url") or not o.get("obtained"):
                problems.append(f"land_use.origins.{year}: give at least url (where you downloaded it, or a reference) "
                                f"and obtained (date); license and credit recommended")
    return problems


def collect(cfg):
    """[{FIELDS}] for the sources this run used, data first, then events and notices."""
    cat = _catalog(cfg)
    w = cfg.get("workflow", {})
    out = []
    dem = cfg.get("dem") or {}
    if dem.get("source", "copernicus") == "local":
        o = dem.get("local_origin") or {}
        out.append(_row("data", None, id="dem_local", name=o.get("name", "Local DEM"), provider="",
                        citation=o.get("name", ""), used_for="Valley floor, Tanaka map, profiles, measures",
                        **_origin_text(o)))
    else:
        out.append(_row("data", cat["copernicus_dem"]))
    if w.get("vegetation_indicators"):
        series = (cfg.get("vegetation") or {}).get("series", ["sentinel2", "landsat"])
        if "sentinel2" in series:
            out.append(_row("data", cat["sentinel2_l2a"]))
        if "landsat" in series:
            out.append(_row("data", cat["landsat_c2l2"]))
        out.append(_row("data", cat["planetary_computer"]))
    if w.get("rainfall"):
        out.append(_row("data", cat["chirps_v3"]))
    if w.get("land_use_icf"):
        lu = cfg.get("land_use") or {}
        origins = lu.get("origins") or {}
        for year in sorted(lu.get("sources", {}), key=int):
            o = origins.get(year) or origins.get(int(year)) or origins.get(str(year)) or {}
            base = cat["icf_land_cover"]
            out.append(_row("data", base, id=f"icf_{year}",
                            name=f"{base['name']}, {ICF_YEARS_TEXT.get(int(year), year)}",
                            citation=o.get("citation") or f"ICF. {base['name']} {year}.",
                            **{k: v for k, v in _origin_text(o).items() if v}))
    loc = cfg.get("locator") or {}
    if loc.get("show") or loc.get("standalone"):
        o = (loc.get("boundaries") or {}).get("origin") or {}
        if o:
            out.append(_row("data", None, id="boundaries", name=o.get("name", "Administrative boundaries"),
                            citation=o.get("name", ""), used_for="Locator map", **_origin_text(o)))
    roads = cfg.get("roads") or {}
    if roads.get("show") and (cfg.get("viewer") or {}).get("make") and roads.get("source", "osm") == "osm":
        out.append(_row("data", cat["osm"]))
    for e in cfg.get("events") or []:
        out.append(_row("event", None, id="event", name=e.get("label", ""), citation=e.get("source", ""),
                        used_for=f"Event marked on the posters ({e.get('start', '')}–{e.get('end', '')})"))
    for n in (cfg.get("vegetation") or {}).get("source_notes") or []:
        out.append(_row("notice", None, id="source_note", name=n.get("note", ""), link=n.get("source", ""),
                        used_for=f"Source note: {n.get('sensor', '*')} {n.get('year', '*')} {n.get('season', '*')}"))
    for k in ((cfg.get("land_use_change") or {}).get("known_changes") or []):
        out.append(_row("event", None, id=k.get("id", "known_change"), name=k.get("name", ""),
                        citation=k.get("source", ""), used_for=f"Known change on the land-use maps ({k.get('date', '')})"))
    return out


def write(cfg, run_dir):
    """data_sources.csv and DATA_SOURCES.md in the run folder. Returns their paths."""
    rows = collect(cfg)
    run_dir = Path(run_dir)
    p_csv = run_dir / "data_sources.csv"
    with open(p_csv, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS)
        wr.writeheader()
        wr.writerows(rows)
    lines = ["# Data sources", "", "Every dataset this run used, with how to cite it, its licence and the credit line "
             "to keep when you reuse the outputs.", ""]
    for r in [r for r in rows if r["group"] == "data"]:
        lines.append(f"## {r['name']}")
        for label, key in (("Provider", "provider"), ("Cite", "citation"), ("Link", "link"), ("Licence", "licence"),
                           ("Credit line", "credit"), ("Obtained", "obtained"), ("Used for", "used_for")):
            if r[key]:
                lines.append(f"- **{label}:** {r[key]}")
        lines.append("")
    ev = [r for r in rows if r["group"] in ("event", "notice")]
    if ev:
        lines += ["## Events, known changes and source notes", ""]
        lines += [f"- {r['name']}: {r['citation'] or r['link']} ({r['used_for']})" for r in ev]
        lines.append("")
    p_md = run_dir / "DATA_SOURCES.md"
    p_md.write_text("\n".join(lines), encoding="utf-8")
    return [p_csv, p_md]
