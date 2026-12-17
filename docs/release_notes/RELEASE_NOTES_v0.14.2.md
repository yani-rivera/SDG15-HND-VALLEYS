# SDG15-HND-VALLEYS v0.14.2: packing the satellite composites

**Type: partial UPDATE.** Merge these files into v0.14.1:
- `scripts/pack_release.py`: `composites_of:` sources and `--list-runs`
- `config/release_pack_example.yaml` (rewritten), `config/release_pack_analysis_example.yaml` (new),
  `config/release_pack_composites_example.yaml` (new)
- `tests/smoke_pack_composites.py` (new)
- `README.md`, `CHANGELOG.md`, `VERSION`, this file

## Why
The composite cache (`data/raw/vegetation/JCAT/`, 4.4 GB, 251 files) mixes composites from several runs and
floors. Their file codes identify each request, not the floor, so you can't pick them by name. The runs know
which ones they used, so the packer now asks them.

## Steps
1. `python scripts/pack_release.py --list-runs` shows which runs hold the full run, the seasonal series and the
   monthly series per sensor.
2. Copy the two examples to `config/release_pack_JCAT_analysis.yaml` and `config/release_pack_JCAT_sentinel2.yaml`
   (plus a Landsat copy), and put in your run folders.
3. `--dry-run` each one: it prints the number of parts and checks Zenodo's limits before writing.

All 21 smoke tests pass.
