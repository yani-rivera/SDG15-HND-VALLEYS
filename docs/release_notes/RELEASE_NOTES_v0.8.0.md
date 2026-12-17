# SDG15-HND-VALLEYS v0.8.0 — Harmonized land-cover change

Enable `workflow.land_use_change: true` with `land_use_icf` and at least two ICF years; see `config/land_use_change_example.yaml`. Each year's native classes are mapped to the common groups in `catalogs/land_use/classification_crosswalk.csv`, and every year is then compared on the same 10 m valley grid.

- **Minimum patch** (`mmu_ha`, default suggestion 0.5 ha like the 2014 map) is applied to every year alike, so speckle in the 2024 product is not counted as change. Set `null` to compare raw pixels.
- **Outputs:** `land_use_groups_<year>.tif`, `land_use_groups.csv` (km² and % per group and year), `land_use_transitions_<a>_<b>.csv` for consecutive years and first→last, `land_use_key_change_<first>_<last>.tif`, `land_use_groups_hex.csv` and `land_use_change_hex.csv` (percentage-point change per hexagon), `land_use_change_flags.csv`, `land_use_change_metadata.json` and the poster `land_use_change_<area>.png`. CSVs are utf-8-sig.
- **Flags:** connected patches of highlighted transitions of at least `flag_min_ha` are listed with coordinates and `imagery_check: pending`. Check them against imagery before reporting (e.g. the large 2024 water patch in JCAT).
- **Limits:** the crosswalk is a draft (`proposed_review_required`) and its status is written into every raster, CSV set and poster. AGR_PAS joins pasture and crops, so pasture alone cannot be compared before 2024. The metadata lists groups present in only some years (e.g. OTHER = scattered trees before 2024, SAN = river sand bars in 2024), because those change by definition.
- **Also fixed:** `land_use.py` now reads catalogues and writes CSVs as utf-8-sig (accents were unsafe on Windows). The land-use and spatial-grid posters read their version from `VERSION` instead of a hardcoded v0.6.4.
- Provenance now also records `release_version` from the VERSION file (the config's `project.version` was stale in JCAT: 0.5.0). The runner prints a note when they differ.
- Unknown workflow switches: ignored with a note while false, stop the run if switched on (a typo can no longer silently skip a phase).
- **Test:** `MPLBACKEND=Agg python tests/smoke_land_use_change.py` (synthetic rasters, real catalogues).

## Files in this update (cumulative since v0.6.4, includes v0.7.0 methane)
New: `scripts/land_use_change.py`, `scripts/land_use_change_poster.py`, `scripts/methane.py`, `scripts/methane_poster.py`, `tests/smoke_land_use_change.py`, `tests/smoke_methane.py`, `config/land_use_change_example.yaml`, `config/methane_example.yaml`, `RELEASE_NOTES_v0.7.0.md`, `RELEASE_NOTES_v0.8.0.md`
Changed: `scripts/run.py`, `scripts/tanaka_pipeline/provenance.py`, `scripts/land_use.py`, `scripts/spatial_grid.py`, `README.md`, `CHANGELOG.md`, `VERSION`, `requirements.txt`
Not included: `catalogs/land_use/` (unchanged; you already have it)

## Known limits
- Not yet run on the real JCAT rasters; the first run should be checked against the transition CSVs.
- The result describes changes between ICF products. Separating real change from product differences needs the imagery checks and, later, the Sentinel-2 classification (`land_use_satellite`).
