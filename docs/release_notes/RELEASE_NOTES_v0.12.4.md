# SDG15-HND-VALLEYS v0.12.4 — Source notes for satellite data

- `vegetation.source_notes`: known problems at the data source, per sensor/year/season ('*' = any). Shown in `vegetation_indicators_valley.csv` (new `source_note` column, `source_note` flag), in `vegetation_metadata.json`, and on the poster (× marker plus the note text).
- Example config carries the USGS notice on delayed Landsat 8/9 Level-2 products after 11 Oct 2026 (affects the Landsat 2026 rainy season).
- No change to composites or cache keys.

## Files in this update (over v0.12.3)
Changed: `scripts/vegetation.py`, `scripts/veg_poster.py`, `config/vegetation_example.yaml`, `tests/smoke_vegetation.py`, `CHANGELOG.md`, `VERSION`
New: `RELEASE_NOTES_v0.12.4.md`

Copy the `source_notes` block from the example into config_CAT.yaml. When the delayed scenes are available, delete `data/raw/vegetation/JCAT/landsat_2026_wet.tif` and `.json`, rerun, and update or remove the note.
