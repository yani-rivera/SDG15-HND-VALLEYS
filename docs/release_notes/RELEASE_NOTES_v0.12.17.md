# SDG15-HND-VALLEYS v0.12.17 — Every source cited

**Type: partial UPDATE** — merge these files into your v0.12.16 project, then add `land_use.origins` to your
configs (step 2), or the full run stops at the ICF step.

## What it does
- Every run (full and series) writes **`data_sources.csv`** (utf-8-sig) and **`DATA_SOURCES.md`** into its
  folder: each dataset the run used, with the citation, link, licence, credit line, date obtained and what it
  was used for; then the events, known changes and source notes with their sources. Only what the run used.
- The **run report** prints the same list under "Data sources".
- Public datasets live in `catalogs/sources/data_sources.csv`:
  - Copernicus DEM GLO-30 (credit line as on the posters);
  - Copernicus Sentinel-2 L2A ("Contains modified Copernicus Sentinel data 2017–2026");
  - Landsat 8–9 Collection 2 Level-2 (USGS, public domain);
  - Microsoft Planetary Computer (access platform);
  - CHIRPS v3.0 (public domain; data doi:10.15780/G2JQ0P and the 2026 Scientific Data paper doi:10.1038/s41597-026-07096-4);
  - OpenStreetMap roads (ODbL).
  You can edit the wording there.
- **Local files must say where they came from** (your FAIR rule): the ICF maps now need `land_use.origins`,
  with `url` and `obtained` per year. Without them the run stops before any work, naming the missing years.

## Steps
1. Copy the files from this zip over the project.
2. In `config_JCAT_full.yaml` (and any config with `land_use_icf: true`), add under `land_use:`:
   ```yaml
     origins:
       2014: {url: "<where you got it>", obtained: "<date>", license: "<ICF terms>", credit: "ICF, Honduras"}
       2018: {url: "<...>", obtained: "<...>", credit: "ICF, Honduras"}
       2024: {url: "<...>", obtained: "<...>", credit: "ICF, Honduras"}
   ```
3. Tests: `for t in tests/smoke_*.py; do MPLBACKEND=Agg python "$t" || echo "FAILED: $t"; done`

## Check before the release
- **Locator boundaries:** your config names "OCHA COD-AB Honduras" but the URL is a geoBoundaries file
  (gbOpen HND ADM1). Name the dataset you actually downloaded, with its licence.
- **ICF terms:** confirm whether derived ICF rasters may be redistributed; if unclear, publish the CSVs and posters only.

## Files in this update (over v0.12.16)
New: `catalogs/sources/data_sources.csv`, `scripts/data_sources.py`, `tests/smoke_data_sources.py`,
`docs/release_notes/RELEASE_NOTES_v0.12.17.md`
Changed: `scripts/run.py`, `scripts/run_series.py`, `scripts/land_use.py`, `scripts/tanaka_pipeline/report.py`,
`config/land_use_change_example.yaml`, `README.md`, `CHANGELOG.md`, `CITATION.cff`, `VERSION`
