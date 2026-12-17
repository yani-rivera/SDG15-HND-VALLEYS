"""Read a saved valley floor (and hexagons) from a run's GeoPackage."""
from pathlib import Path


def read_valley(gpkg):
    """bottom dict as the phases expect it ({'polygons', 'cells'}) and the layer CRS."""
    import pyogrio
    import shapely
    gpkg = Path(gpkg)
    if not gpkg.is_file():
        raise FileNotFoundError(gpkg)
    layers = [l[0] for l in pyogrio.list_layers(gpkg)]
    if "valley_bottom" not in layers:
        raise ValueError(f"{gpkg}: no valley_bottom layer")
    meta, _, geom, _ = pyogrio.raw.read(gpkg, layer="valley_bottom")
    polys = [g for g in shapely.from_wkb(geom) if g is not None and not g.is_empty]
    if not polys:
        raise ValueError(f"{gpkg}: valley_bottom layer is empty")
    cells = []
    if "valley_hexagons" in layers:
        hm, _, hg, hf = pyogrio.raw.read(gpkg, layer="valley_hexagons")
        names = list(hm["fields"])
        if "hex_uid" in names:
            uids = hf[names.index("hex_uid")]
            cells = [(g, {"hex_uid": str(u)}) for g, u in zip(shapely.from_wkb(hg), uids) if g is not None]
    return {"polygons": polys, "cells": cells}, meta["crs"]
