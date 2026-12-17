"""Centreline shape measures for a valley floor (v0.9.0).

The floor mask is hole-filled and skeletonized; short spurs are pruned
iteratively; the longest path through the remaining skeleton is the
centreline. Measures:

* centreline length (follows bends, unlike the bounding rectangle)
* mean width = floor area / centreline length
* elongation = centreline length / mean width  (>= 1; 1 would be round-ish)
* arm count = skeleton end points after pruning (2 = single valley, 3+ = branched)

Only the largest connected floor part is traced; the part count is reported.
"""
import math

import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

NEIGH = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _skeleton(mask):
    from skimage.morphology import skeletonize
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    if n == 0:
        raise ValueError("Empty floor mask")
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    main = lab == sizes.argmax()
    return skeletonize(ndi.binary_fill_holes(main)), main, n


def _neighbours(pix):
    nb = {p: [] for p in pix}
    for r, c in pix:
        for dr, dc in NEIGH:
            q = (r + dr, c + dc)
            if q in pix:
                nb[(r, c)].append(q)
    return nb


def _step(a, b, res):
    return res * (math.sqrt(2) if a[0] != b[0] and a[1] != b[1] else 1.0)


def prune(pix, res, min_branch_m, max_iter=50):
    """Remove end branches shorter than min_branch_m (walk from end point to junction)."""
    pix = set(pix)
    for _ in range(max_iter):
        nb = _neighbours(pix)
        ends = [p for p, q in nb.items() if len(q) == 1]
        removed = False
        for e in ends:
            if e not in pix:
                continue
            path, length, prev, cur = [e], 0.0, None, e
            while True:
                nxt = [q for q in nb[cur] if q != prev and q in pix]
                if len(nxt) != 1:
                    break
                length += _step(cur, nxt[0], res)
                prev, cur = cur, nxt[0]
                if len([q for q in nb[cur] if q in pix]) >= 3:     # reached a junction
                    break
                path.append(cur)
            at_junction = len([q for q in nb[cur] if q in pix]) >= 3
            if at_junction and length < min_branch_m:
                pix.difference_update(path)
                removed = True
        if not removed:
            break
    return pix


def longest_path(pix, res):
    idx = {p: i for i, p in enumerate(pix)}
    rows, cols, w = [], [], []
    for p, q in ((p, q) for p in pix for dr, dc in NEIGH for q in [(p[0] + dr, p[1] + dc)] if q in idx):
        rows.append(idx[p]); cols.append(idx[q]); w.append(_step(p, q, res))
    g = coo_matrix((w, (rows, cols)), shape=(len(idx), len(idx))).tocsr()
    d0 = dijkstra(g, indices=0)
    a = int(np.argmax(np.where(np.isfinite(d0), d0, -1)))
    d1 = dijkstra(g, indices=a)
    b = int(np.argmax(np.where(np.isfinite(d1), d1, -1)))
    nodes = list(idx)
    return float(d1[b]), nodes[a], nodes[b]


def measure(mask, res, min_branch_m):
    """Returns (metrics dict, diagnostics dict)."""
    skel, main, parts = _skeleton(mask)
    dt = ndi.distance_transform_edt(np.pad(ndi.binary_fill_holes(main), 1))[1:-1, 1:-1] * res
    pix = {tuple(p) for p in np.argwhere(skel)}
    if not pix:
        raise ValueError("Floor too small to trace a centreline")
    raw_ends = sum(1 for q in _neighbours(pix).values() if len(q) <= 1)
    pix = prune(pix, res, float(min_branch_m))
    if len(pix) == 1:                                   # round floor: skeleton is a point
        p = next(iter(pix))
        length, arms = 2 * float(dt[p]), 0
    else:
        core, a, b = longest_path(pix, res)
        length = core + float(dt[a]) + float(dt[b])     # skeleton stops about a half-width short of each end
        arms = sum(1 for q in _neighbours(pix).values() if len(q) == 1)
    area = float(main.sum() * res ** 2)
    width = area / length if length else float("nan")
    return ({"FLOOR_CENTERLINE_LENGTH": length / 1000, "FLOOR_MEAN_WIDTH": width / 1000,
             "FLOOR_ELONGATION_CL": length / width if width else None, "FLOOR_ARM_COUNT": arms},
            {"centreline_part_area_km2": area / 1e6, "floor_parts": int(parts),
             "skeleton_end_points_before_pruning": int(raw_ends), "min_branch_m": float(min_branch_m)})


def setting(z, mask, res, ring_m, rise_m, regional_m):
    """Where the floor sits in the terrain, from the DEM around it.

    Local ring = cells within ring_m of the floor (outside it).
      enclosure  = share of ring cells at least rise_m ABOVE the floor median
      drop       = share of ring cells at least rise_m BELOW the floor median (plateau edges)
      relief     = median ring elevation minus floor median
    Regional ring = cells within regional_m of the floor.
      regional position = share of regional cells lower than the floor median
                          (0 = floor is the lowest land around, 1 = the highest)
    Valid fractions compare ring cells inside the DEM window with the geometric ring
    size, so a window too small for the ring can be flagged.
    """
    filled = ndi.binary_fill_holes(mask)
    dist = ndi.distance_transform_edt(~filled) * res
    floor_z = float(np.nanmedian(z[mask]))
    out = {}

    def ring_size(radius):
        pad = int(radius // res) + 1
        pd = ndi.distance_transform_edt(~np.pad(filled, pad)) * res
        return int(((pd > 0) & (pd <= radius)).sum())

    ring = (dist > 0) & (dist <= ring_m) & np.isfinite(z)
    if ring.any():
        rz = z[ring]
        out.update(FLOOR_ENCLOSURE=float(np.mean(rz - floor_z >= rise_m)),
                   FLOOR_DROP=float(np.mean(floor_z - rz >= rise_m)),
                   FLOOR_SURROUND_RELIEF=float(np.median(rz) - floor_z))
    else:
        out.update(FLOOR_ENCLOSURE=None, FLOOR_DROP=None, FLOOR_SURROUND_RELIEF=None)
    out["FLOOR_RING_VALID_FRACTION"] = float(ring.sum() / ring_size(ring_m))
    reg = (dist > 0) & (dist <= regional_m) & np.isfinite(z)
    out["FLOOR_REGIONAL_POSITION"] = float(np.mean(z[reg] < floor_z)) if reg.any() else None
    out["FLOOR_REGIONAL_VALID_FRACTION"] = float(reg.sum() / ring_size(regional_m))
    return out


KEYS = {"enclosure": "FLOOR_ENCLOSURE", "drop": "FLOOR_DROP", "regional": "FLOOR_REGIONAL_POSITION",
        "relief": "FLOOR_SURROUND_RELIEF", "elev_mean": "FLOOR_ELEV_MEAN", "elongation": "FLOOR_ELONGATION_CL",
        "area": "FLOOR_AREA"}

DEFAULT_TYPES = [
    {"type": "coastal plain", "elev_mean_max": 50, "enclosure_max": 0.3},
    {"type": "plateau", "drop_min": 0.15, "regional_min": 0.6},
    {"type": "highland basin", "enclosure_min": 0.6, "regional_min": 0.6},
    {"type": "intermontane valley", "enclosure_min": 0.6},
    {"type": "partly enclosed valley", "enclosure_min": 0.3},
    {"type": "open valley or plain"},
]


def landform_type(metrics, rules):
    """First rule whose every <key>_min / <key>_max condition holds. Missing measures fail the rule."""
    for rule in rules:
        ok = True
        for k, v in rule.items():
            if k == "type":
                continue
            key, bound = k.rsplit("_", 1)
            val = metrics.get(KEYS.get(key, key))
            if val is None or (bound == "min" and val < float(v)) or (bound == "max" and val > float(v)):
                ok = False
                break
        if ok:
            return rule["type"], rule
    return "unclassified", {}


def form_label(metrics, opt):
    """(label, evidence, landform type). Shape from the centreline; type from the setting rules."""
    e, arms = metrics.get("FLOOR_ELONGATION_CL"), metrics.get("FLOOR_ARM_COUNT")
    if e is None:
        shape = "unknown shape"
    elif arms == 0 or e < float(opt.get("oval_min", 1.5)):
        shape = "basin-shaped"
    elif e >= float(opt.get("elongated_min", 3)):
        shape = "elongated"
    else:
        shape = "oval"
    if arms is not None and arms >= int(opt.get("branched_min_arms", 3)):
        shape += ", branched"
    evidence = [f"elongation_cl={e:.2f}" if e is not None else "", f"arms={arms}"]
    kind = None
    if metrics.get("FLOOR_ENCLOSURE") is not None:
        kind, rule = landform_type(metrics, opt.get("landform_types", DEFAULT_TYPES))
        for name in ("FLOOR_ENCLOSURE", "FLOOR_DROP", "FLOOR_REGIONAL_POSITION", "FLOOR_SURROUND_RELIEF"):
            if metrics.get(name) is not None:
                evidence.append(f"{name.replace('FLOOR_', '').lower()}={metrics[name]:.2f}")
        mins = float(opt.get("ring_min_valid", .7))
        if (metrics.get("FLOOR_RING_VALID_FRACTION") or 0) < mins or \
                (metrics.get("FLOOR_REGIONAL_VALID_FRACTION") or 0) < mins:
            kind += " (DEM window too small: check)"
    label = f"{kind} ({shape})" if kind else f"{shape} valley"
    return label, "; ".join(x for x in evidence if x), kind or ""
