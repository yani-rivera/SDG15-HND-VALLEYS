"""Synthetic landform-type test:  python tests/smoke_landform_types.py

Four invented terrains (100 m grid, 80 x 80 km) around the same elongated floor:
valley between mountains, high closed basin, plateau with edges dropping away,
coastal plain. Each must get its type from the default rules.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from valley.valley_shape import setting, measure, form_label  # noqa: E402

RES = 100.0


def terrains():
    n = 800
    yy, xx = np.mgrid[:n, :n]
    floor = (np.abs(yy - 400) < 15) & (np.abs(xx - 400) < 100)          # 20 km x 3 km
    d = ndi.distance_transform_edt(~floor) * RES                         # metres from the floor
    t = {}
    t["intermontane valley"] = np.where(floor, 300., 300 + np.clip(d / 5000, 0, 1) * 1200)
    near = np.clip(d / 4000, 0, 1) * 500
    far = np.where(d > 8000, -np.clip((d - 8000) / 4000, 0, 1) * 1700, 0)
    t["highland basin"] = np.where(floor, 1500., 1500 + near * (d <= 8000) + (500 + far) * (d > 8000))
    north = yy < 385
    t["plateau"] = np.where(floor, 1100., np.where(north & (d < 6000), 1100 + np.clip(d / 3000, 0, 1) * 300,
                                                   1100 - np.clip(d / 3000, 0, 1) * 600))
    t["coastal plain"] = np.where(floor, 10., 10 + np.clip(d / 20000, 0, 1) * 40)
    return floor, t


def main():
    floor, t = terrains()
    shape, _ = measure(floor, RES, 3000)
    ok = True
    for expected, z in t.items():
        m = {**shape, **setting(z, floor, RES, 5000, 200, 25000), "FLOOR_ELEV_MEAN": float(z[floor].mean())}
        label, ev, kind = form_label(m, {})
        good = kind == expected
        ok &= good
        print(f"{'ok ' if good else 'BAD'} {expected:22s} -> {label}   [{ev}]")
    assert ok


if __name__ == "__main__":
    main()
