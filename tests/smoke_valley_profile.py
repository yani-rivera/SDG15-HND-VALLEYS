"""Synthetic valley profile test:  python tests/smoke_valley_profile.py

Invented 2024 land-use raster (real catalogues) and invented centreline metrics.
Expected: "intermontane valley (elongated, branched) · ranching with cropping".
"""
import csv
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from valley import valley_profile as vp  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp())
    a = np.zeros((100, 100), "uint8")
    a[:50] = 14          # Pastizales 50%
    a[50:66] = 6         # Cultivos de ciclo corto 16%
    a[66:86] = 4         # Bosque latifoliado deciduo 20%
    a[86:90] = 19        # Asentamiento 4%
    a[90:] = 17          # Cuerpos de agua 10%
    with rasterio.open(tmp / "land_use_2024.tif", "w", driver="GTiff", width=100, height=100, count=1,
                       dtype="uint8", crs="EPSG:32616", transform=from_origin(0, 0, 10, 10), nodata=0) as d:
        d.write(a, 1)
    with open(tmp / "valley_metrics.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["valley_uid", "metric_code", "value", "unit", "quality_flag"])
        for code, v in (("FLOOR_ELONGATION_CL", 6.2), ("FLOOR_ARM_COUNT", 3), ("FLOOR_CENTERLINE_LENGTH", 75.0),
                        ("FLOOR_MEAN_WIDTH", 9.7), ("FLOOR_ENCLOSURE", .8), ("FLOOR_SURROUND_RELIEF", 450),
                        ("FLOOR_RING_VALID_FRACTION", .95), ("FLOOR_DROP", .02),
                        ("FLOOR_REGIONAL_POSITION", .1), ("FLOOR_REGIONAL_VALID_FRACTION", .9), ("FLOOR_ELEV_MEAN", 420)):
            w.writerow(["V", code, v, "", "not_flagged"])
    cfg = {"_project_root": str(tmp), "valley_uid": "V",
           "workflow": {"valley_profile": True, "geomorphometry": True, "land_use_icf": True,
                        "valley_delineation": True},
           "land_use": {"sources": {2024: "x"}},
           "geomorphometry": {"measures": ["FLOOR_ELONGATION_CL", "FLOOR_ARM_COUNT", "FLOOR_ENCLOSURE", "FLOOR_DROP",
                                            "FLOOR_REGIONAL_POSITION", "FLOOR_ELEV_MEAN"]},
           "valley_profile": {"catalogue_dir": str(ROOT / "catalogs" / "land_use")}}
    assert vp.configure(cfg)
    paths, meta = vp.run(cfg, tmp)
    assert meta["profile_label"] == "intermontane valley (elongated, branched) · ranching with cropping", meta["profile_label"]
    assert meta["use"]["main"] == "RANCHING" and abs(meta["use"]["clarity_pp"] - 30) < 1e-6, meta["use"]
    with open(tmp / "valley_profile.csv", encoding="utf-8-sig") as fh:
        row = next(csv.DictReader(fh))
    assert row["status"] == "automatic_draft" and row["top_uses"].startswith("Pasture 50.0%")
    print("ok ", meta["profile_label"], "| clarity", meta["use"]["clarity_pp"], "pp |", row["top_uses"])


if __name__ == "__main__":
    main()
