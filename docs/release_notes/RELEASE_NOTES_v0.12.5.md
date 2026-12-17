# SDG15-HND-VALLEYS v0.12.5 — Year-round vegetation curves

- When every season is a single month (m01…m12), the vegetation poster switches to "The green year of the valley floor": one line per year, January–December, NDVI and NDMI, per sensor; hollow markers for cloudy months. Year colours from `render.posters.vegetation.year_colormap` (default viridis, pale end avoided).
- Monthly composites are cached separately from dry/wet; both can coexist. Example in `config/vegetation_example.yaml`.
- Test: `tests/smoke_vegetation_monthly.py` (synthetic valley year; late green-up detected).

## Files in this update (over v0.12.4)
Changed: `scripts/veg_poster.py`, `scripts/vegetation.py`, `config/vegetation_example.yaml`, `CHANGELOG.md`, `VERSION`
New: `tests/smoke_vegetation_monthly.py`, `RELEASE_NOTES_v0.12.5.md`

## Running a monthly series next to the seasonal one
Make a copy of the config (e.g. `config/config_CAT_monthly.yaml`) with the monthly `vegetation:` block, then
`python scripts/run_series.py --config config/config_CAT_monthly.yaml --only vegetation`.
