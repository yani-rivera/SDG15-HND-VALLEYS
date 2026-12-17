"""Clone a map config for a new area, or check that a config is ready to run.

  python scripts/clone_config.py --from config/config_cream_AGN.yaml --to VSU
  python scripts/clone_config.py --from config/template_cream.yaml --to GMC
  python scripts/clone_config.py --check config/config_cream_VSU.yaml

Shared style settings are copied. Settings that only fit one area (extra floor levels,
profile line, coast or inland) become __TODO__ and must be filled before run.py
will use the config. The frame, EPSG and title come from catalogs/areas.csv.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tanaka_pipeline.clone import AREA_FIELDS, TOOL, TOOL_VERSION, clone, find_todos, read  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="src", help="config or template to copy")
    p.add_argument("--to", dest="new_id", help="new area code, as in catalogs/areas.csv")
    p.add_argument("--out", help="output path (default: source name with the new code)")
    p.add_argument("--keep", nargs="*", default=[], choices=sorted(AREA_FIELDS),
                   help="area settings to copy instead of clearing")
    p.add_argument("--force", action="store_true", help="overwrite an existing config")
    p.add_argument("--no-catalog-check", action="store_true", help="skip the catalog lookup")
    p.add_argument("--check", metavar="CONFIG", help="list settings still to fill, then exit")
    p.add_argument("--version", action="version", version=f"{TOOL} {TOOL_VERSION}")
    a = p.parse_args(argv)

    if a.check:
        todos = find_todos(read(a.check))
        if not todos:
            print(f"{a.check}: ready to run")
            return 0
        print(f"{a.check}: {len(todos)} setting(s) to fill")
        for n, s in todos:
            print(f"  line {n}: {s}")
        return 1

    if not (a.src and a.new_id):
        p.error("use --from and --to, or --check")

    r = clone(a.src, a.new_id, a.out, a.force, a.keep, not a.no_catalog_check)
    print(f"wrote {r['out']}  (from {'template' if r['from'] == '__TODO__' else r['from']})")
    if r["catalog_row"]:
        print("  catalog: " + ", ".join(f"{k}={v}" for k, v in r["catalog_row"].items()))
    for w in r["warnings"]:
        print(f"  warning: {w}")
    if r["todos"]:
        print("  fill these before running:")
        for n, s in r["todos"]:
            print(f"    line {n}: {s}")
    print("  also check: resolution, interval and smoothing for the frame size; "
          "labels.max; comments that name the old area")
    return 0


if __name__ == "__main__":
    sys.exit(main())
