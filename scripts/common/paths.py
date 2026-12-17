"""The layout of a run folder (v0.14.0), in one place.

    output/<AREA>_<time>/
      README.md      what is where (written at the end of the run)
      records/       provenance.json, data_sources.csv, DATA_SOURCES.md, report PDF
      terrain/       DEM, GeoPackage, GeoJSON, viewer, histogram/profile data     + en/ es/ (map posters)
      valley/        floor rasters, hexagons, measures, profiles, type and use    + en/ es/ (spatial grid, profiles)
      land_use/      ICF per year, groups, transitions, flags                    + en/ es/
      vegetation/    indicators, change GeoTIFFs, metadata                       + en/ es/
      rain/          monthly, normals, calendar                                  + en/ es/
      checks/        poster check sheets (render.poster_check)

Posters go in a language folder inside their theme (see common.i18n.poster_path); data stays in the theme.
Older runs had everything in the run folder itself: `find` looks in both places so they can still be read.
"""
from pathlib import Path

THEMES = ("records", "terrain", "valley", "land_use", "vegetation", "rain", "checks")

ABOUT = {
    "records": "where every input came from (provenance, data sources) and the run report",
    "terrain": "elevation, contours, the GeoPackage for QGIS, the interactive viewer, the map posters",
    "valley": "the valley floor: rasters, hexagons, measures, profiles, type and use, the spatial grid",
    "land_use": "ICF land use on the floor per map year, harmonized groups and change between years",
    "vegetation": "satellite greenness and moisture (NDVI, NDMI) per season or month, change maps",
    "rain": "CHIRPS monthly rain on the floor, normals and the rain calendar",
    "checks": "poster checks: colour-blind, greyscale and phone views",
}


def run_id(folder):
    """The run ID of a run folder or of a theme folder inside it (valley/ -> JCAT_2026…)."""
    folder = Path(folder)
    return folder.parent.name if folder.name in THEMES else folder.name


def theme(run_dir, name):
    """The folder for one theme in a run folder, created when first asked for."""
    if name not in THEMES:
        raise ValueError(f"unknown output theme {name!r}; one of {THEMES}")
    d = Path(run_dir) / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def find(run_dir, name, *themes):
    """A file from a run folder, new layout (in a theme) or old (in the run folder); None if absent."""
    run_dir = Path(run_dir)
    for t in themes:
        p = run_dir / t / name
        if p.exists():
            return p
    p = run_dir / name
    return p if p.exists() else None


def write_index(run_dir, title, version):
    """README.md at the top of the run folder: what each folder holds and the files in it."""
    run_dir = Path(run_dir)
    lines = [f"# {title}", "", f"Run folder written by SDG15-HND-VALLEYS v{version}.", "",
             "Data files sit in their theme folder; posters sit in a language folder inside it "
             "(`en/` English, `es/` Spanish). Start with `records/` to see where every input came from.", ""]
    for t in THEMES:
        d = run_dir / t
        files = sorted(p for p in d.rglob("*") if p.is_file()) if d.is_dir() else []
        if not files:
            continue
        lines += [f"## {t}/", "", ABOUT[t], ""]
        lines += [f"- `{p.relative_to(d).as_posix()}`" for p in files]
        lines.append("")
    out = run_dir / "README.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
