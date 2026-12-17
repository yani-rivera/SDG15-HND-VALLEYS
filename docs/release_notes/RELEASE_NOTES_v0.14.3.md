# SDG15-HND-VALLEYS v0.14.3: the composite cache keeps its own index

**Type: partial UPDATE.** Merge these files into v0.14.2:
- `scripts/vegetation/cache_index.py` (new): the index
- `scripts/index_composites.py` (new): the command
- `scripts/vegetation/vegetation.py`: updates the index at the end of each run
- `scripts/pack_release.py`: `composites:` sources chosen from the index
- `config/release_pack_composites_example.yaml`: rewritten to use the index
- `tests/smoke_composites_index.py` (new)
- `README.md`, `CHANGELOG.md`, `VERSION`, this file

## Why
Which composites exist, and what each one is, should not depend on run folders that can be deleted or moved. It now lives next to the composites, in `data/raw/vegetation/JCAT/composites_index.csv`. It is rebuilt from the `.json` each composite already has, so your existing cache is indexed without rerunning anything.

## Steps
1. Build the index of your cache and see what it holds. It prints sensors, seasonal or monthly, years, older copies and GB per floor:
   ```
   python scripts/index_composites.py --area JCAT --floor-of output/JCAT_20261215T191136Z/tanaka_JCAT.gpkg
   ```
   `--floor-of` prints the code of the floor in that run, the one your `composites_from` points to.
2. Copy `config/release_pack_composites_example.yaml` to `config/release_pack_JCAT_sentinel2.yaml` (and once more for Landsat). Then `--dry-run` it.

All 22 smoke tests pass.
