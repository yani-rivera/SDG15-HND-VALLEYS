# Changelog

Short history, newest first. Full notes for each version (files changed, how to merge, tests) are in
`docs/release_notes/RELEASE_NOTES_v<version>.md`.

# v0.14.4 — Packing large files

- `pack_release.py` measures text files (CSV, JSON, SVG, HTML, Markdown) as they will be inside the zip, with the zip's own deflate settings, so large CSVs that compress well (the hexagon tables) fit in normal parts. Other files count at full size plus a margin. Every normal part still stays under the limit.
- `oversize: alone` (with `max_alone_mb`, default 2000): a file still over the limit gets a zip of its own instead of being left out. Default stays `leave_out`; the dry-run says which files would need it.
- The dry-run shows sizes as zipped; a missing source or an empty selection stops with one plain line, without a Python traceback.
- New test `smoke_pack_oversize.py`.

# v0.14.3 — The composite cache keeps its own index

- `data/raw/vegetation/<AREA>/composites_index.csv` (utf-8-sig): one row per composite (sensor, year, period, seasonal/monthly, floor code and bounds, request code, scenes found/used/failed, date made, period end, complete, current or older copy, size). Rebuilt from the `.json` next to each composite, so it never depends on run folders.
- `scripts/index_composites.py --area JCAT [--floor-of <gpkg>]`: rebuilds the index and prints one block per floor (sensors, seasonal/monthly, years, current composites, older copies, GB).
- Every vegetation run updates the index of its cache.
- `pack_release.py`: a source can be `composites: {area, sensor, kind, years, floor}`; floor is a floor code or a run's GeoPackage. Current copies only, each with its `.json`, plus the chosen index rows as `composites_index.csv`.
- New module `scripts/vegetation/cache_index.py`; new test `smoke_composites_index.py`.

# v0.14.2 — Packing the satellite composites

- `pack_release.py`: a source can be `composites_of: [runs]` (optionally `sensor:`): it packs exactly the composites those runs used, read from their `vegetation_metadata.json` (v0.14 or older layout), each with its `.json`; a recorded composite that is missing stops the packing.
- `pack_release.py --list-runs`: one line per run folder (layout, full run, seasonal or monthly vegetation per sensor and years, rain, size).
- Packing examples: `release_pack_analysis_example.yaml` and `release_pack_composites_example.yaml` (one config per Zenodo record); no `YYYY…` placeholders.
- New test: `smoke_pack_composites.py`.

# v0.14.1 — Small fixes from the first real run

- The run folder's README.md no longer lists hidden files (macOS `.DS_Store`). The release packer already left them out.
- The scientific profiles poster is written in every format in `render.formats` (PNG and SVG), like the other posters.

# v0.14.0 — Organized by theme

- Scripts in theme folders: `common/`, `valley/`, `land_use/`, `vegetation/`, `rain/`, beside `tanaka_pipeline/`. The commands (`run.py`, `run_series.py`, `pack_release.py`, `clone_config.py`) stay at the top of `scripts/`; your commands do not change. Delivered as a FULL replacement of `scripts/` and `tests/`.
- Run folders by theme: `records/`, `terrain/`, `valley/`, `land_use/`, `vegetation/`, `rain/`, `checks/`, with posters in `en/` and `es/` inside each, and a `README.md` index at the top. One module holds the layout (`common/paths.py`).
- Earlier runs (flat layout) are still read: `run_series.py` finds their GeoPackage; `composites_from` keeps working.
- The viewer's "Data files" links follow the files into their theme folders (still relative paths only, never a URL).
- Scientific profiles poster in both languages (`name_es`); profile CSVs now UTF-8 with BOM like every other CSV.
- Run IDs in valley_metrics, valley_profile and valley_assessments come from the run folder, not the theme folder.
- New test: a complete offline run of `run.py` in two languages (layout, records, viewer links). It caught a name clash that would have stopped the report.
- Removed `tanaka_pipeline/legendold.py` (unused).
- Code licence: MIT (`LICENSE`); `CITATION.cff` version 0.14.0 with `license: MIT`. Maps and data stay CC BY 4.0.

# v0.13.0 — Posters in Spanish

- `render.languages: [en, es]`: vegetation (seasonal and monthly), green calendar, change maps and rain posters are drawn in each language (folders `en/`, `es/`; English names unchanged).
- New `catalogs/labels/labels.csv` (every poster word, English and Spanish) and `scripts/i18n.py`. Events take `label_es`; areas take `title_es` / `subtitle_es`; optional decimal comma.
- Methane removed from this project (scripts, example config, test). It becomes a separate project, methane with wind. `workflow.methane: true` stops with a clear message.
- Land-use posters in Spanish: ICF land use (class names as ICF published them), land-use change, spatial grid. Harmonized groups and use classes get `label_es`; known changes take `name_es`.
- Posters in one folder per language (`en/`, `es/`) when two languages are on; `render.language_folders: false` keeps them flat.
- Tanaka map poster in Spanish (`es/tanaka_<AREA>_terrain.png`): title, colour scale, profile titles (`name_es`), axes, notes, summary panel.
- `config/config_template_all_options.yaml`: every option with a working default and a comment, no placeholders; `run.py --check` checks a config without downloading anything.
- Tanaka map signature: the logo (in the map corner and in the footer) is now the size set in `logo_height_in` at any dpi; before, it grew with the dpi (about 4× at 300 dpi).
- Run report, credits: the locator boundaries are credited once (no longer repeated in the elevation line, no "Boundaries: Boundaries:"), and the software line says plainly when no licence has been chosen.
- Summary panel on the Tanaka map: ° instead of "degree", rounding per unit (356 m, 90.0 km, 1.8°), labels from the catalogue, and a type line: your approved wording, or the type from the pipeline's own landform rules (the same as `valley_profile.csv`), marked pending review.

# v0.12.17 — Every source cited

- New `catalogs/sources/data_sources.csv` and `scripts/data_sources.py`: each run writes `data_sources.csv` and `DATA_SOURCES.md` (citation, link, licence, credit line, date obtained) for every dataset it used, plus the sources of its events, known changes and source notes. The run report prints the same list.
- ICF land-use maps now need their origin (`land_use.origins`: url and obtained, per year); the run stops early without it.

# v0.12.16 — Correct "How to cite"

- New `CITATION.cff` (author, ORCID, title, version). The run report and the viewer read it.
- "How to cite" takes the version from `VERSION` (the release that ran) and never falls back to the map engine's title or version ("Illuminated contour pipeline 1.4.4").

# v0.12.15 — Every poster signed, roomier titles

- The spatial grid, ICF land-use and scientific-profile posters now carry the signature (logo + name) like the others.
- More space between title, subtitle and place on the vegetation (seasonal, monthly), green calendar and rain posters; the rain poster shows the place line too.

# v0.12.14 — Release packer

- `scripts/pack_release.py`: packs run outputs into zip parts of at most `limit_mb` (default 50 MB), one source per part, with a manifest (CSV + JSON, SHA-256 of every file and part). Files over the limit are listed, never split. Stops before writing if the release would pass Zenodo's per-record limits (100 files, 50 GB).

# v0.12.13 — Tidy-up

- Release and merge notes moved from the project root to `docs/release_notes/`.
- Poster footers mention the "month not finished" diamond only when one is actually drawn.

# v0.12.12 — Green calendar, change maps, honest gaps

- Green calendar: years × months grid of the floor median (NDVI, NDMI) for monthly runs, laid out like the rain calendar.
- Change maps (vegetation.change_maps, e.g. [[m08, m09]]): GeoTIFF per year, vegetation_change_valley.csv, poster.
- vegetation.years accepts an explicit list of three or more years.
- Lines break at missing months/years; unfinished months are flagged and their composites rebuilt once the month ends.
- Posters fall back to default colours, formats and dpi; project as plain text no longer stops provenance.

# v0.12.11 — Signature on the chart posters

- `render.signature` (logo + name) now also signs the vegetation, rain, land-use change and methane posters, in a strip added under each poster so it never covers a chart or the footer (new `scripts/poster_sign.py`). Same settings as the Tanaka map; `run_series.py` loads them too.
- Monthly vegetation poster: events listed one per line in a footer sized to fit.

# v0.12.10 — Event layout on the posters

- Vegetation poster: event labels stacked in rows; footer sized to its content.
- Rain poster: storms outlined on the calendar; longer events as bars beside it; events listed in the footer.

# v0.12.9 — Reuse composites on a new floor

- `vegetation.composites_from` / `run_series.py --composites-from`: statistics on the current floor from composites cached for another floor, without download; coverage recorded. New `scripts/valley_io.py`.

# v0.12.8 — Known events on the posters

- Top-level `events:` (source required) on the vegetation and rainfall posters and in their metadata. New `scripts/events.py`.

# v0.12.7 — Composites never overwrite each other

- Composite file names carry a settings hash; files from earlier versions are still reused when their settings match.

# v0.12.6 — Vegetation poster axes

- Whole-year ticks; y-axis decimals that never repeat; single-year titles.

# v0.12.5 — Year-round vegetation curves

- Monthly runs (m01…m12) draw "The green year of the valley floor": one line per year, per sensor.

# v0.12.4 — Source notes for satellite data

- `vegetation.source_notes`: known source problems shown in the CSV, metadata and poster.

# v0.12.3 — Parallel satellite reads

- `vegetation.workers` (default 4); identical results, same cache keys.

# v0.12.2

- `run_series.py --only` loads only the phases asked for.

# v0.12.1 — Run only the time series

- `scripts/run_series.py`: vegetation and/or rainfall only, reusing the saved valley floor; own provenance per run.

# v0.12.0 — When the rain comes

- `workflow.rainfall`: CHIRPS v3.0 monthly rain since 1981 on the valley floor, normals, rain calendar (start/end, canícula dip), poster.

# v0.11.2 — Faster, safer satellite downloads

- Each scene opened once, HTTP timeouts and retries, re-signed links, per-scene progress, on-disk stacking.

# v0.11.1 — Vegetation progress messages

- One line per composite (searching, scenes, done or cached, failures).

# v0.11.0 — Flat-land types

- Landform types from the DEM around the floor (coastal plain, plateau, highland basin, intermontane, partly enclosed, open valley or plain); new FLOOR_DROP and FLOOR_REGIONAL_POSITION.

# v0.10.0 — Yearly vegetation indicators and valley setting

- `workflow.vegetation_indicators`: NDVI/NDMI seasonal composites from Sentinel-2 and Landsat 8/9 (separate series), valley and hexagon statistics, poster.
- Valley setting: FLOOR_ENCLOSURE, FLOOR_SURROUND_RELIEF, FLOOR_RING_VALID_FRACTION; intermontane / partly enclosed / open.

# v0.9.0 — Valley profile: type and use

- `valley_profile.csv`: type (centreline shape: elongation, arms) and use (2024 ICF uses scored against rules), status automatic_draft.
- Crosswalk revised 2026-12-15; known changes (e.g. Patuca III) reported apart from land-use change.

# v0.8.0 — Harmonized land-cover change

- `workflow.land_use_change`: ICF years on a common 10 m grid, minimum patch, transitions, flagged patches, hexagon change, poster.
- utf-8-sig catalogues and CSVs; release_version recorded from VERSION; unknown workflow switches stop the run when true.

# v0.7.0 — Methane context

- `workflow.methane`: emissions and column methane from rasters you download (source and SHA-256 recorded). Optional; parked.

# v0.6.4 — Spatial grid palette

- Distinct sage selected terrain and plum NoData; configurable status and hex outline colors. No analytical changes.

# v0.6.3 — Spatial grid transparency

- Separate DEM assessment status raster and selected valley background; unchanged selection and hex lattice.
- Dynamic delineation criteria, shared compass rose and dedicated legend/footer.

# v0.6.2 — Atlas cartographic consistency

Reuse Tanaka compass star, default upper-left for land use; restore catalogue subtitle. No analytical changes.

# v0.6.1 — Land-use poster layout

Dedicated title, map, dynamic two-column legend and footer panels; grid north, metric scale, classified area and valid coverage. No changes to analysis calculations.

# v0.6.0 — ICF native land-cover analysis

Optional per-year raster, valley and hex statistics and separate posters. Native catalogues and draft crosswalk. Satellite and historical change analysis pending.

# v0.5.0 — Assisted valley classification

Optional workflow `geomorphological_classification` writes a run-local `valley_assessments.csv` with nine pending assessments, evidence links, candidate classes and quality flags. No automatic class assignments or calibrated thresholds. Review the profiles and geometry before assigning classes; external evidence remains necessary. The permanent catalogue is not overwritten. Terrain characterization is independent and disabled in the CAT example.

## 0.4.5
- Purple slope palette, overlay alpha 0.75, lower-right configurable legend and slope ranges derived from classification thresholds. No analytical changes.

## 0.4.4
- Validate terrain visualization dependencies and palette before DEM acquisition; report missing classification fields explicitly.
- Regression test using actual configured hexagon grid and renderer.

## 0.1.1
- Reuse scientific profiles in poster, viewer, GIS and report.
- Move catalogues into configured directories.
- Full live run and independent workflow phases remain pending.

# Changelog

## 0.1.0
- Independent valley project scaffold, UID validation, scientific profiles and DEM export.

## 0.2.0
- Experimental valley-bottom mask, polygon and hexagon export; configurable dots/hexagon/outline map overlay.
- Synthetic detection/grid smoke test; actual CAT run pending.

## 0.2.1
- Fix valley-bottom overlay argument shadowing in poster and viewer image renderers.

## v0.3.0 — Experimental component selection
Seeded selection uses WGS84 points and a bounded nearest-candidate snap in projected metres. All candidate components and selected polygons are exported separately; both masks are retained. Component IDs are run-local, not permanent valley IDs. The CAT seed is provisional; use mode: all to reproduce the previous screen. A connected component may extend into adjacent valleys; selection is not a validated boundary. No threshold changes.

## v0.4.0 — Experimental geomorphometry
Enable workflow.geomorphometry with valley_delineation. Per-run valley_metrics.csv and valley_metrics_metadata.json record selected floor metrics and potential truncation near invalid DEM or raster edge (configurable buffer). Rectangle extents and effective width are proxies, not axis length or transect widths. TRI is RMS neighbor difference. No scientific validation or classification yet.

## v0.4.1 — Geometry diagnostics
Retains original metrics and adds exterior/interior ring lengths, hole count and net hole area, polygon part count, exterior compactness and hole fraction. Exterior compactness uses the union of hole-filled shells and the sum of exterior ring lengths; multipart and nested islands affect interpretation. No smoothing or hole filling changes the selected geometry. Invalid input polygons are repaired for measurement only and counted; raster/vector area difference and perimeter balance are recorded. Enable new metrics explicitly in YAML. Scientific thresholds and live CAT validation remain pending.

## 0.4.2
- Experimental hole-filled footprint hexagons, overlapping terrain flag percentages, configurable display priority and palette.
- Geometry sensitivity CSV across hole-area and simplification settings; original geometry unchanged.
- Existing metric method remains 0.4.1. Viewer overlay is baked into its terrain image, not independently switchable.

## 0.4.3
Independent terrain classes, catalogue labels and configurable map legends.

## v0.4.6 — Optional terrain characterization
`workflow.terrain_characterization` overrides the legacy nested switch. Always writes a clean terrain poster; writes a classified poster when enabled and visualization is shown. Legend anchor is configurable and raised above the bottom-right logo. No measurement changes.

## v0.5.1 — Optional poster summary

Set `render.valley_summary.show: true` to add a band above profiles, using current-run metrics. Set false or omit for the original poster. Classification displays only assigned run records; unassessed records display Pending review. No scientific methods changed. Existing local configs and catalogues should be preserved.

## v0.5.2 — Neutral spatial framework
- Independent optional grid poster; no change to terrain rendering.
- Stable CRS/diameter/lattice-based hexagon identifiers and GPKG export.
- Synthetic grid stability, rendering and export smoke test.
