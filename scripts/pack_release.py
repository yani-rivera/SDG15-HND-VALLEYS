"""Pack run outputs into zip parts that each stay under a size limit (default 50 MB), for Zenodo.

    python scripts/pack_release.py --config config/release_pack.yaml
    python scripts/pack_release.py --config config/release_pack.yaml --dry-run      # plan only
    python scripts/pack_release.py --list-runs                                      # what each run holds

Config (see config/release_pack_example.yaml):
  release:
    name: SDG15-HND-VALLEYS_JCAT_v1          # zip names: <name>_part01.zip, _part02.zip, ...
    out_dir: release/JCAT_v1                 # created; must not hold earlier parts
    limit_mb: 50                             # per zip, decimal MB (1 MB = 1,000,000 bytes)
    sources:                                 # folders or files, relative to the project root
      - {path: output/JCAT_20261215T224539Z, as: full_run}
      - {path: output/JCAT_series_20261216T101500Z, as: vegetation_seasonal}
      # satellite composites chosen from the cache index (v0.14.3; see scripts/index_composites.py):
      - {composites: {area: JCAT, sensor: sentinel2, kind: month, years: [2017, 2026], floor: 1a2b3c4d}, as: sentinel2_monthly}
      #   floor: the 8-character floor code, or a run's GeoPackage (its floor's code is computed)
      # or the satellite composites that published runs used (v0.14.2), read from each run's
      # vegetation_metadata.json; each .tif comes with its .json (STAC query and scene IDs):
      - {composites_of: [output/JCAT_20261217T144809Z, output/JCAT_series_20261216T101500Z], sensor: sentinel2, as: sentinel2}
    include: ["*"]                           # glob patterns on file names
    exclude: ["*.gpkg-journal", ".DS_Store", "*.aux.xml"]
    group_by_source: true                    # a part never mixes two sources (false: fill parts across sources)
    max_files: 100                           # files per Zenodo record (parts + 2 manifests); stop if over
    max_record_gb: 50                        # total size per Zenodo record; stop if over

How it works
- Files are taken source by source, in path order, and added to the current part until the next file
  would pass the limit; then a new part starts. With group_by_source each part holds one source only,
  so a downloader can take just the rainfall, or just the monthly vegetation.
- The limit is checked on the size each file will take inside the zip, so every part is guaranteed to stay
  under it: text files (CSV, JSON, SVG, HTML, Markdown) are measured compressed, with the same settings the zip
  uses (v0.14.4); other files (PNG, TIF, GeoPackage, PDF hardly compress) count at their full size plus a margin.
- oversize: alone (v0.14.4) puts a file that is still over the limit in a zip of its own (up to max_alone_mb,
  default 2000) instead of leaving it out; oversize: leave_out (default) lists it and leaves it out.
- A single file larger than the limit cannot go into any part: it is listed as too_large in the
  manifest and on screen, and left out. Reduce it (e.g. a coarser GeoTIFF) or publish it elsewhere.
- Inside each zip, paths are <as>/<path inside the source>, so the folder structure survives.
- Writes <name>_manifest.csv (utf-8-sig: one row per file with part, size, SHA-256) and
  <name>_manifest.json (release version, settings, parts with their size and SHA-256, too_large list).
"""
import argparse
import csv
import fnmatch
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

ZIP_OVERHEAD = 22                       # end of central directory
COMPRESSIBLE = {".csv", ".json", ".svg", ".html", ".md", ".txt", ".geojson", ".xml", ".cff", ".yaml", ".yml"}
LEVEL = 6                               # deflate level used when writing the parts
ENTRY_OVERHEAD = 30 + 46 + 2 * 512      # local + central headers, generous for long names and extras


def sha256(path, block=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(block), b""):
            h.update(chunk)
    return h.hexdigest()


def _matches(name, patterns):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _metadata_of(run):
    """vegetation_metadata.json of a run folder, new layout (vegetation/) or old (run folder)."""
    for p in (run / "vegetation" / "vegetation_metadata.json", run / "vegetation_metadata.json"):
        if p.is_file():
            return p
    return None


def composites_of(root, runs, sensor=None):
    """The composites (and their .json) that these runs used, as recorded in their vegetation metadata.
    Each file once, sorted; a recorded composite that no longer exists stops the packing."""
    root, found = Path(root), {}
    for r in runs:
        run = Path(r) if Path(r).is_absolute() else root / r
        meta = _metadata_of(run)
        if meta is None:
            raise FileNotFoundError(f"composites_of: no vegetation_metadata.json in {r}")
        for c in json.loads(meta.read_text(encoding="utf-8")).get("composites", []):
            if sensor and c.get("sensor") != sensor:
                continue
            tif = Path(c["composite"])
            if not tif.is_absolute():
                tif = root / tif
            if not tif.is_file():                       # recorded on another machine: same place under data/
                parts = tif.parts
                if "data" in parts:
                    alt = root.joinpath(*parts[parts.index("data"):])
                    tif = alt if alt.is_file() else tif
            if not tif.is_file():
                raise FileNotFoundError(f"composites_of: {c['composite']} (used by {r}) not found")
            found[tif.resolve()] = tif
            side = tif.with_suffix(".json")
            if side.is_file():
                found[side.resolve()] = side
    return [found[k] for k in sorted(found)]


def composites_from_index(root, sel, label):
    """Composites chosen from the cache index (current copies only), each with its .json, plus a CSV of
    the chosen index rows written next to the release (returned last, packed as <label>/composites_index.csv)."""
    import tempfile
    from vegetation import cache_index
    root = Path(root)
    if not sel.get("area"):
        raise ValueError("composites: give area (the cache sub-folder, e.g. JCAT)")
    cache = Path(sel.get("cache_dir", "data/raw/vegetation"))
    cache = (cache if cache.is_absolute() else root / cache) / str(sel["area"])
    if not cache.is_dir():
        raise FileNotFoundError(f"composites: no cache at {cache}")
    data = cache_index.write(cache)[1]                  # always fresh: the index follows the cache
    floor = sel.get("floor")
    if floor and str(floor).endswith(".gpkg"):
        g = Path(str(floor))
        floor = cache_index.floor_id_of_gpkg(g if g.is_absolute() else root / g)
    chosen = cache_index.select(data, sel.get("sensor"), sel.get("kind"), sel.get("years"), floor)
    if not chosen:
        raise ValueError(f"composites: nothing in the index matches {sel} (see python scripts/index_composites.py "
                         f"--area {sel['area']})")
    files = []
    for r in sorted(chosen, key=lambda r: (r["sensor"], int(r["year"]), r["period"])):
        tif = cache / r["file"]
        files += [tif] + ([tif.with_suffix(".json")] if tif.with_suffix(".json").is_file() else [])
    idx = Path(tempfile.mkdtemp()) / "composites_index.csv"
    with idx.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cache_index.COLUMNS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in cache_index.COLUMNS} for r in chosen)
    return files + [idx]


def collect(root, sources, include, exclude):
    """[(source_label, file_path, arcname, size)] in a stable order."""
    out, seen = [], set()
    for src in sources:
        if "composites" in src:                         # v0.14.3: chosen from the cache index
            label = str(src.get("as") or "composites")
            for f in composites_from_index(root, src["composites"], label):
                if f.name != "composites_index.csv" and (not _matches(f.name, include) or _matches(f.name, exclude)):
                    continue
                arc = f"{label}/{f.name}"
                if arc in seen:
                    raise ValueError(f"two files would share the name {arc} inside the release; give sources distinct 'as'")
                seen.add(arc)
                out.append((label, f, arc, f.stat().st_size))
            continue
        if "composites_of" in src:                      # v0.14.2: composites the listed runs used
            runs = src["composites_of"] if isinstance(src["composites_of"], list) else [src["composites_of"]]
            label = str(src.get("as") or "composites")
            for f in composites_of(root, runs, src.get("sensor")):
                if not _matches(f.name, include) or _matches(f.name, exclude):
                    continue
                arc = f"{label}/{f.name}"
                if arc in seen:
                    raise ValueError(f"two files would share the name {arc} inside the release")
                seen.add(arc)
                out.append((label, f, arc, f.stat().st_size))
            continue
        p = Path(src["path"])
        p = p if p.is_absolute() else Path(root) / p
        label = str(src.get("as") or p.name)
        if not p.exists():
            raise FileNotFoundError(f"release.sources: {src['path']} not found")
        files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file())
        for f in files:
            if not _matches(f.name, include) or _matches(f.name, exclude):
                continue
            rel = f.name if p.is_file() else f.relative_to(p).as_posix()
            arc = f"{label}/{rel}"
            if arc in seen:
                raise ValueError(f"two files would share the name {arc} inside the release; give sources distinct 'as'")
            seen.add(arc)
            out.append((label, f, arc, f.stat().st_size))
    return out


def packed_size(path, size):
    """Bytes the file will take inside a part: text measured with the zip's own deflate settings (exact),
    anything else its size plus deflate's worst-case growth."""
    import zlib
    if Path(path).suffix.lower() not in COMPRESSIBLE:
        return size + size // 1000 + 64
    c = zlib.compressobj(LEVEL, zlib.DEFLATED, -15)
    n = 0
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            n += len(c.compress(chunk))
    return n + len(c.flush())


def plan(files, limit_bytes, group_by_source=True, packed=None, oversize="leave_out", max_alone_bytes=2_000_000_000):
    """Assign files to parts. Returns (parts, too_large): parts = [[(label, path, arc, size), ...], ...].
    packed: {arc: bytes inside the zip}; without it, the file size is used (the safe upper bound for text).
    oversize 'alone': a file over the limit gets a part of its own (up to max_alone_bytes)."""
    parts, too_large = [], []
    cur, cur_size, cur_label = [], ZIP_OVERHEAD, None
    for item in files:
        label, _, arc, size = item
        need = (packed or {}).get(arc, size) + ENTRY_OVERHEAD + len(arc.encode("utf-8")) * 2
        if need + ZIP_OVERHEAD > limit_bytes:
            if oversize == "alone" and need + ZIP_OVERHEAD <= max_alone_bytes:
                if cur:
                    parts.append(cur)
                    cur, cur_size, cur_label = [], ZIP_OVERHEAD, None
                parts.append([item])
            else:
                too_large.append(item)
            continue
        new_source = group_by_source and cur and label != cur_label
        # start a new part when the file does not fit, or (group_by_source) when a new source begins
        if cur and (cur_size + need > limit_bytes or new_source):
            parts.append(cur)
            cur, cur_size = [], ZIP_OVERHEAD
        cur.append(item)
        cur_size += need
        cur_label = label
    if cur:
        parts.append(cur)
    return parts, too_large


def write(parts, out_dir, name):
    out_dir = Path(out_dir)
    records, rows = [], []
    width = max(2, len(str(len(parts))))
    for i, part in enumerate(parts, 1):
        zpath = out_dir / f"{name}_part{i:0{width}d}.zip"
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for label, f, arc, size in part:
                z.write(f, arc)
                rows.append([zpath.name, arc, label, size, sha256(f)])
        records.append({"file": zpath.name, "bytes": zpath.stat().st_size, "sha256": sha256(zpath),
                        "files": len(part), "sources": sorted({p[0] for p in part})})
        print(f"  {zpath.name}: {len(part)} files, {zpath.stat().st_size / 1e6:.1f} MB")
    return records, rows


def describe_run(run):
    """One line about a run folder: layout, vegetation (kind, sensors, years, composites), rain, size."""
    meta = _metadata_of(run)
    size = sum(f.stat().st_size for f in run.rglob("*") if f.is_file())
    themes = ("records", "terrain", "valley", "land_use", "vegetation", "rain")
    bits = ["v0.14 layout" if any((run / t).is_dir() for t in themes) else "flat layout"]
    if meta:
        m = json.loads(meta.read_text(encoding="utf-8"))
        comps = m.get("composites", [])
        seasons = {str(c.get("season")) for c in comps}
        kind = "monthly" if seasons and all(x.startswith("m") and x[1:].isdigit() for x in seasons) else "seasonal"
        for sensor in sorted({c.get("sensor") for c in comps}):
            ys = sorted({int(c["year"]) for c in comps if c.get("sensor") == sensor})
            n = sum(1 for c in comps if c.get("sensor") == sensor)
            span = (str(ys[0]) if len(ys) == 1 else f"{ys[0]}-{ys[-1]}" if len(ys) == ys[-1] - ys[0] + 1
                    else ",".join(map(str, ys)))
            bits.append(f"{kind} {sensor} {span} ({n} composites)")
    if any(run.glob("**/rainfall_monthly_valley.csv")):
        bits.append("rain")
    if any(run.glob("**/tanaka_*.gpkg")):
        bits.append("full run")
    return f"{run.name:<34} {size / 1e6:>9.1f} MB  " + " · ".join(bits)


def list_runs(root):
    out = Path(root) / "output"
    if not out.is_dir():
        sys.exit(f"no output/ folder in {root}")
    for run in sorted(p for p in out.iterdir() if p.is_dir()):
        print(describe_run(run))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list-runs", action="store_true", help="list what each output/ run holds, then stop")
    ap.add_argument("--config")
    ap.add_argument("--dry-run", action="store_true", help="show the parts without writing anything")
    args = ap.parse_args(argv)
    if args.list_runs:
        list_runs(SCRIPTS.parent)
        return
    if not args.config:
        ap.error("--config is required (or --list-runs)")

    from tanaka_pipeline.config import load_config, resolve
    from tanaka_pipeline.provenance import _release_version
    cfg = load_config(args.config)
    rel = cfg.get("release") or {}
    for i, src in enumerate(rel.get("sources") or []):
        if not isinstance(src, dict) or not ("path" in src or "composites_of" in src or "composites" in src):
            sys.exit(f"release.sources[{i}]: give path:, composites: or composites_of:")
    for key in ("name", "out_dir", "sources"):
        if not rel.get(key):
            sys.exit(f"release.{key} is required (see config/release_pack_example.yaml)")
    limit_mb = float(rel.get("limit_mb", 50))
    if limit_mb <= 0:
        sys.exit("release.limit_mb must be positive")
    limit = int(limit_mb * 1_000_000)
    root = cfg["_project_root"]
    try:
        files = collect(root, rel["sources"], rel.get("include", ["*"]),
                        rel.get("exclude", ["*.gpkg-journal", ".DS_Store", "*.aux.xml"]))
    except (FileNotFoundError, ValueError) as e:
        sys.exit(f"Nothing packed: {e}")
    oversize = str(rel.get("oversize", "leave_out"))
    if oversize not in ("leave_out", "alone"):
        sys.exit("release.oversize must be leave_out or alone")
    text = [f for f in files if Path(f[1]).suffix.lower() in COMPRESSIBLE]
    if text:
        print(f"measuring {len(text)} text files compressed ({sum(f[3] for f in text) / 1e6:.0f} MB) ...", flush=True)
    packed = {arc: packed_size(path, size) for _, path, arc, size in files}
    parts, too_large = plan(files, limit, bool(rel.get("group_by_source", True)), packed, oversize,
                            int(float(rel.get("max_alone_mb", 2000)) * 1_000_000))
    total = sum(f[3] for f in files)
    zipped = sum(packed[f[2]] for p in parts for f in p)
    alone = [p for p in parts if len(p) == 1 and packed[p[0][2]] + ENTRY_OVERHEAD + ZIP_OVERHEAD > limit]
    print(f"{len(files)} files, {total / 1e6:.1f} MB ({zipped / 1e6:.1f} MB zipped) -> {len(parts)} parts of at most "
          f"{limit_mb:g} MB" + (f", {len(alone)} larger file(s) in a part of their own" if alone else ""))
    max_files = int(rel.get("max_files", 100))
    max_gb = float(rel.get("max_record_gb", 50))
    n_upload = len(parts) + 2                      # parts + manifest CSV + manifest JSON
    problems = []
    if n_upload > max_files:
        problems.append(f"{n_upload} files to upload (parts + 2 manifests) but a Zenodo record holds {max_files}: "
                        f"raise limit_mb, or split the sources over two records (two configs)")
    if total > max_gb * 1e9:
        problems.append(f"{total / 1e9:.1f} GB in total but a Zenodo record holds {max_gb:g} GB: split over records")
    for msg in problems:
        print("  ZENODO LIMIT:", msg)
    if problems and not args.dry_run:
        sys.exit("Nothing written: fix the Zenodo limits above first (see --dry-run).")
    for label, f, arc, size in too_large:
        print(f"  TOO LARGE, left out: {arc} ({size / 1e6:.1f} MB, {packed[arc] / 1e6:.1f} MB zipped)"
              + ("" if oversize == "alone" else "; oversize: alone would give it a part of its own"))
    if args.dry_run:
        for i, part in enumerate(parts, 1):
            own = " — on its own" if part in alone else ""
            print(f"  part {i:02d}: {len(part)} files, about {sum(packed[p[2]] for p in part) / 1e6:.1f} MB zipped "
                  f"({', '.join(sorted({p[0] for p in part}))}){own}")
        return 0
    out_dir = resolve(cfg, rel["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    if any(out_dir.glob(f"{rel['name']}_part*.zip")):
        sys.exit(f"{out_dir} already holds parts named {rel['name']}_part*.zip; use a new out_dir or name")
    records, rows = write(parts, out_dir, rel["name"])
    big = [r for r, p in zip(records, parts) if r["bytes"] > limit and p not in alone]
    if big:                                        # cannot happen with the size rule above; checked anyway
        sys.exit(f"parts over the limit: {[r['file'] for r in big]}")
    for label, f, arc, size in too_large:
        rows.append(["", arc, label, size, sha256(f)])
    with open(out_dir / f"{rel['name']}_manifest.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["part", "path_in_release", "source", "bytes", "sha256"])
        w.writerows(rows)
    manifest = {"name": rel["name"], "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "release_version": _release_version(root), "config": str(args.config), "limit_mb": limit_mb,
                "zenodo_limits": {"max_files": max_files, "max_record_gb": max_gb, "files_to_upload": n_upload},
                "sources": rel["sources"], "parts": records,
                "too_large": [{"path": a, "bytes": s} for _, _, a, s in too_large],
                "note": "sizes in bytes; part names in the CSV are empty for files left out as too large"}
    (out_dir / f"{rel['name']}_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                                          encoding="utf-8")
    print(f"Done: {len(records)} parts and the manifest in {out_dir}")
    return 1 if too_large else 0


if __name__ == "__main__":
    sys.exit(main())
