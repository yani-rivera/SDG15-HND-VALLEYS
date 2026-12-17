# SDG15-HND-VALLEYS

An inventory of Honduras's valleys and flat land: **what type of valley each one is, and what it is used for**,
with satellite time series of greenness and rain to see how each floor lives through dry and wet years.
Pilot valley: Juticalpa–Catacamas (JCAT, `HN-VAL-JCAT-0001`), Olancho. SDG 15 thematic alignment, not indicator
measurement. Pure Python, platform-independent; every run records its provenance and release version.

Current release: see `VERSION`. What changed in each version: `CHANGELOG.md` (short history) and
`docs/release_notes/` (full notes per version, including how to merge each update).

## Environment

Create and activate the project environment once (conda-forge), then always run from the project root with it active:

```
conda env create -f environment.yml      # first time
conda env update -f environment.yml --prune   # after an update that adds packages
conda activate sdg15-hnd-valleys
```
Without conda: `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.
If a run says a module is missing, check that `sdg15-hnd-valleys` (not `base`) is active.

Check the installation (about a minute, no network):
```
for t in tests/smoke_*.py; do MPLBACKEND=Agg python "$t" || echo "FAILED: $t"; done
```

## Project layout

```
scripts/    code: the commands at the top, the modules in theme folders (below)
config/     your configs (config_CAT.yaml …), the all-options template and *_example.yaml blocks
catalogs/   areas catalogue, ICF land-use catalogues and crosswalks, data sources, poster labels (en/es)
data/       raw inputs and caches (DEM, ICF rasters, satellite composites, CHIRPS) — not published as-is
output/     one folder per run, organized by theme (below)
tests/      synthetic smoke tests (no network), including a complete offline run
docs/       release_notes/ (one file per version) and merge notes
```

**Scripts by theme (v0.14.0).** The commands stay at the top of `scripts/`; each theme folder holds the code
that writes the matching output folder:
```
scripts/
  run.py  run_series.py  pack_release.py  clone_config.py   the commands
  tanaka_pipeline/   terrain and the map: DEM, contours, Tanaka, GeoPackage, viewer, report, provenance
  valley/            floor, hexagons, measures, type, profiles, summary panel, spatial grid
  land_use/          ICF land use, change between map years
  vegetation/        satellite composites, statistics, posters
  rain/              CHIRPS rain, calendar, poster
  common/            shared: poster words and languages, events, poster style and signature, data sources,
                     the run-folder layout (paths.py)
```

**Run folders by theme (v0.14.0).** Data sits in its theme folder; posters sit in a language folder inside it:
```
output/JCAT_20261217T…/
  README.md      what is where (written by the run)
  records/       provenance.json, data_sources.csv, DATA_SOURCES.md, report PDF
  terrain/       GeoPackage, viewer HTML, histogram/profile data, source DEM     + en/ es/ (Tanaka map)
  valley/        floor rasters, measures, profiles, valley_profile.csv          + en/ es/ (spatial grid, profiles)
  land_use/      ICF per year, groups, transitions, flags                       + en/ es/ (land use, change)
  vegetation/    indicators, change GeoTIFFs, metadata                          + en/ es/
  rain/          monthly, normals, calendar                                     + en/ es/
  checks/        poster checks (render.poster_check)
```
Runs from before v0.14.0 keep their flat layout and are still read (`run_series.py` finds their GeoPackage,
`composites_from` reuses their composites).
CSV outputs are UTF-8 with BOM (utf-8-sig). Local input files must state where they were obtained.

## Starting a new valley
`config/config_template_all_options.yaml` has every option with a working default and a comment. Copy it to
`config/config_<AREA>.yaml`, fill the lines marked REQUIRED (area_id, valley_uid) and, for each workflow you switch
on, the lines it needs. Then check it before any download:
```
python scripts/run.py --config config/config_<AREA>.yaml --check
```
`--check` runs every config check (areas, catalogue, palettes, locator, ICF origins, vegetation, rainfall, events,
signature) and stops with "config OK" or with what to fix.

## Running

**Full run** (DEM, Tanaka map, valley floor, metrics, land use, profile …), switched on in `workflow:`:
```
python scripts/run.py --config config/config_CAT.yaml
```
**Time series only** (vegetation and/or rainfall), reusing the valley floor of an earlier full run:
```
python scripts/run_series.py --config config/config_CAT.yaml --only vegetation --valley output/<run>/terrain/tanaka_JCAT.gpkg
python scripts/run_series.py --config config/config_CAT.yaml --only rainfall   --valley output/<run>/terrain/tanaka_JCAT.gpkg
```
A typo in a workflow switch that is set to true stops the run (it cannot silently skip a phase).

## What the pipeline produces

| Workflow switch | What it gives | Example config |
|---|---|---|
| `valley_delineation`, `geomorphometry` | valley floor, hexagons, shape measures (centreline length, elongation, arms) and setting (enclosure, drop, regional position) | `valley_profile_example.yaml` |
| `valley_profile` | the inventory record: **type** (e.g. *intermontane valley (elongated, branched)*) and **use** (e.g. *ranching with cropping*), status `automatic_draft` | `valley_profile_example.yaml` |
| `land_use_icf`, `land_use_change` | ICF 2014 / 2018 / 2024 on a common grid, harmonized groups, transitions, flagged patches, known changes (e.g. Patuca III) | `land_use_change_example.yaml` |
| `vegetation_indicators` | NDVI / NDMI median composites per season or month, Sentinel-2 and Landsat as separate series (never merged); posters, green calendar, change maps | `vegetation_example.yaml` |
| `rainfall` | CHIRPS v3.0 monthly rain since 1981, normals, rain calendar, rains start/end, year vs normal | `rainfall_example.yaml` |

### Landform types
Rules in `geomorphometry.shape.landform_types` (first match wins): coastal plain, plateau, highland basin,
intermontane valley, partly enclosed valley, open valley or plain. Drafts to calibrate on known places
(Juticalpa–Catacamas, Siguatepeque, La Esperanza, Sula, a coastal plain).

### Vegetation series
- Imagery from Microsoft Planetary Computer (no account). Only the valley window is read; composites are cached in
  `data/raw/vegetation/<area>/` as `<sensor>_<year>_<season>_<hash>.tif` + `.json` (STAC query and exact scene IDs).
  Different floors or settings never overwrite each other; `composites_from` reuses composites on a new floor.
- `years: [first, last]` is a range; three or more values are exactly those years.
- Monthly runs (seasons m01–m12) draw the year-round curves and the **green calendar**; `change_maps: [[m08, m09]]`
  adds one greenness-change map per year (GeoTIFF + CSV + poster).
- Hollow points = low clear-sky coverage; diamonds = month not finished yet (rebuilt automatically once it ends);
  gaps = no clear view. `source_notes` records known problems at the data source (e.g. the USGS Landsat delay of Oct 2026).
- Sentinel-2 starts in 2017; Landsat 8 alone (2013–2021) gives few clear views per month in the rainy season.

### Events and signature
- Top-level `events:` (label, start, end, kind, **source required**) are drawn on the vegetation and rain posters.
- `render.signature` (text + logo) signs the Tanaka map and every chart poster.
- Posters use `render.background`, `title_color`, `formats`, `dpi`; if a short config leaves them out, the cream
  paper (#f3ecdd), ink (#2b2620), png and 200 dpi are used.

### Languages (posters in Spanish)
- `render.languages: [en, es]` draws every poster once per language: map (Tanaka), vegetation (seasonal or
  monthly), green calendar, change maps, rain, ICF land use, land-use change and the spatial grid.
- With two languages the posters go into one folder per language inside their theme folder, with the same file
  names (`rain/en/rainfall_JCAT.png`, `rain/es/rainfall_JCAT.png`); data files stay in the theme folder.
  `render.language_folders: false` keeps them flat instead (`rainfall_JCAT.png`, `rainfall_JCAT_es.png`). With
  English only, nothing changes.
- ICF class names stay as ICF published them (Spanish) in both languages; harmonized groups and use classes have
  English and Spanish names in `catalogs/land_use/` (`label_en`, `label_es`).
- Every poster word is in `catalogs/labels/labels.csv` (columns `key, en, es`). To change a Spanish word, edit
  the cell; a new language is a new column. An empty cell falls back to English.
- Optional: `area.title_es` / `subtitle_es`, `label_es` on each event, `render.decimal_comma` (default false:
  Honduras writes 0.52, not 0,52).
- The Tanaka map poster too: title (`title_es` in areas.csv), colour-scale label, profile titles
  (`name_es` on each profile item), axes, vertical-exaggeration note and the summary panel. Place names and data
  credits stay as written (`render.credits_es` for Spanish credits).
- The scientific profiles poster too (`name_es` on each profile). Still English only: the run report (PDF).

### Summary panel (Tanaka map)
- Units as symbols (1.8°, not "1.78 degree"); rounding per unit in `render.valley_summary.decimals`
  (default km² 2, km 1, m 0, ° 1).
- The classification line shows, in order: classes reviewed in `valley_assessments.csv`; else your approved
  wording in `render.valley_summary.type_text` (`{en: ..., es: ...}`); else the type read from the measures
  with the same rules as `valley_profile.csv` (`geomorphometry.shape`: `landform_types`, `elongated_min`,
  `oval_min`, `branched_min_arms`), marked "suggested by the measures; pending review". A suggestion is never
  written to the assessments.
- To sign the map only in the footer (no mark inside the map): `render.signature.corner: none` and
  `footer_logo: true`.

### Methane: moved out (v0.13.0)
Methane is no longer part of this inventory. It will be its own project, methane together with wind, because a
methane reading means little without the wind that carried it. A config with `workflow.methane: true` now stops
with a clear message; set it to false or remove it (the `methane:` block itself is ignored).

## Licences
- **Code:** MIT (`LICENSE`). Use, change and share it, keeping the copyright and licence notice.
- **Maps and data made by this code:** CC BY 4.0 (`report.map_license`), credit Yanira A Rivera.
- **Input data** keep their own licences and credit lines, listed in every run's `records/DATA_SOURCES.md`
  (Copernicus DEM, Sentinel-2, Landsat, CHIRPS, ICF, OpenStreetMap via geoBoundaries).

## Data sources
Every run writes `data_sources.csv` and `DATA_SOURCES.md` in its folder: each dataset it used, with how to cite
it, its link, licence, credit line and the date it was obtained, plus the sources of the events and notes on the
posters. The run report prints the same list. Public datasets are described in `catalogs/sources/data_sources.csv`
(Copernicus DEM GLO-30, Sentinel-2 L2A, Landsat 8–9 C2 L2, Microsoft Planetary Computer, CHIRPS v3.0,
OpenStreetMap); local files carry their origin in the config (`dem.local_origin`, `land_use.origins` per ICF year,
`locator.boundaries.origin`). A local file without an origin stops the run.

## Packing a release for Zenodo
```
python scripts/pack_release.py --config config/release_pack_JCAT.yaml --dry-run   # see the parts first
python scripts/pack_release.py --config config/release_pack_JCAT.yaml
```
Zip parts of at most 50 MB (configurable), one run folder per part, plus a manifest with the SHA-256 of every
file. A file over the limit is listed and left out, never split. The packer stops before writing if the record
would pass Zenodo's limits (100 files, 50 GB per record). Text files (CSV, JSON, SVG, HTML) are measured as they
will be inside the zip, so large CSVs that compress well still fit; with `oversize: alone`, a file that cannot fit
(a large GeoPackage) gets a zip of its own instead of being left out.

- `python scripts/pack_release.py --list-runs` prints what each run folder holds (full run, seasonal or monthly
  vegetation per sensor and years, rain, size), so you can pick the runs to publish.
- **One config per Zenodo record.** `config/release_pack_analysis_example.yaml`: the runs, the methodology.
  `config/release_pack_composites_example.yaml`: the satellite composites, one record per sensor, chosen with
  `composites:` from the cache index (sensor, seasonal or monthly, years, floor); each comes with its `.json` of
  scenes, and the chosen index rows travel with them. (`composites_of:` still takes the composites that given
  runs used.)

### The composite cache index (v0.14.3)
The cache itself keeps track of its composites: `data/raw/vegetation/<AREA>/composites_index.csv`, one row per
composite (sensor, year, period, seasonal or monthly, the floor it was made for, scenes, date made, finished or
not, current or an older copy). Every vegetation run updates it, and it can be rebuilt at any time from the `.json`
next to each composite, without downloading anything:
```
python scripts/index_composites.py --area JCAT
python scripts/index_composites.py --area JCAT --floor-of output/<run>/tanaka_JCAT.gpkg   # that floor's code
```
Deleting or moving run folders does not lose track of the composites.

## Limits to keep in mind
- ICF crosswalk and use rules are drafts (`proposed_review_required`, `automatic_draft`) until reviewed.
- CHIRPS is satellite rain corrected with gauges; Honduras has few gauges, and valley values come from a few 5 km pixels.
- The vegetation median describes the whole floor; local events (riverside floods, single fields) need the maps.
- Compare Sentinel-2 values across the January 2022 processing change with care; the Landsat overlap is the check.

---

# Version history (v0.1–v0.6, original notes)

# v0.5.0 — Assisted valley classification

Optional workflow `geomorphological_classification` writes a run-local `valley_assessments.csv` with nine pending assessments, evidence links, candidate classes and quality flags. No automatic class assignments or calibrated thresholds. Review the profiles and geometry before assigning classes; external evidence remains necessary. The permanent catalogue is not overwritten. Terrain characterization is independent and disabled in the CAT example.

# v0.1.1 update
Copy your existing custom palette library, logo, GIS boundaries and cached DEM into the configured paths. The supplied CAT configuration preserves these options. Multiple profiles replace the legacy single graph when enabled. Independent phase execution remains pending.

# SDG15-HND-VALLEYS — v0.1.0
Independent development copy of Tanaka for known Honduran valleys. SDG 15 thematic alignment, not indicator measurement.

Run from project root: `python scripts/run.py --config config/config_CAT.yaml`.
Install dependencies in a virtual environment: `pip install -r requirements.txt`.
The pilot uses a provisional Catacamas study window, not a delineated valley. The catalogue is provisional; references and classifications need verification. Scientific profiles use the unsmoothed reprojected DEM and retain missing values. The existing poster/viewer still show one cartographic profile; multiple scientific profiles are exported separately. Profile orientations are hypotheses. DEM cache remains data/raw; source raster is copied into the run for publication when enabled. For local source DEMs, check license and extent before publishing.

Workflow switches currently control scientific profiles and DEM publication; Tanaka is required. Delineation, valley metrics, classification validation, geology, administrative intersections, comparative analysis and resumable independent phases are pending. Rivers, watersheds and population are external projects. The inherited clone helper is not valley-aware; manually assign the new valley_uid and review profile coordinates before running cloned configs.

Missing original assets: custom palette library, logo, administrative boundary file, complete areas catalogue. Pilot uses a temporary explicit palette and disables locator, roads, labels and report; restore original assets/configuration as desired. No live DEM run was performed. Original catalogue documentation is retained as historical context and may describe removed tables.

### v0.1.1 verification
Run from the project root: `MPLBACKEND=Agg python tests/smoke_profiles.py`. This uses a synthetic raster, not actual Catacamas terrain. The test checks sampling, chart drawing, geometry construction and HTML generation. Browser interaction, full poster, actual GeoPackage writing and live Catacamas execution are not covered. The `execution` block is reserved for future orchestration; existing cache behavior is unchanged. Tanaka remains required by the runner. Missing DEM samples cause an explicit error rather than invented elevations.

## v0.2.0 experimental valley bottom
Enable `workflow.valley_delineation` and configure `valley_bottom`. This is a local slope/relative elevation/relief screening heuristic, not MRVBF. It may identify unrelated flat areas and omit broad flat interiors. No validated boundary is implied. Hexagon diameter is vertex-to-vertex, with fixed UTM origin; coverage is a pixel-centre estimate within the study window. Dots represent selected hexagon centroids. Viewer overlay is baked into the map image, not switchable. Preserve your original assets, custom palettes and cached data. Inspect candidate raster and GIS layers before using any area statistic. Independent phase execution remains pending.

## v0.3.0 — Experimental component selection
Seeded selection uses WGS84 points and a bounded nearest-candidate snap in projected metres. All candidate components and selected polygons are exported separately; both masks are retained. Component IDs are run-local, not permanent valley IDs. The CAT seed is provisional; use mode: all to reproduce the previous screen. A connected component may extend into adjacent valleys; selection is not a validated boundary. No threshold changes.

## v0.4.0 — Experimental geomorphometry
Enable workflow.geomorphometry with valley_delineation. Per-run valley_metrics.csv and valley_metrics_metadata.json record selected floor metrics and potential truncation near invalid DEM or raster edge (configurable buffer). Rectangle extents and effective width are proxies, not axis length or transect widths. TRI is RMS neighbor difference. No scientific validation or classification yet.

## v0.4.1 — Geometry diagnostics
Retains original metrics and adds exterior/interior ring lengths, hole count and net hole area, polygon part count, exterior compactness and hole fraction. Exterior compactness uses the union of hole-filled shells and the sum of exterior ring lengths; multipart and nested islands affect interpretation. No smoothing or hole filling changes the selected geometry. Invalid input polygons are repaired for measurement only and counted; raster/vector area difference and perimeter balance are recorded. Enable new metrics explicitly in YAML. Scientific thresholds and live CAT validation remain pending.

### Experimental heterogeneity (0.4.2)
Enable `valley_bottom.heterogeneity.enabled` and set `visualization.color_by: anomaly_type`. Hexagons cover the hole-filled raster footprint, with flags evaluated on footprint pixels; hole_pct uses footprint pixels as denominator. Elevation and slope summaries use valid pixels in the hexagon. Flag percentages can overlap; display priority is configurable. Depression is relative to a local mean; ruggedness is local elevation range, not TRI. Thresholds are exploratory. The sensitivity CSV reports alternative geometry measurements without changing the selected mask. The viewer shows the rendered overlay, not a separate toggle.

### Terrain morphological characterization (0.4.3)
Select `valley_bottom.visualization.color_by`: `slope_class`, `position_class`, `ruggedness_class`, `delineation_class`, `quality_class`, or `uniform`. All independent classes are exported. Thresholds are experimental, use footprint pixel means, and are not validated landform definitions. Ruggedness here is a local-relief proxy, not TRI. Legacy anomaly percentages remain as diagnostic fields, not exclusive classes. The selected geometry and 22 metrics are unchanged. Use the updated config; old anomaly palettes are not compatible. Catalogue labels are loaded from CSV. Viewer remains a static overlay, not a layer selector.

### Slope poster styling (0.4.5)
Configure `valley_bottom.visualization.class_palettes.slope_class`, `alpha` and `legend_location`. The slope legend derives ranges from `heterogeneity.class_thresholds.slope_deg`. Default legend is lower right, separate from the lower-left scale bar.

## v0.4.6 — Optional terrain characterization
`workflow.terrain_characterization` overrides the legacy nested switch. Always writes a clean terrain poster; writes a classified poster when enabled and visualization is shown. Legend anchor is configurable and raised above the bottom-right logo. No measurement changes.

## v0.5.1 — Optional poster summary

Set `render.valley_summary.show: true` to add a band above profiles, using current-run metrics. Set false or omit for the original poster. Classification displays only assigned run records; unassessed records display Pending review. No scientific methods changed. Existing local configs and catalogues should be preserved.

## v0.5.2 — Independent neutral spatial grid

Add under the existing `render:` mapping:

```yaml
  posters:
    spatial_grid:
      enabled: true
```

Requires `workflow.valley_delineation: true`, `workflow.terrain_characterization: false` and enabled GPKG export. Automatically enables hexagon generation and export. Existing terrain poster is unchanged. The separate `spatial_grid_<area>` poster uses the existing render formats. `valley_hexagons` in `tanaka_<area>.gpkg` contains full cells, pixel-estimated valley coverage and stable `hex_uid` (valley UID, CRS, exact diameter and fixed-origin lattice indices). Keep CRS, diameter and lattice algorithm fixed. Membership may change with delineation or coverage threshold. Default 250 m is vertex-to-vertex; 50% minimum coverage excludes some boundary area. For exhaustive land-use totals use the original valley polygon or a separately validated all-intersecting grid; clip cells to the valley for within-valley statistics. No land-use or NDVI classification is performed.

### ICF land cover (0.6.0)
Enable `workflow.land_use_icf: true`, with valley delineation enabled. Add year/path pairs under `land_use.sources` (see config example). Paths relative to project root. `render.posters.land_use.enabled: false` disables only the posters. Existing Tanaka run remains required. Outputs per year: clipped categorical GeoTIFF, valley and hex long-form CSV, metadata JSON and poster. Percentages distinguish all domain pixels from valid classified pixels. Hex totals may omit boundary cells under the existing coverage threshold; valley totals are computed independently. Nearest-neighbour projected 10 m grid, pixel-centre inclusion, approximate areas; 2014 is downsampled by default. Set resolution_m: 5 if desired. Source rasters are not modified. Zero is treated as NoData (verify older sources). Unknown nonzero codes fail. Crosswalk is a draft only, not applied to results. Satellite classification and change analysis remain pending. Keep sidecars with source rasters.

### Land-use poster (0.6.1)
Dedicated layout panels prevent footer overlap; legend expands with present classes. Grid north and projected scale are shown. Classified area and valid coverage are reported; nonzero shares below 0.1% are labelled accordingly.

### Land-use poster (0.6.2)
Reuses Tanaka compass star; land-use default corner is top-left. Override with `render.posters.land_use.north_star` (corner, size, show, opacity). The star is map-inset, not header. Subtitle comes from the area catalogue. For local JCAT row, set subtitle to `Olancho · Honduras`; preserve local catalogue rows and configuration.

### Spatial grid (0.6.3)
The grid poster distinguishes selected valley pixels (including portions outside retained cells), assessed excluded terrain, unassessed DEM pixels, and unselected candidate components. Full hexagon outlines retain the original inclusion rule. `valley_floor_status.tif` codes: 1 selected, 2 assessed excluded (including small components), 3 unassessed (missing DEM, insufficient support or undefined slope), 4 candidate not selected. The status raster is on the scientific DEM grid; it is not a land-cover NoData mask. Criteria are read from the run configuration. The local window is square, not circular. No selection or UID algorithm changes.

### Spatial grid palette (0.6.4)
Defaults distinguish selected terrain (sage) from unassessed terrain (plum). Optional overrides:

```yaml
render:
  posters:
    spatial_grid:
      colors:
        selected: "#B8C9A9"
        excluded: "#F1EBDD"
        nodata: "#9B6C91"
        unselected: "#D9C8AA"
        hex_outline: "#52634A"
```
Without an override, excluded terrain follows the poster background. No change to status codes, grid or delineation.
