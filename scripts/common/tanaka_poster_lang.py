"""Words of the Tanaka map poster in one language (v0.13.0).

The map itself (relief, contours, place names, scale bar, north star) is the same in every language;
only the words change:

  title / subtitle        area.title_<lang>, area.subtitle_<lang> (areas.csv columns); default: as written
  colour-scale label      render.color_scale.label_<lang>; default: catalogue (Altura (m))
  credits                 render.credits_<lang>; default: render.credits as written (licence wording)
  profile titles          elevation_graph.profiles.items[].name_<lang>; default: the English name
  graph axes, notes       catalogue (Distancia (km), Exageración vertical…)
  summary panel           catalogue (see valley_summary.py)

English returns the inputs unchanged, so English posters are exactly as before.
"""
from common.i18n import t, area_text, comma


def _graph(graph, cfg, lang):
    if graph is None:
        return None
    items_cfg = {p.get("id"): p for p in
                 (((cfg.get("render") or {}).get("elevation_graph") or {}).get("profiles") or {}).get("items", [])}
    words = {"distance_axis": t("distance_km", lang), "value_axis": t("elevation_m", lang),
             "vertical_exaggeration": t("vertical_exaggeration", lang),
             "share_axis": t("share_area_pct", lang), "area_axis": t("area_km2", lang),
             "histogram_title": t("land_by_elevation", lang)}

    def one(g):
        lab = {**(g.get("labels") or {}), **words}         # English axis words replaced by the catalogue
        name = items_cfg.get(g.get("id"), {}).get(f"name_{lang}")
        lab["profile_title"] = name or (g.get("labels") or {}).get("profile_title") or t("elevation_profile", lang)
        return {**g, "labels": lab}

    if graph.get("kind") == "profiles":
        return {**graph, "items": [one(g) for g in graph["items"]]}
    return one(graph)


def localize(cfg, area, rcfg, graph, lang):
    """(area, render settings, graph) for a poster in `lang`; English: unchanged inputs."""
    if lang == "en":
        return {**area, "_morph_suffix": " & valley-floor morphology"}, rcfg, graph
    a = {**area, "title": area_text(area, "title", lang), "subtitle": area_text(area, "subtitle", lang),
         "_morph_suffix": " · " + t("floor_morphology", lang)}
    r = dict(rcfg)
    cs = dict(r.get("color_scale") or {"show": True})
    cs["label"] = cs.get(f"label_{lang}") or t("elevation_m", lang)
    r["color_scale"] = cs
    if r.get(f"credits_{lang}"):
        r["credits"] = r[f"credits_{lang}"]
    r["_lang"], r["_comma"] = lang, comma(cfg, lang)
    return a, r, _graph(graph, cfg, lang)
