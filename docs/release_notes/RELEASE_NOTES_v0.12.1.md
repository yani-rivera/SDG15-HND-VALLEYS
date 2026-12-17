# SDG15-HND-VALLEYS v0.12.1 — Run only the time series

`scripts/run_series.py` runs **only vegetation and/or rainfall**, reusing the valley floor and hexagons saved by the newest full run of the area (`output/<area>_*/tanaka_<area>.gpkg`, layers `valley_bottom` and `valley_hexagons`). No DEM, Tanaka or land-use work, so year-by-year satellite downloads take only the download time.

```
python scripts/run_series.py --config config/config_CAT.yaml --only vegetation
python scripts/run_series.py --config config/config_CAT.yaml --only rainfall
python scripts/run_series.py --config config/config_CAT.yaml --valley output/JCAT_<run>/tanaka_JCAT.gpkg
```
- Keep the normal `workflow:` block in the config for full runs; `--only` picks the series phases. `vegetation:` and `rainfall:` settings (years, sensors…) are read from the same config.
- Each series run writes `output/<area>_series_<time>/` with its outputs and a `provenance.json` that records the valley GeoPackage used (path and SHA-256), the config hash and the release version.
- Requires an earlier full run with `valley_delineation` and GPKG export (as in config_CAT).
- Test: `tests/smoke_run_series.py`.

## Files in this update (over v0.12.0)
New: `scripts/run_series.py`, `tests/smoke_run_series.py`, `RELEASE_NOTES_v0.12.1.md`
Changed: `README.md`, `CHANGELOG.md`, `VERSION`
