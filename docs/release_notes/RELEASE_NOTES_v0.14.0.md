# SDG15-HND-VALLEYS v0.14.0: organized by theme

**Type: FULL replacement of `scripts/` and `tests/`**, plus a few files outside them (listed below).
`config/`, `catalogs/`, `data/` and `output/` keep your files: nothing in them is removed.

## What changes

**Scripts by theme.** The commands stay where they were, so you type the same commands as before. The modules move into theme folders:
```
scripts/
  run.py  run_series.py  pack_release.py  clone_config.py   the commands (unchanged)
  tanaka_pipeline/   terrain and the map (as before)
  valley/            floor, hexagons, measures, type, profiles, summary panel, spatial grid
  land_use/          ICF land use, change between map years
  vegetation/        satellite series and posters
  rain/              CHIRPS rain and poster
  common/            poster words and languages, events, poster style and signature, data sources,
                     and paths.py, which holds the run-folder layout
```

**Run folders by theme.** Data goes in its theme folder. Posters go in a language folder (`en/`, `es/`) inside it. A `README.md` at the top lists what is where.
```
output/JCAT_…/
  README.md
  records/      provenance.json, data_sources.csv, DATA_SOURCES.md, report PDF
  terrain/      GeoPackage, viewer, source DEM            + en/ es/  Tanaka map
  valley/       rasters, measures, profiles, type and use + en/ es/  spatial grid, profiles
  land_use/     ICF per year, groups, transitions, flags  + en/ es/  land use, change
  vegetation/   indicators, change GeoTIFFs               + en/ es/
  rain/         monthly, normals, calendar                + en/ es/
```

**Earlier runs still work.** Their flat folders are still read:
- `run_series.py` finds their GeoPackage;
- `composites_from: output/JCAT_20261215T191136Z/tanaka_JCAT.gpkg` keeps reusing your downloaded composites;
- new runs keep the GeoPackage in `terrain/`.

**Also new:**
- The **scientific profiles poster** is in both languages (`name_es` on each profile).
- Profile CSVs are now UTF-8 with BOM, like the other CSVs.
- The viewer's "Data files" links point into the theme folders. They are still relative paths only, never a URL.
- Run IDs in `valley_metrics`, `valley_profile` and `valley_assessments` are the run's, not the folder's.
- `tanaka_pipeline/legendold.py` (unused) is removed.
- The template no longer mentions a palette script that isn't in this project.

## Steps
1. **Rename, don't delete**, the current code folders:
   ```
   mv scripts scripts_v0.13
   mv tests tests_v0.13
   ```
2. Unzip this file in the project folder. It brings `scripts/`, `tests/` and the other files listed below.
3. Check that nothing of yours was left behind. This lists any file in the old folder whose name isn't anywhere in the new one:
   ```
   python -c "from pathlib import Path; new={p.name for p in Path('scripts').rglob('*') if p.is_file()}; print([str(p) for p in Path('scripts_v0.13').rglob('*') if p.is_file() and '__pycache__' not in str(p) and p.name not in new] or 'nothing missing')"
   ```
   It should print only `['scripts_v0.13/tanaka_pipeline/legendold.py']`, the unused file removed on purpose. If it lists anything else, tell me before deleting anything.
4. Activate the environment and test:
   ```
   conda activate sdg15-hnd-valleys
   python tests/smoke_full_run.py
   ```
   This runs the whole pipeline offline on a synthetic valley (about 15 seconds). It should end with `ok full run`.
5. Check your config, then run:
   ```
   python scripts/run.py --config config/config_JCAT_full.yaml --check
   python scripts/run.py --config config/config_JCAT_full.yaml
   ```
6. Once the run looks right, delete `scripts_v0.13` and `tests_v0.13`.

## Files outside scripts/ and tests/
- `VERSION`, `README.md`, `CHANGELOG.md`, `requirements.txt`
- `config/config_template_all_options.yaml`
- `catalogs/labels/labels.csv`, `catalogs/land_use/harmonized_classes.csv`, `catalogs/land_use/use_classes.csv` (the same as in v0.13.0, included in case that zip was not merged)
- `docs/release_notes/RELEASE_NOTES_v0.13.0.md`, `docs/release_notes/RELEASE_NOTES_v0.14.0.md` (this file)

If you have not removed the four methane files from v0.13.0 yet, steps 1–2 take care of three of them. `config/methane_example.yaml` can be deleted by hand.

## Tests
There are 20 smoke tests, all passing, with no network. The new `smoke_full_run.py` runs `run.py` from start to finish in two languages. It checks:
- every file is in its theme folder;
- no poster is outside a language folder;
- the records and run IDs are correct;
- every viewer link opens a real file.

It caught a name clash that would have stopped the report on every run.
