"""Imagery sources for the vegetation indicators: STAC search on Planetary Computer
and per-scene readers that return surface reflectance and a clear-sky mask on any
target grid. Sensor facts (collections, band assets, scaling, masks) are defaults
here and can be overridden in config under vegetation.sensors.<name>.

Sentinel-2 L2A: reflectance = (DN + offset) / 10000, offset -1000 from processing
baseline 04.00 (Jan 2022) onward. Clear pixels = SCL classes in `clear_scl`.
Landsat C2 L2 (8 and 9 only): reflectance = DN * 0.0000275 - 0.2. Clear pixels =
QA_PIXEL bits 0-5 (fill, dilated cloud, cirrus, cloud, shadow, snow) all zero.
"""
import math

import numpy as np

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"

SENSORS = {
    "sentinel2": {"collection": "sentinel-2-l2a", "first_year": 2017, "res_m": 10,
                  "assets": {"red": "B04", "nir": "B08", "swir1": "B11", "mask": "SCL"},
                  "clear_scl": [4, 5, 6, 7], "cloud_property": "eo:cloud_cover"},
    "landsat": {"collection": "landsat-c2-l2", "first_year": 2013, "res_m": 30,
                "assets": {"red": "red", "nir": "nir08", "swir1": "swir16", "mask": "qa_pixel"},
                "platforms": ["landsat-8", "landsat-9"], "qa_bits": [0, 1, 2, 3, 4, 5],
                "cloud_property": "eo:cloud_cover"},
}


def sensor_config(cfg, name):
    if name not in SENSORS:
        raise ValueError(f"Unknown sensor {name}; choose from {sorted(SENSORS)}")
    over = (cfg.get("vegetation", {}).get("sensors") or {}).get(name) or {}
    out = {**SENSORS[name], **{k: v for k, v in over.items() if k != "assets"}}
    out["assets"] = {**SENSORS[name]["assets"], **(over.get("assets") or {})}
    out["name"] = name
    return out


# ------------------------------------------------------------------- scenes
GDAL_HTTP = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_TIMEOUT": "60",
             "GDAL_HTTP_CONNECTTIMEOUT": "20", "GDAL_HTTP_MAX_RETRY": "4", "GDAL_HTTP_RETRY_DELAY": "3",
             "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES", "VSI_CACHE": "TRUE", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif,.TIF"}


class Scene:
    """One acquisition. open() returns a reader that keeps each band file open for the whole scene."""

    def __init__(self, item, sensor):
        self.item, self.sensor = item, sensor
        self.id = item.id
        self.datetime = str(item.datetime)
        self.cloud = item.properties.get(sensor["cloud_property"])

    def open(self, crs, transform, width, height):
        return SceneReader(self, crs, transform, width, height)


class SceneReader:
    """Reads windows of the target grid. Links are re-signed when the scene is opened, so long runs
    do not fail on expired tokens. Use as a context manager."""

    def __init__(self, scene, crs, transform, width, height):
        self.scene, self.grid = scene, (crs, transform, width, height)
        self._stack = None
        self._vrt = {}

    def __enter__(self):
        import contextlib
        import planetary_computer
        import rasterio as rio
        from rasterio.vrt import WarpedVRT
        from rasterio.enums import Resampling
        crs, transform, width, height = self.grid
        self._stack = contextlib.ExitStack()
        self._stack.enter_context(rio.Env(**GDAL_HTTP))
        sensor = self.scene.sensor
        for key in ("red", "nir", "swir1", "mask"):
            href = planetary_computer.sign(self.scene.item.assets[sensor["assets"][key]].href)
            src = self._stack.enter_context(rio.open(href))
            self._vrt[key] = self._stack.enter_context(WarpedVRT(
                src, crs=crs, transform=transform, width=width, height=height,
                resampling=Resampling.nearest if key == "mask" else Resampling.bilinear,
                src_nodata=src.nodata if src.nodata is not None else 0, nodata=0))
        return self

    def __exit__(self, *exc):
        self._stack.close()
        return False

    def band(self, name, window):
        dn = self._vrt[name].read(1, window=window).astype("float32")
        bad = dn == 0
        if self.scene.sensor["name"] == "sentinel2":
            pb = str(self.scene.item.properties.get("s2:processing_baseline", "0"))
            try:
                offset = -1000.0 if float(pb) >= 4.0 else 0.0
            except ValueError:
                offset = 0.0
            r = (dn + offset) / 10000.0
        else:
            r = dn * 0.0000275 - 0.2
        r[bad] = np.nan
        return r

    def clear(self, window):
        m = self._vrt["mask"].read(1, window=window)
        sensor = self.scene.sensor
        if sensor["name"] == "sentinel2":
            return np.isin(m, sensor["clear_scl"])
        bits = 0
        for b in sensor["qa_bits"]:
            bits |= 1 << int(b)
        return ((m.astype("uint32") & bits) == 0) & (m != 0)


def search(sensor, bbox_ll, start, end, max_cloud, max_items, stac_url=STAC_URL):
    """Signed STAC items, least cloudy first. Returns (scenes, search record for provenance)."""
    import planetary_computer
    import pystac_client
    client = pystac_client.Client.open(stac_url, modifier=planetary_computer.sign_inplace)
    query = {sensor["cloud_property"]: {"lt": float(max_cloud)}}
    if sensor.get("platforms"):
        query["platform"] = {"in": sensor["platforms"]}
    items = list(client.search(collections=[sensor["collection"]], bbox=list(bbox_ll),
                               datetime=f"{start}/{end}", query=query).items())
    items.sort(key=lambda it: it.properties.get(sensor["cloud_property"], math.inf))
    found = len(items)
    items = items[:int(max_items)]
    record = {"stac_url": stac_url, "collection": sensor["collection"], "bbox_wgs84": list(bbox_ll),
              "datetime": f"{start}/{end}", "query": query, "items_found": found,
              "items_used": [{"id": it.id, "datetime": str(it.datetime),
                              "cloud": it.properties.get(sensor["cloud_property"])} for it in items]}
    return [Scene(it, sensor) for it in items], record
