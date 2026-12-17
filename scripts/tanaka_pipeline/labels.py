"""Place labels on the poster: the few most important towns from OpenStreetMap.

Config `labels`: off unless show: true. Picks the top `max` places (city/town by default)
inside the map box, by OSM population, then by place rank (city before town). Cached as
GeoJSON per area box, like the roads. Place data © OpenStreetMap contributors, ODbL.

`labels.add`: places given by hand, always drawn (first, in the order given):
    add:
      - {name: "Quimistán", lon: -88.4052, lat: 15.3475}
      - {name: "Petoa", lon: -88.283, lat: 15.267, source: "Wikipedia"}   # source optional
They count towards `max`; OSM fills the remaining places. `source: none` skips OSM
entirely (only the hand-given places), so the run needs no internet for labels.
"""

import json
from rasterio.warp import transform as warp_transform

from .config import resolve
from .roads import _fetch_with_fallback, roads_config   # same Overpass servers and retries

DEFAULTS = {"show": False, "source": "osm", "max": 3, "places": ["city", "town"],
            "cache_dir": "data/raw/labels", "fontsize": 8.5, "add": []}
RANK = {"city": 3, "town": 2, "village": 1}
CREDIT = "Places: © OpenStreetMap contributors (ODbL)."


def labels_config(cfg):
    lc = {**DEFAULTS, **(cfg.get("labels") or {})}
    if lc["show"] and lc["source"] not in ("osm", "none"):
        raise ValueError("labels.source: osm | none")
    if not 1 <= int(lc["max"]) <= 20:
        raise ValueError("labels.max: between 1 and 20")
    return lc


def _query(area, places):
    s, w, n, e = area["south"], area["west"], area["north"], area["east"]
    sel = "|".join(places)
    return f'[out:json][timeout:60];node["place"~"^({sel})$"]["name"]({s},{w},{n},{e});out;'


def _to_features(payload):
    feats = []
    for el in payload.get("elements", []):
        t = el.get("tags", {})
        pop = str(t.get("population", "")).replace(",", "").replace(".", "").replace(" ", "")
        feats.append({"type": "Feature",
                      "properties": {"osm_id": el.get("id"), "name": t.get("name", ""),
                                     "place": t.get("place", ""),
                                     "population": int(pop) if pop.isdigit() else None},
                      "geometry": {"type": "Point", "coordinates": [el["lon"], el["lat"]]}})
    return {"type": "FeatureCollection", "features": feats}


def _fetch(cfg, area, lc):
    """Overpass through the roads module's server list (main + mirrors, retries)."""
    import urllib.parse
    import urllib.request

    def one(url):
        q = _query(area, lc["places"])
        req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                     headers={"User-Agent": "tanaka_pipeline (open research pipeline)"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return _to_features(json.loads(r.read().decode("utf-8")))

    return _fetch_with_fallback(roads_config(cfg), area, fetch=one)


def manual_features(lc, area):
    """Hand-given places from labels.add, as features; warns about any outside the box."""
    feats = []
    for i, p in enumerate(lc.get("add") or []):
        try:
            name, lon, lat = str(p["name"]), float(p["lon"]), float(p["lat"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"labels.add[{i}]: needs name, lon and lat, got {p!r}")
        if not (area["west"] <= lon <= area["east"] and area["south"] <= lat <= area["north"]):
            print(f"      labels: {name} ({lon}, {lat}) is outside the map box; not drawn")
            continue
        feats.append({"type": "Feature",
                      "properties": {"osm_id": None, "name": name, "place": "manual",
                                     "population": None,
                                     "source": str(p.get("source", "config labels.add"))},
                      "geometry": {"type": "Point", "coordinates": [lon, lat]}})
    return feats


def pick(fc, n):
    """The n most important places: population first, then city before town, then name."""
    feats = [f for f in fc.get("features", []) if f["properties"].get("name")]
    feats.sort(key=lambda f: (-(f["properties"].get("population") or 0),
                              -RANK.get(f["properties"].get("place"), 0),
                              f["properties"]["name"]))
    return feats[:int(n)]


def get_labels(cfg, area, refresh=False):
    """(list of features, source) or ([], None). Never stops the run."""
    lc = labels_config(cfg)
    if not lc["show"]:
        return [], None
    manual = manual_features(lc, area)
    room = int(lc["max"]) - len(manual)
    if lc["source"] == "none" or room <= 0:
        chosen = manual
        print(f"      labels: {', '.join(f['properties']['name'] for f in chosen) or 'none'}"
              " (from config)")
        return chosen, ("config" if chosen else None)
    osm, src = _osm_places(cfg, area, lc, refresh)
    taken = {f["properties"]["name"].casefold() for f in manual}
    extra = [f for f in pick(osm, int(lc["max"]) + len(manual))
             if f["properties"]["name"].casefold() not in taken][:room]
    chosen = manual + extra
    print(f"      labels: {', '.join(f['properties']['name'] for f in chosen) or 'none found'}")
    if not chosen:
        print("      labels: tip - small valleys may only have villages: "
              "places: [city, town, village], or give them with labels.add")
    if manual and extra:
        src = f"config + {src}"
    elif manual:
        src = "config"
    return chosen, src


def _osm_places(cfg, area, lc, refresh=False):
    """OSM places in the box (cached), or an empty collection if no server answers."""
    cache = resolve(cfg, lc["cache_dir"])
    cache.mkdir(parents=True, exist_ok=True)
    tag = f"{area['west']:.3f}_{area['south']:.3f}_{area['east']:.3f}_{area['north']:.3f}"
    out = cache / f"osm_places_{area['area_id']}_{tag}_{'-'.join(lc['places'])}.geojson"
    if out.exists() and not refresh:
        with open(out, encoding="utf-8") as f:
            fc = json.load(f)
        src = f"cache:{out.name}"
    else:
        try:
            fc, src = _fetch(cfg, area, lc)
        except (OSError, ValueError) as e:
            print(f"      labels: no Overpass server answered ({e}); OSM places skipped")
            return {"type": "FeatureCollection", "features": []}, None
        with open(out, "w", encoding="utf-8") as f:
            json.dump(fc, f, ensure_ascii=False)
    return fc, src


def draw_labels(ax, feats, crs, frame_bounds, ink, paper, fontsize=8.5):
    """A dot and the name, with a paper-coloured halo; name on the side with more room."""
    import matplotlib.patheffects as pe
    if not feats:
        return
    left, right, bottom, top = frame_bounds
    lons = [f["geometry"]["coordinates"][0] for f in feats]
    lats = [f["geometry"]["coordinates"][1] for f in feats]
    xs, ys = warp_transform("EPSG:4326", crs, lons, lats)
    halo = [pe.withStroke(linewidth=2.6, foreground=paper)]
    for f, x, y in zip(feats, xs, ys):
        if not (left <= x <= right and bottom <= y <= top):
            continue
        ax.plot(x, y, "o", ms=3.6, mfc=ink, mec=paper, mew=0.9, zorder=7, gid="label_dot")
        right_side = (x - left) < 0.75 * (right - left)
        dx = 0.008 * (right - left) * (1 if right_side else -1)
        t = ax.text(x + dx, y, f["properties"]["name"], ha="left" if right_side else "right",
                    va="center", color=ink, fontsize=fontsize, fontweight="bold", zorder=7)
        t.set_path_effects(halo)
        t.set_gid("label")
