# SDG15-HND-VALLEYS v0.7.0 — Methane context

Enable `workflow.methane: true` (needs `valley_delineation`) and add a `methane:` block — see `config/methane_example.yaml`. You download the rasters; the pipeline never fetches them. Each source must state `obtained_from` and `downloaded`, and its SHA-256 is recorded.

- **Emissions** (bottom-up grids such as EDGAR sectors): each source pixel is reprojected and intersected exactly with the valley floor; values are converted to t CH₄/yr assuming uniform emission within the pixel. Sectors are summed per dataset and year; a `sector: total` grid is reported, never added.
- **Columns** (satellite XCH₄, e.g. TROPOMI period means you prepared): overlap-weighted mean over the valley and a surrounding ring (`ring_km`). This describes regional air, not emissions from the valley.
- Valley level only. Source pixels (≈5–11 km) are far larger than the 250 m hexagons, so no hexagon statistics are produced. Rows are flagged `valley_smaller_than_4_source_pixels` and `low_valid_coverage` where relevant.
- Outputs: `methane_emissions.csv`, `methane_columns.csv`, `methane_pixels.csv` (every touching pixel, with overlap areas), `methane_metadata.json`, `methane_<area>.png`, and the GPKG layer `methane_source_pixels`. CSVs are utf-8-sig.
- NetCDF is read through GDAL (`variable:`). Grids on 0–360° longitudes and south-up grids are rejected with a message; shift or flip them first.
- Test: `MPLBACKEND=Agg python tests/smoke_methane.py` (synthetic rasters; checks the unit conversion against a hand calculation).

## Files in this update
New: `scripts/methane.py`, `scripts/methane_poster.py`, `tests/smoke_methane.py`, `config/methane_example.yaml`, `RELEASE_NOTES_v0.7.0.md`
Changed: `scripts/run.py` (three small hooks), `README.md`, `CHANGELOG.md`, `VERSION`, `requirements.txt` (pyproj, already a rasterio dependency)

## Known limits
- Not validated on real EDGAR or TROPOMI files yet; first live run should be checked against the per-pixel CSV.
- Emissions inherit the grid's spatial disaggregation (EDGAR uses proxies such as population and livestock maps).
- XCH₄ differences of a few ppb are within typical retrieval noise; treat them as context.
