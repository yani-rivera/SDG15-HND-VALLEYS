# SDG15-HND-VALLEYS v0.13.0 — Posters in Spanish

**Type: partial UPDATE**: merge these files into your v0.12.17 project.

Files (new or changed):
- `catalogs/labels/labels.csv` (new): every poster word in English and Spanish
- `scripts/i18n.py` (new): languages, labels, Spanish months, number format
- `scripts/events.py`: `label_es` on events; footer dates "2023-06 a 2024-05"
- `scripts/veg_poster.py`, `scripts/veg_calendar.py`, `scripts/veg_change.py`, `scripts/rain_poster.py`: one poster per language
- `scripts/valley_summary.py`: units, rounding, type line, labels from the catalogue
- `scripts/tanaka_pipeline/signature.py`: logo size fixed at any dpi
- `scripts/tanaka_pipeline/report.py`: credits without repeats; honest licence line
- `tests/smoke_languages.py` (new)
- `scripts/tanaka_poster_lang.py` (new): the map poster's words per language
- `scripts/run.py`: one map poster per language; `--check`
- `scripts/tanaka_pipeline/render.py`, `scripts/tanaka_pipeline/graph.py`: summary and graph words per language
- `config/config_template_all_options.yaml` (new): every option, working defaults, no placeholders
- `tests/smoke_tanaka_es.py`, `tests/smoke_config_template.py`, `tests/fixtures/poster_jcat_blocks.yaml` (new)
- `requirements.txt`: adds colorspacious and cmcrameri (already in environment.yml)
- `scripts/land_use.py`, `scripts/land_use_change.py`, `scripts/land_use_change_poster.py`, `scripts/spatial_grid.py`: posters per language
- `catalogs/land_use/harmonized_classes.csv`, `catalogs/land_use/use_classes.csv`: Spanish names (`label_es`)
- `tests/smoke_landuse_es.py` (new), `tests/smoke_land_use_change.py`
- `scripts/data_sources.py`, `scripts/poster_sign.py`, `scripts/poster_style.py`: methane mentions removed

**Delete these four files from your project (methane moved out):**
- `scripts/methane.py`
- `scripts/methane_poster.py`
- `config/methane_example.yaml`
- `tests/smoke_methane.py`
- `README.md`, `CHANGELOG.md`, `VERSION`, this file

## What it does
- **Spanish posters.** With `render.languages: [en, es]`, these are drawn once per language:
  - the vegetation poster (seasonal or monthly);
  - the green calendar;
  - the change maps;
  - the rain poster.

  With two languages they go into `en/` and `es/` (see below). Earlier runs, the report and the release packer are not affected.
- **Every word is in `catalogs/labels/labels.csv`.** To change a Spanish word, edit its cell; no code change is needed. The code holds no poster text of its own. An empty cell falls back to English.
- **Optional settings:**
  - `label_es` on each event;
  - `title_es` / `subtitle_es` columns in `catalogs/areas.csv`, if a title differs in Spanish ("Juticalpa–Catacamas" and "Olancho · Honduras" don't need them);
  - `render.decimal_comma: true` for 0,52 instead of 0.52. It is off by default because Honduras writes the decimal point.
- **Summary panel on the Tanaka map:**
  - "1.78 degree" now reads 1.8°;
  - numbers are rounded per unit: 356 m, 90.0 km, 8.1 km, with the floor area kept at 727.19 km². To change the rounding, use `render.valley_summary.decimals`;
  - instead of "Pending review", the line reads **"Type: partly enclosed valley (elongated, branched) — suggested by the measures; pending review"**. It uses the pipeline's own rules, the same ones that write `valley_profile.csv` (`geomorphometry.shape.landform_types`: 30–60% enclosed by higher ground is "partly enclosed"; length-to-width ≥ 3 is elongated; 3+ arms is branched), so the poster and the inventory always agree;
  - once you approve the wording, put it in `type_text` and the line shows it as written. A suggestion is never written to `valley_assessments.csv`.

- **Signature logo on the Tanaka map, fixed.** It was sized as if the poster were 72 dpi, so at your 300 dpi it
  came out about 4× too big. That was the heavy logo in the map corner. Now it is exactly `logo_height_in`
  (footer: `footer_logo_height_in`, default 0.22 in) at any dpi. The chart posters already did this.

- **Tanaka map poster in Spanish** (`es/tanaka_JCAT_terrain.png`). It translates:
  - the title and subtitle (from `title_es` / `subtitle_es` in areas.csv, if given);
  - the colour-scale label ("Altura (m)");
  - the profile titles (from `name_es` on each profile; without it, the English name stays);
  - the axes and the vertical-exaggeration note;
  - the summary panel.

  Place names, the scale bar, the north mark and the data credits stay as written. Optionally, `render.credits_es` gives Spanish credits.
- **Template with every option**: `config/config_template_all_options.yaml`. Each option has a working default and a comment, and nothing is a placeholder. Workflows that need your own files start switched off. Copy it, fill `area_id` and `valley_uid`, and check it with **`python scripts/run.py --config <file> --check`**, which runs every config check and downloads nothing.

- **Methane moved out.** It will become its own project, methane with wind. In your configs, set
  `workflow.methane: false` (or remove the line), or the run stops with a message saying so. The `methane:` block
  can stay; it is ignored.

- **Land-use posters in Spanish:** ICF land use, land-use change and the spatial grid. ICF class names stay as
  ICF published them, in Spanish, in both languages; the harmonized groups ("Bosque", "Agricultura y pastos"...)
  and use classes now have Spanish names in the catalogue. A known change can take `name_es`
  (e.g. `name_es: Embalse Patuca III`).
- **One folder per language.** With `languages: [en, es]`, the run folder gets `en/` and `es/` with the posters,
  same file names in both; the data stays in the run folder. To keep the flat layout with `_es` names:
  `render.language_folders: false`.

## Still English only (next step)
- the run report (PDF).

## Steps
1. Copy the files from this zip over the project.
2. In `config_JCAT_full.yaml` (and the monthly config), under `render:`:
   ```yaml
   render:
     languages: [en, es]
     valley_summary:
       show: true
       show_classification: true
       columns: 3
       suggest_type: true
       # type_text: {en: "elongated open corridor valley", es: "valle corredor alargado y abierto"}
     signature:
       corner: none        # no mark inside the map; signature in the footer only
       footer_logo: true   # with the logo
       # ...keep your text and logo lines
   ```
3. Add `name_es` to the four profiles (under `render.elevation_graph.profiles.items`). Proposed wording:
   ```yaml
   - id: A
     name: Juticalpa transverse profile
     name_es: Perfil transversal de Juticalpa
   - id: B
     name: Central transverse profile
     name_es: Perfil transversal central
   - id: C
     name: Catacamas transverse profile
     name_es: Perfil transversal de Catacamas
   - id: D
     name: Juticalpa–Catacamas longitudinal profile
     name_es: Perfil longitudinal Juticalpa–Catacamas
   ```
4. Add `label_es` to the events. Proposed wording below; change it as you like:
   ```yaml
   - {label: "El Niño", ...}                                   # same in Spanish
   - {label: "Patuca III filling", label_es: "Llenado de Patuca III", ...}
   - {label: "Eta & Iota", label_es: "Eta e Iota", ...}
   - {label: "Río Talgua flood", label_es: "Crecida del río Talgua", ...}
   - {label: "Sara", ...}                                       # same in Spanish
   - {label: "Patuca III stopped by drought", label_es: "Patuca III detenida por la sequía", ...}
   ```
5. Check, then run. `python scripts/run.py --config config/config_JCAT_full.yaml --check`, then the full run, which draws the map poster in both languages. The vegetation is reused from the cache (`composites_from`), so nothing is downloaded again except what the full run always reads (the DEM, from its cache).

## Words to review (labels.csv)
Please check these word choices:
- **estación seca / estación lluviosa.** I used the technical terms. If you prefer verano / invierno, as people say in Honduras, change `season_dry`, `season_wet` and the four panel titles.
- **Verdor (NDVI) / Humedad (NDMI)** for greenness and moisture.
- **más café / más verde** for browned and greened.
- **Altura media** for mean elevation, rather than "elevación media".
- **Fondo del valle** for valley floor.

## Tests
`MPLBACKEND=Agg python tests/smoke_languages.py` checks:
- both languages are drawn;
- every label used by the code is in the catalogue with Spanish;
- event fallback;
- an unknown language stops the run;
- the units, rounding and type line of the summary panel.

`tests/smoke_tanaka_es.py` draws the map poster in both languages from a synthetic DEM; `tests/smoke_config_template.py` checks the template with `--check`. `tests/smoke_landuse_es.py` draws the ICF, change and grid posters in both languages. All 19 smoke tests pass (the methane test left with the module).
