# SDG15-HND-VALLEYS v0.11.0 — Flat-land types

Honduras is mostly mountains; the inventory classifies its **flat land** and what it is used for. "Valley" becomes the main group of a wider set of landform types, each decided from the DEM around the floor:

| Type | Enclosure (ring above) | Drop (ring below) | Regional position | Example |
|---|---|---|---|---|
| Intermontane valley | high | low | low–middle | Juticalpa–Catacamas |
| Highland basin | high | low | high | closed high basin |
| Plateau (meseta) | mixed | clear on some sides | high | Siguatepeque, La Esperanza |
| Partly enclosed valley / open valley or plain | medium / low | low | low | Sula, lower Aguán |
| Coastal plain | low | low | near sea level | Gulf of Fonseca lowlands |

- New measures: `FLOOR_DROP` (share of the local ring at least `rise_m` *below* the floor) and `FLOOR_REGIONAL_POSITION` (share of land within `regional_m`, default 25 km, lower than the floor), plus `FLOOR_REGIONAL_VALID_FRACTION`.
- Rules live in `geomorphometry.shape.landform_types`; the first match wins. They are drafts to be **calibrated on known places** (Juticalpa–Catacamas, Siguatepeque, La Esperanza, Sula, a coastal plain).
- Labels now read `intermontane valley (elongated, branched) · ranching with cropping`. `valley_profile.csv` gains a `landform_type` column.
- **The DEM window must reach about 25 km beyond the floor** for the regional measure. If it doesn't, the type is marked "(DEM window too small: check)". The provisional JCAT window probably needs enlarging.
- Test: `tests/smoke_landform_types.py` (four synthetic terrains, each typed correctly).

## Files in this update (cumulative since v0.8.0: includes v0.9.0 and v0.10.0)
New: `scripts/valley_shape.py`, `scripts/valley_profile.py`, `scripts/vegetation.py`, `scripts/veg_sources.py`, `scripts/veg_composite.py`, `scripts/veg_stats.py`, `scripts/veg_poster.py`, `tests/smoke_landform_types.py`, `tests/smoke_valley_profile.py`, `tests/smoke_vegetation.py`, `config/valley_profile_example.yaml`, `config/vegetation_example.yaml`, `catalogs/land_use/use_crosswalk_2024.csv`, `catalogs/land_use/use_classes.csv`, `RELEASE_NOTES_v0.9.0.md`, `RELEASE_NOTES_v0.10.0.md`, `RELEASE_NOTES_v0.11.0.md`
Changed: `scripts/run.py`, `scripts/geomorphometry.py`, `scripts/valley_classification.py`, `scripts/valley_summary.py`, `scripts/land_use_change.py`, `scripts/land_use_change_poster.py`, `tests/smoke_land_use_change.py`, `catalogs/land_use/classification_crosswalk.csv`, `catalogs/land_use/README.md`, `README.md`, `CHANGELOG.md`, `VERSION`, `requirements.txt`, `environment.yml`

## Calibration runs (suggested)
Run the profile on Juticalpa–Catacamas, Siguatepeque, La Esperanza, Sula and one coastal plain, each with a DEM window reaching ~25 km past the floor. Adjust `landform_types` until each comes out as what it is known to be, and record the final thresholds in the changelog.
