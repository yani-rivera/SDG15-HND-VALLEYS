"""Clone a map config for a new area, clearing the settings that only fit one place.

Text-based on purpose: the comments and layout of the source config are kept exactly.
Settings that belong to one area are replaced by a __TODO__ marker, and run.py refuses
a config that still has one (require_complete), so nothing from the old valley is
reused by accident. The clone records where it came from in its header.
"""
from __future__ import annotations

import csv
import datetime as dt
import re
from pathlib import Path

TOOL = "clone_config"
TOOL_VERSION = "1.0.0"
TODO = "__TODO__"

# Settings that only fit one area: name -> list of (pattern, replacement).
# Each pattern matches a whole line (re.M); the replacement keeps the indentation.
AREA_FIELDS = {
    "extra_levels_m": [(
        r"^(\s*)extra_levels_m:.*$",
        r"\1extra_levels_m: " + TODO + "   # [] for a rolling floor; a few levels just above a flat floor",
    )],
    "profile": [
        (r"^(\s*)from:\s*\[.*$", r"\1from: " + TODO + "   # [lon, lat], on the crest at one side"),
        (r"^(\s*)to:\s*\[.*$", r"\1to: " + TODO + "     # [lon, lat], on the crest at the other side"),
    ],
    "water": [(
        r"^(\s*water:[^\n]*\n\s*)show:.*$",
        r"\1show: " + TODO + "        # true for a coastal frame (flat sea), false inland",
    )],
}


def read(path) -> str:
    return Path(path).read_text(encoding="utf-8")


def area_id_of(text: str) -> str | None:
    m = re.search(r"^area_id:\s*([^\s#]+)", text, re.M)
    return m.group(1) if m else None


def find_todos(text: str) -> list[tuple[int, str]]:
    """Lines whose value (the part before any comment) still holds the marker."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if TODO in line.split(" #")[0]:
            hits.append((n, line.strip()))
    return hits


def require_complete(config_path) -> None:
    """Stop before a run if the config still has settings to fill."""
    todos = find_todos(read(config_path))
    if todos:
        lines = "\n".join(f"  line {n}: {s}" for n, s in todos)
        raise SystemExit(f"{config_path} still has settings to fill in:\n{lines}")


def find_area(catalog_path, area_id: str) -> dict | None:
    """The catalog row for area_id (first column), or None. Reads , ; or tab files."""
    text = Path(catalog_path).read_text(encoding="utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(text.splitlines(), dialect))
    if not rows:
        return None
    header = [h.strip() for h in rows[0]]
    for row in rows[1:]:
        if row and row[0].strip() == area_id:
            return dict(zip(header, (c.strip() for c in row)))
    return None


def default_out(src: Path, old_id: str | None, new_id: str) -> Path:
    stem = src.stem
    if stem.startswith("template_"):
        stem = "config_" + stem[len("template_"):] + f"_{new_id}"
    elif old_id and stem.endswith(f"_{old_id}"):
        stem = stem[: -len(old_id)] + new_id
    else:
        stem = f"{stem}_{new_id}"
    return src.with_name(stem + src.suffix)


def clone_text(text: str, new_id: str, src: Path, out: Path, keep=()) -> tuple[str, list, list]:
    """The new config text, the settings cleared, and warnings."""
    cleared, warnings = [], []
    old_id = area_id_of(text)
    if old_id is None:
        raise ValueError(f"{src}: no area_id line")
    text = re.sub(r"^area_id:.*$", f"area_id: {new_id}", text, count=1, flags=re.M)
    text = re.sub(r"^# Use: .*$", f"# Use: python scripts/run.py --config {out.as_posix()}",
                  text, count=1, flags=re.M)

    for name, rules in AREA_FIELDS.items():
        if name in keep:
            continue
        hit = False
        for pattern, repl in rules:
            text, n = re.subn(pattern, repl, text, count=1, flags=re.M)
            hit = hit or n > 0
        if hit:
            cleared.append(name)
        elif old_id != TODO:  # a template already has these marked
            warnings.append(f"'{name}' not found in the source; check it by hand")

    if re.search(r"^\s*source:\s*local\b", text, re.M):
        warnings.append("dem.source is local: set local_path and local_origin for the new area")

    # provenance, after the opening comment block
    lines = text.splitlines()
    i = 0
    while i < len(lines) and lines[i].startswith("#"):
        i += 1
    stamp = [
        f"# cloned_from: {src.as_posix()} ({'template' if old_id == TODO else 'area ' + old_id})",
        f"# cloned_on: {dt.date.today().isoformat()}",
        f"# cloned_by: {TOOL} {TOOL_VERSION}",
        f"# cleared: {', '.join(cleared) or 'nothing'}",
    ]
    text = "\n".join(lines[:i] + stamp + lines[i:]) + "\n"
    return text, cleared, warnings


def clone(src, new_id: str, out=None, force=False, keep=(), check_catalog=True) -> dict:
    """Write the clone and return a summary. Refuses to overwrite unless force."""
    import yaml  # already a pipeline dependency

    src = Path(src)
    text = read(src)
    old_id = area_id_of(text)
    out = Path(out) if out else default_out(src, old_id, new_id)
    if out.exists() and not force:
        raise SystemExit(f"{out} already exists (use --force to overwrite)")

    new_text, cleared, warnings = clone_text(text, new_id, src, out, keep)

    cfg = yaml.safe_load(new_text)  # the clone must still be valid YAML
    if str(cfg.get("area_id")) != new_id:
        raise SystemExit("area_id was not replaced correctly; nothing written")

    row = None
    if check_catalog:
        cat = Path(cfg.get("areas_catalog", "catalogs/areas.csv"))
        if not cat.exists():
            raise SystemExit(f"catalog not found: {cat} (run from the project folder)")
        row = find_area(cat, new_id)
        if row is None:
            raise SystemExit(f"{new_id} is not in {cat}: add its row first (frame, EPSG, title)")

    out.write_text(new_text, encoding="utf-8")
    return {"out": out, "from": old_id, "cleared": cleared, "warnings": warnings,
            "catalog_row": row, "todos": find_todos(new_text)}
