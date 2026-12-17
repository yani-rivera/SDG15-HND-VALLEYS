# SDG15-HND-VALLEYS v0.10.0 — Yearly vegetation indicators and valley setting

**Vegetation indicators** (`workflow.vegetation_indicators: true`; see `config/vegetation_example.yaml`). For each year and season, a median composite of NDVI (greenness) and NDMI (moisture) over clear-sky observations, from Sentinel-2 (10 m, 2017+) and Landsat 8/9 (30 m, 2013+). The two sensors are **parallel series, never merged**: where they overlap, they check each other. Statistics cover the valley floor and each hexagon, plus the NDVI seasonal swing (rainy − dry): pasture swings strongly, tree cover less.
- Imagery comes from Microsoft Planetary Computer STAC (free, no account; `pystac-client`, `planetary-computer`). Only the valley window is read, block by block.
- Composites are cached in `data/raw/vegetation/<area>/` as GeoTIFF plus a JSON record of the STAC query and the exact scene IDs used. They are reused when the settings are unchanged.
- Sentinel-2 offset from processing baseline 04.00 is applied; clouds are masked with SCL (Sentinel-2) or QA_PIXEL (Landsat). A scene that fails to download is skipped and recorded, not fatal.
- Outputs: `vegetation_indicators_valley.csv`, `vegetation_indicators_hex.csv`, `vegetation_metadata.json` and the poster `vegetation_<area>.png` ("The green pulse of the valley floor"; ICF years dotted, low-coverage years hollow).
- Seasons are months within one calendar year (config). Deciduous forest loses leaves in the dry season, so compare the rainy-season and swing panels too.

**Valley setting** (type of valley, part 2). New measures `FLOOR_ENCLOSURE` (share of a ring around the floor that rises at least `rise_m` above it), `FLOOR_SURROUND_RELIEF` and `FLOOR_RING_VALID_FRACTION`. The type label now reads, for example, *elongated, branched, intermontane valley*: intermontane / partly enclosed / open, with thresholds in `geomorphometry.shape.setting`. If the DEM window is too small for the ring, the label says "(ring truncated)".

Tests: `tests/smoke_vegetation.py` (fake scenes, no network: median through clouds, failed scene, archive start, cache reuse, poster) and an updated `tests/smoke_valley_profile.py`. Not tested against live Planetary Computer from the development environment; the first real run should be checked against a few scenes.

### Environment
```
conda env create -f environment.yml     # or: conda env update -f environment.yml --prune
conda activate sdg15-hnd-valleys
```

## Files in this update (cumulative since v0.8.0, includes v0.9.0)
New: `scripts/vegetation.py`, `scripts/veg_sources.py`, `scripts/veg_composite.py`, `scripts/veg_stats.py`, `scripts/veg_poster.py`, `scripts/valley_shape.py`, `scripts/valley_profile.py`, `tests/smoke_vegetation.py`, `tests/smoke_valley_profile.py`, `config/vegetation_example.yaml`, `config/valley_profile_example.yaml`, `catalogs/land_use/use_crosswalk_2024.csv`, `catalogs/land_use/use_classes.csv`, `RELEASE_NOTES_v0.9.0.md`, `RELEASE_NOTES_v0.10.0.md`
Changed: `scripts/run.py`, `scripts/geomorphometry.py`, `scripts/valley_classification.py`, `scripts/valley_summary.py`, `scripts/land_use_change.py`, `scripts/land_use_change_poster.py`, `tests/smoke_land_use_change.py`, `catalogs/land_use/classification_crosswalk.csv`, `catalogs/land_use/README.md`, `README.md`, `CHANGELOG.md`, `VERSION`, `requirements.txt`, `environment.yml`

## First real run
- Update the environment (new packages: scikit-image, pystac-client, planetary-computer).
- Start small: `years: [2023, 2024]`, `series: [sentinel2]`. Check the composites in QGIS and the scene list in the JSON, then widen to all years and both sensors.
- Download size: roughly a few GB for all years and both sensors over the valley window, cached after the first run.
