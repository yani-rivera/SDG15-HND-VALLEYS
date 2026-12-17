"""Data sources of a run:  python tests/smoke_data_sources.py

Only what the run used is listed; each ICF year needs its origin; events, known changes and source notes are
listed with their sources; data_sources.csv (utf-8-sig) and DATA_SOURCES.md are written.
"""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from common import data_sources  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / "catalogs" / "sources", tmp / "catalogs" / "sources")
    cfg = {"_project_root": str(tmp),
           "workflow": {"vegetation_indicators": True, "rainfall": True, "land_use_icf": True},
           "dem": {"source": "copernicus"},
           "vegetation": {"series": ["sentinel2"],
                          "source_notes": [{"sensor": "landsat", "year": 2026, "season": "wet", "note": "USGS delay",
                                            "source": "https://www.usgs.gov/"}]},
           "land_use": {"sources": {2014: "a.img", 2024: "b.tif"},
                        "origins": {2014: {"url": "ICF geoportal", "obtained": "2026-11-20", "credit": "ICF, Honduras"}}},
           "land_use_change": {"known_changes": [{"id": "patuca_iii", "name": "Patuca III reservoir", "source": "ENEE"}]},
           "events": [{"label": "Eta & Iota", "start": "2020-11", "end": "2020-11", "source": "NHC"}],
           "locator": {"show": True, "boundaries": {"origin": {"name": "geoBoundaries HND ADM1", "url": "https://x"}}},
           "roads": {"show": True}, "viewer": {"make": False}}
    probs = data_sources.check_origins(cfg)
    assert len(probs) == 1 and "2024" in probs[0], probs                  # 2024 has no origin
    cfg["land_use"]["origins"][2024] = {"url": "ICF", "obtained": "2026-12-01"}
    assert data_sources.check_origins(cfg) == []
    rows = data_sources.collect(cfg)
    ids = [r["id"] for r in rows]
    for want in ("copernicus_dem", "sentinel2_l2a", "planetary_computer", "chirps_v3", "icf_2014", "icf_2024",
                 "boundaries", "event", "source_note", "patuca_iii"):
        assert want in ids, (want, ids)
    assert "landsat_c2l2" not in ids and "osm" not in ids                 # not used by this run
    chirps = next(r for r in rows if r["id"] == "chirps_v3")
    assert "10.15780/G2JQ0P" in chirps["citation"] and "Public domain" in chirps["licence"]
    paths = data_sources.write(cfg, tmp)
    with open(paths[0], encoding="utf-8-sig") as fh:
        assert len(list(csv.DictReader(fh))) == len(rows)
    md = paths[1].read_text(encoding="utf-8")
    assert "## CHIRPS v3.0" in md and "Contains modified Copernicus Sentinel data" in md and "Eta & Iota" in md
    print(f"ok data sources: {len(rows)} rows ({sum(r['group'] == 'data' for r in rows)} datasets)")


if __name__ == "__main__":
    main()
