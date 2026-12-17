"""Zonal statistics of the seasonal composites: valley floor and hexagons."""
import math

import numpy as np
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
import rasterio as rio


def summarize(values, mask):
    v = values[mask & np.isfinite(values)]
    n = int(mask.sum())
    if not len(v):
        return {"median": None, "mean": None, "p10": None, "p90": None, "valid_pixels": 0,
                "valid_fraction": 0.0 if n else None}
    return {"median": float(np.median(v)), "mean": float(v.mean()), "p10": float(np.percentile(v, 10)),
            "p90": float(np.percentile(v, 90)), "valid_pixels": int(len(v)), "valid_fraction": len(v) / n}


def hex_masks(cells, transform, shape, floor):
    h, w = shape
    for p, a in cells:
        win = from_bounds(*p.bounds, transform=transform)
        c0, r0 = max(0, math.floor(win.col_off)), max(0, math.floor(win.row_off))
        c1, r1 = min(w, math.ceil(win.col_off + win.width)), min(h, math.ceil(win.row_off + win.height))
        if c1 <= c0 or r1 <= r0:
            continue
        m = geometry_mask([p], out_shape=(r1 - r0, c1 - c0),
                          transform=transform * rio.Affine.translation(c0, r0), invert=True)
        yield a["hex_uid"], np.s_[r0:r1, c0:c1], m & floor[r0:r1, c0:c1]
