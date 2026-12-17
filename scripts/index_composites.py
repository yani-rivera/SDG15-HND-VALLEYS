"""Index the satellite composite cache (v0.14.3): what composites exist, for which floor, sensor and period.

    python scripts/index_composites.py --area JCAT
    python scripts/index_composites.py --area JCAT --floor-of output/JCAT_20261215T191136Z/tanaka_JCAT.gpkg

Rebuilds data/raw/vegetation/<AREA>/composites_index.csv from the .json next to each composite (nothing is
downloaded or changed), then prints one block per floor: sensors, seasonal or monthly, years, how many
composites are current, older copies, and size. --floor-of also prints the floor code of a run's floor,
to use in a release config (composites: {floor: ...}). See scripts/vegetation/cache_index.py for the columns.
"""
import argparse
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from vegetation import cache_index  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--area", required=True, help="area_id, the cache sub-folder (e.g. JCAT)")
    ap.add_argument("--cache-dir", default="data/raw/vegetation", help="relative to the project root")
    ap.add_argument("--floor-of", help="a run's GeoPackage: print the floor code of its valley floor")
    args = ap.parse_args(argv)
    root = SCRIPTS.parent
    cache = Path(args.cache_dir)
    cache = (cache if cache.is_absolute() else root / cache) / args.area
    if not cache.is_dir():
        sys.exit(f"no composite cache at {cache}")
    path, data = cache_index.write(cache)
    print(f"{len(data)} composites indexed -> {path.relative_to(root) if path.is_relative_to(root) else path}")
    for line in cache_index.summary(data):
        print(line)
    if args.floor_of:
        g = Path(args.floor_of)
        print(f"floor of {args.floor_of}: {cache_index.floor_id_of_gpkg(g if g.is_absolute() else root / g)}")


if __name__ == "__main__":
    main()
