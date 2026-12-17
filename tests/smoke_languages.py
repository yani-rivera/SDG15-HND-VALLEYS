"""v0.13.0 poster languages:  MPLBACKEND=Agg python tests/smoke_languages.py

- render.languages [en, es] draws every vegetation and rain poster twice: English keeps the plain
  file name, Spanish adds _es;
- every label key the code uses exists in catalogs/labels/labels.csv, with a Spanish cell;
- events take label_es; a missing label_es falls back to the English label;
- an unknown language stops the run with a clear message;
- the summary panel: ° instead of "degree", rounding per unit, a suggested type from the measures.
No network: the fake scenes and rain grids of the other smoke tests.
"""
import csv
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from common import i18n  # noqa: E402
from rain import rainfall  # noqa: E402
from vegetation import vegetation  # noqa: E402
import smoke_v0_12_12 as v12  # noqa: E402
from smoke_rainfall import fake_reader  # noqa: E402

EVENTS = [{"label": "Eta & Iota", "label_es": "Eta e Iota", "start": "2020-11", "end": "2020-11", "kind": "storm",
           "source": "NHC"},
          {"label": "El Niño", "start": "2023-06", "end": "2024-05", "kind": "climate", "source": "NOAA CPC"}]
OUT = Path(tempfile.mkdtemp())


def catalogue_complete():
    """Every t('key') in the code is a row of labels.csv, and every row has Spanish."""
    with (ROOT / "catalogs" / "labels" / "labels.csv").open(encoding="utf-8-sig") as f:
        rows = {r["key"]: r for r in csv.DictReader(f)}
    used = set()
    for p in (ROOT / "scripts").glob("*.py"):
        used |= set(re.findall(r"""\bt\(\s*['"]([A-Za-z_\-]+)['"]\s*[,)]""", p.read_text(encoding="utf-8")))
    missing = used - set(rows)
    assert not missing, f"labels missing from the catalogue: {sorted(missing)}"
    empty = [k for k, r in rows.items() if not r["es"].strip()]
    assert not empty, f"labels without Spanish: {empty}"
    assert len(i18n.months("es")) == 12 and i18n.months("es")[0] == "Ene"
    assert i18n.season_text("m08", "es") == "agosto" and i18n.season_text("dry", "es") == "seca"
    assert i18n.num(1234.5, ",.1f", True) == "1.234,5" and i18n.num(1234.5, ",.1f") == "1,234.5"


def vegetation_both():
    v12.with_today(date(2025, 3, 1))
    seasons = {f"m{m:02d}": {"months": [m]} for m in range(1, 13)}
    cfg = {"_project_root": str(OUT), "area_id": "TEST", "valley_uid": "V", "events": EVENTS,
           "workflow": {"vegetation_indicators": True, "valley_delineation": True},
           "valley_bottom": {"hexagons": {"enabled": False}},
           "vegetation": {"series": ["sentinel2"], "years": [2023, 2024], "seasons": seasons, "buffer_m": 100,
                          "block_px": 64, "workers": 1, "change_maps": [["m08", "m09"]]},
           "render": {"languages": ["es", "en"], "dpi": 70, "posters": {"vegetation": {"enabled": True}}}}
    assert vegetation.configure(cfg)
    out = OUT / "veg"
    out.mkdir()
    x0, y0 = 600000, 1640000
    paths, _ = vegetation.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic", "subtitle_es": "Sintético"},
                              {"polygons": [box(x0, y0, x0 + 2000, y0 + 1000)], "cells": []},
                              "EPSG:32616", out, search_fn=v12.fake_search)
    names = {str(Path(p).relative_to(out)) for p in paths}
    for n in ("en/vegetation_TEST.png", "es/vegetation_TEST.png", "en/vegetation_calendar_TEST.png",
              "es/vegetation_calendar_TEST.png", "en/vegetation_change_TEST_m08_m09.png",
              "es/vegetation_change_TEST_m08_m09.png"):
        assert n in names, (n, sorted(names))                  # posters: one folder per language
    assert "vegetation_indicators_valley.csv" in names        # data: stays in the run folder
    return out


def rain_both():
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", "EPSG:32616", always_xy=True).transform
    x0, y0 = t(-86.1, 14.75)
    cfg = {"_project_root": str(OUT), "area_id": "TEST", "valley_uid": "V", "events": EVENTS,
           "workflow": {"rainfall": True, "valley_delineation": True},
           "rainfall": {"years": [2015, 2024], "baseline": [2015, 2024]},
           "render": {"languages": ["en", "es"], "decimal_comma": True, "dpi": 70, "language_folders": False}}
    assert rainfall.configure(cfg)
    out = OUT / "rain"
    out.mkdir()
    paths, _ = rainfall.run(cfg, {"title": "Test Valley", "title_es": "Valle de Prueba"},
                            {"polygons": [box(x0, y0, x0 + 8000, y0 + 4000)]}, "EPSG:32616", out, reader=fake_reader)
    names = {Path(p).name for p in paths}
    assert {"rainfall_TEST.png", "rainfall_TEST_es.png"} <= names, names      # language_folders: false = flat
    return out


def events_and_errors():
    from common.events import parse, localized, footer_text
    ev = localized(parse({"events": EVENTS}), "es")
    assert ev[0]["label"] == "Eta e Iota" and ev[1]["label"] == "El Niño"
    assert " a 2024-05" in footer_text(ev, lang="es") and " to 2024-05" in footer_text(parse({"events": EVENTS}))
    try:
        i18n.languages({"render": {"languages": ["en", "fr"]}})
        raise AssertionError("unknown language accepted")
    except ValueError as e:
        assert "fr" in str(e)
    assert i18n.languages({"render": {"languages": ["es", "en"]}}) == ["en", "es"]
    assert i18n.languages({}) == ["en"]


def summary_panel():
    from valley import valley_summary as vs
    run = OUT / "run1"
    run.mkdir()
    metrics = [("FLOOR_AREA", "727.19", "km2"), ("FLOOR_CENTERLINE_LENGTH", "89.98", "km"),
               ("FLOOR_MEAN_WIDTH", "8.08", "km"), ("FLOOR_ELONGATION_CL", "11.1", "1"),
               ("FLOOR_ARM_COUNT", "58", "1"), ("FLOOR_ENCLOSURE", "0.36", "1"),
               ("FLOOR_ELEV_MEAN", "356.49", "m"), ("FLOOR_SLOPE_MEAN", "1.78", "degree"),
               ("FLOOR_RING_VALID_FRACTION", "1.0", "1"), ("FLOOR_REGIONAL_VALID_FRACTION", "0.9", "1")]
    with (run / "valley_metrics.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["valley_uid", "run_id", "metric_code", "value", "unit", "quality_flag"])
        for c, v, u in metrics:
            w.writerow(["V", run.name, c, v, u, "not_flagged"])
    cfg = {"valley_uid": "V", "render": {"valley_summary": {"show": True, "measures": [m[0] for m in metrics[:8]]}}}
    s = vs.prepare(cfg, run)
    vals = dict(s["items"])
    assert vals["FLOOR_SLOPE_MEAN"] == "1.8°", vals
    assert vals["FLOOR_ELEV_MEAN"] == "356 m" and vals["FLOOR_CENTERLINE_LENGTH"] == "90.0 km"
    assert vals["FLOOR_AREA"] == "727.19 km²" and vals["FLOOR_MEAN_WIDTH"] == "8.1 km"
    assert s["suggested"] == {"kind": "partly enclosed valley", "shape": ["elongated", "branched"],
                              "window_check": False}, s["suggested"]
    line_en, line_es = vs.classification_line(s, "en"), vs.classification_line(s, "es")
    assert line_en == ("Type: partly enclosed valley (elongated, branched) — suggested by the measures; "
                       "pending review"), line_en
    assert line_es.startswith("Tipo: valle parcialmente cerrado (alargado, ramificado)"), line_es
    from valley.valley_shape import form_label                         # same answer as valley_profile.csv
    lab = form_label({"FLOOR_ELONGATION_CL": 11.1, "FLOOR_ARM_COUNT": 58, "FLOOR_ENCLOSURE": .36,
                      "FLOOR_RING_VALID_FRACTION": 1.0, "FLOOR_REGIONAL_VALID_FRACTION": .9}, {})[0]
    assert lab == "partly enclosed valley (elongated, branched)", lab
    cfg["render"]["valley_summary"]["type_text"] = {"en": "elongated open corridor valley",
                                                    "es": "valle corredor alargado y abierto"}
    s = vs.prepare(cfg, run)
    assert vs.classification_line(s, "es") == "Tipo: valle corredor alargado y abierto"
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(10, 4))
    vs.draw(fig, s, 0, 4, "#2b2620", "es")
    fig.savefig(OUT / "summary_es.png", dpi=80)
    plt.close(fig)


def main():
    catalogue_complete()
    events_and_errors()
    summary_panel()
    v = vegetation_both()
    r = rain_both()
    print("ok languages:", v, r, OUT)


if __name__ == "__main__":
    main()
