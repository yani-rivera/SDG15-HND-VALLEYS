"""Seasonal median composites of NDVI and NDMI on the valley grid, block by block,
so memory stays small however many scenes are used. Blocks that do not touch the
(buffered) valley floor are skipped. Results are cached with their search record.

Composite GeoTIFF bands (int16, nodata -32768): 1 NDVI x 10000, 2 NDMI x 10000,
3 number of clear observations used.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import rasterio as rio
from rasterio.transform import from_origin

NODATA = -32768


def target_grid(valley_geom, res, buffer_m):
    l, b, r, t = valley_geom.buffer(buffer_m).bounds
    x0, y0 = math.floor(l / res) * res, math.ceil(t / res) * res
    w, h = math.ceil((r - x0) / res), math.ceil((y0 - b) / res)
    return from_origin(x0, y0, res, res), w, h


def floor_mask(valley_geom, transform, w, h, buffer_m=0.0):
    from rasterio.features import geometry_mask
    g = valley_geom.buffer(buffer_m) if buffer_m else valley_geom
    return geometry_mask([g], out_shape=(h, w), transform=transform, invert=True)


def indices(red, nir, swir1):
    with np.errstate(divide="ignore", invalid="ignore"):
        ndvi = (nir - red) / (nir + red)
        ndmi = (nir - swir1) / (nir + swir1)
    for a in (ndvi, ndmi):
        a[~np.isfinite(a) | (a < -1) | (a > 1)] = np.nan
    return ndvi, ndmi


def composite(scenes, crs, transform, w, h, need, block=512, log=None, workdir=None, label="", workers=1):
    """Per-pixel median of NDVI/NDMI over clear observations.

    Each scene is opened once and read block by block (only blocks touching `need`);
    its values for the needed pixels go to an on-disk stack, so memory stays small.
    Then the median is taken chunk by chunk. A scene that fails is skipped and logged.
    """
    import tempfile
    import time
    from rasterio.windows import Window
    rows, cols = np.nonzero(need)
    n, S = len(rows), len(scenes)
    pos = np.full((h, w), -1, "int64")
    pos[rows, cols] = np.arange(n)
    blocks = [(r0, c0, min(block, h - r0), min(block, w - c0))
              for r0 in range(0, h, block) for c0 in range(0, w, block)
              if need[r0:r0 + block, c0:c0 + block].any()]
    tmp = tempfile.TemporaryDirectory(dir=workdir)
    stack = np.lib.format.open_memmap(Path(tmp.name) / "stack.npy", mode="w+", dtype="int16", shape=(2, S, n))
    stack[:] = NODATA
    failed = []
    import threading
    say = threading.Lock()

    def one(si, sc):
        """Read one scene into its own row of the stack (rows never overlap, so threads are safe)."""
        t0 = time.time()
        try:
            with sc.open(crs, transform, w, h) as rd:
                for r0, c0, bh, bw in blocks:
                    win = Window(c0, r0, bw, bh)
                    clear = rd.clear(win)
                    sub = pos[r0:r0 + bh, c0:c0 + bw]
                    take = (sub >= 0) & clear
                    if not take.any():
                        continue
                    v, m = indices(rd.band("red", win), rd.band("nir", win), rd.band("swir1", win))
                    for k, a in ((0, v), (1, m)):
                        vals = a[take]
                        enc = np.where(np.isfinite(vals), np.round(np.nan_to_num(vals) * 10000), NODATA)
                        stack[k, si, sub[take]] = enc.astype("int16")
            status = f"ok ({time.time() - t0:.0f} s)"
        except Exception as e:                         # network or file error: skip the scene, record it
            failed.append(sc.id)
            if log is not None:
                log.append({"scene": sc.id, "error": f"{type(e).__name__}: {e}"})
            status = f"FAILED ({type(e).__name__}), skipped"
        with say:
            print(f"        {label} scene {si + 1}/{S} {status}", flush=True)

    if workers > 1 and S > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=int(workers)) as pool:
            list(pool.map(lambda a: one(*a), enumerate(scenes)))
    else:
        for si, sc in enumerate(scenes):
            one(si, sc)
    ndvi_out = np.full((h, w), np.nan, "float32")
    ndmi_out = np.full((h, w), np.nan, "float32")
    count = np.zeros((h, w), "int16")
    import warnings
    step = 2_000_000
    for a in range(0, n, step):
        b = min(n, a + step)
        for k, out in ((0, ndvi_out), (1, ndmi_out)):
            chunk = stack[k, :, a:b].astype("float32")
            chunk[chunk == NODATA] = np.nan
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                out[rows[a:b], cols[a:b]] = np.nanmedian(chunk, axis=0) / 10000
            if k == 0:
                count[rows[a:b], cols[a:b]] = np.isfinite(chunk).sum(axis=0)
    del stack
    tmp.cleanup()
    return ndvi_out, ndmi_out, count, sorted(failed)


def write(path, ndvi, ndmi, count, crs, transform, tags):
    def enc(a):
        o = np.full(a.shape, NODATA, "int16")
        ok = np.isfinite(a)
        o[ok] = np.round(a[ok] * 10000).astype("int16")
        return o
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rio.open(path, "w", driver="GTiff", width=ndvi.shape[1], height=ndvi.shape[0], count=3, dtype="int16",
                  crs=crs, transform=transform, nodata=NODATA, compress="deflate", tiled=True) as dst:
        dst.write(enc(ndvi), 1)
        dst.write(enc(ndmi), 2)
        dst.write(count, 3)
        dst.set_band_description(1, "NDVI x 10000")
        dst.set_band_description(2, "NDMI x 10000")
        dst.set_band_description(3, "clear observations")
        dst.update_tags(**{k: str(v) for k, v in tags.items()})
    return path


def read(path):
    with rio.open(path) as src:
        a = src.read().astype("float32")
    ndvi, ndmi = a[0], a[1]
    ndvi[a[0] == NODATA] = np.nan
    ndmi[a[1] == NODATA] = np.nan
    return ndvi / 10000, ndmi / 10000, a[2].astype("int16")


def params_hash(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:16]
