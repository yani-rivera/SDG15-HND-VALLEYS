# SDG15-HND-VALLEYS v0.9.0 — Valley profile: type and use

Each valley's inventory record now starts with two items, written to `valley_profile.csv`:

1. **Type of valley (shape).** New centreline measures in `valley_metrics.csv`, alongside the unchanged rectangle ones: `FLOOR_CENTERLINE_LENGTH`, `FLOOR_MEAN_WIDTH`, `FLOOR_ELONGATION_CL` (length ÷ width along the bends) and `FLOOR_ARM_COUNT` (3+ = branched). The shape label (elongated / oval / basin, plus branched) uses thresholds in `geomorphometry.shape`. On a bending or branched floor the rectangle measure `FLOOR_ELONGATION` understates elongation (test: 2.4 : 1 by rectangle vs 7.6 : 1 by centreline). Geological origin (alluvial, fault-controlled) is not inferred.
2. **Use.** 2024 ICF classes are mapped to uses (`catalogs/land_use/use_crosswalk_2024.csv`) and scored against the rules in `valley_profile.use_types`. The output is the main use, a secondary use and a clarity margin in percentage points. 2024 is the only year that separates pasture from crops.

The example label is *elongated, branched valley · ranching with cropping*. All labels have status `automatic_draft` until reviewed. Enable with `workflow.valley_profile: true`; see `config/valley_profile_example.yaml`.

Also in this release:
- **Crosswalk revised (agreed 2026-12-15):** scattered trees in 2014 and 2018 → AGR_PAS, and 2024 sand bars → WAT. Revised rows are marked `revised_2026-12-15`.
- **Known changes:** `land_use_change.known_changes` labels flagged patches (e.g. Patuca III reservoir) and reports their area and what they replaced in `land_use_change_known.csv`, kept apart from land-use change.
- `land_use_groups.csv` adds `area_km2_no_mmu` and `pct_valid_no_mmu`, to see what the minimum patch removes (e.g. small settlements).
- Change poster: tighter legend row and a stronger settlement colour; known changes appear in the footer.
- `valley_metrics.csv` and `valley_assessments.csv` are now written as utf-8-sig.
- New dependency: scikit-image (pip/conda, any OS).
- Tests: `tests/smoke_valley_profile.py`, plus known-change and unfiltered-area checks in `tests/smoke_land_use_change.py`.

## Files in this update (since v0.8.0)
New: `scripts/valley_shape.py`, `scripts/valley_profile.py`, `tests/smoke_valley_profile.py`, `config/valley_profile_example.yaml`, `catalogs/land_use/use_crosswalk_2024.csv`, `catalogs/land_use/use_classes.csv`, `RELEASE_NOTES_v0.9.0.md`
Changed: `scripts/run.py`, `scripts/geomorphometry.py`, `scripts/valley_classification.py`, `scripts/valley_summary.py`, `scripts/land_use_change.py`, `scripts/land_use_change_poster.py`, `tests/smoke_land_use_change.py`, `catalogs/land_use/classification_crosswalk.csv`, `catalogs/land_use/README.md`, `README.md`, `CHANGELOG.md`, `VERSION`, `requirements.txt`, `environment.yml`

## Before running
- Install scikit-image in the project environment (`pip install scikit-image` or `conda install -c conda-forge scikit-image`).
- Add the new measures, `valley_profile` and `known_changes` to config_CAT.yaml (see the example), and set `project.version: "0.9.0"`.
- Keep the v0.8.0 run: it is the record of the draft crosswalk. Results will differ because of the crosswalk revision.

## Known limits
- Use labels come from one map (ICF 2024) and draft rules; review before publishing.
- Shape uses the largest floor part only; the number of parts is in valley_metrics_metadata.json.
