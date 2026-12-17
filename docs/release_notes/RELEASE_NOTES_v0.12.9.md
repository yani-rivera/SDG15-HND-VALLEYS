# SDG15-HND-VALLEYS v0.12.9 — Reuse composites on a new floor

- `vegetation.composites_from: <GeoPackage>` (or `run_series.py --composites-from <GeoPackage>`): reuse the cached composites made for the floor in that GeoPackage, and compute every statistic on the current floor. Nothing is downloaded in this mode; a season missing from the cache is skipped and listed.
- The share of the current floor covered by the reused composites is printed and recorded in `vegetation_metadata.json` (`composites_from`: source GeoPackage, SHA-256, both floor areas, coverage). Uncovered pixels are left out.
- New shared module `scripts/valley_io.py` (reads `valley_bottom` and `valley_hexagons`).
- Test: `tests/smoke_composites_from.py`.

## Files in this update (over v0.12.8)
New: `scripts/valley_io.py`, `tests/smoke_composites_from.py`, `RELEASE_NOTES_v0.12.9.md`
Changed: `scripts/vegetation.py`, `scripts/run_series.py`, `CHANGELOG.md`, `VERSION`

## For JCAT
python scripts/run_series.py --config config/config_JCATnew.yaml --only vegetation \
    --valley output/<new 727 km2 run>/tanaka_JCAT.gpkg \
    --composites-from output/JCAT_20261215T191136Z/tanaka_JCAT.gpkg
