"""Poster languages (v0.13.0).

Every poster word lives in catalogs/labels/labels.csv (columns key, en, es, ...): no text is
translated inside the code. A new language is a new column; a missing cell falls back to English.

Config (all optional):

    render:
      languages: [en, es]      # one poster per language; default [en]
      decimal_comma: false     # true writes 0,52 instead of 0.52 in languages other than English
                               #   (Honduras uses the decimal point, so the default is false)
    area:
      title_es: ...            # optional Spanish title/subtitle; default: the same as title/subtitle
      subtitle_es: ...
    events:
      - {label: "Eta & Iota", label_es: "Eta e Iota", ...}

Where posters go (poster_path):
  - one language only: as always, in the run folder (vegetation_JCAT.png);
  - two or more, render.language_folders: true (default): one folder per language inside the run folder,
    same file names (en/vegetation_JCAT.png, es/vegetation_JCAT.png). Data files stay in the run folder;
  - render.language_folders: false: flat, English with the plain name, others with a suffix (_es).
"""
import csv
from pathlib import Path

_HERE = Path(__file__).resolve().parents[2]
_CACHE = {}


def _table(root=None):
    path = Path(root or _HERE) / "catalogs" / "labels" / "labels.csv"
    if not path.exists():                              # a config folder without the catalogue
        path = _HERE / "catalogs" / "labels" / "labels.csv"
    key = str(path)
    if key not in _CACHE:
        with path.open(encoding="utf-8-sig", newline="") as f:
            _CACHE[key] = {r["key"]: r for r in csv.DictReader(f)}
    return _CACHE[key]


def languages(cfg):
    """The poster languages, English first if present; checked against the catalogue."""
    langs = (cfg.get("render") or {}).get("languages") or ["en"]
    if isinstance(langs, str):
        langs = [langs]
    langs = [str(x).strip().lower() for x in langs]
    cols = set(next(iter(_table(cfg.get("_project_root")).values())).keys()) - {"key"}
    bad = [x for x in langs if x not in cols]
    if bad:
        raise ValueError(f"render.languages {bad}: not a column of catalogs/labels/labels.csv {sorted(cols)}")
    return sorted(dict.fromkeys(langs), key=lambda x: x != "en")


def t(key, lang="en", **fmt):
    """The label in that language (English if the cell is empty), formatted with fmt."""
    row = _table().get(key)
    if row is None:
        raise KeyError(f"label {key!r} missing from catalogs/labels/labels.csv")
    s = (row.get(lang) or "").strip() or row["en"]
    return s.format(**fmt) if fmt else s


def months(lang="en", kind="short"):
    return t(f"months_{kind}", lang).split()


def suffix(lang):
    """'' for English (file names as before), '_es' for Spanish, and so on."""
    return "" if lang == "en" else f"_{lang}"


def area_text(area, key, lang):
    """area title/subtitle in that language: area['title_es'] if given, else the plain one."""
    return area.get(f"{key}_{lang}") or area.get(key, "")


def comma(cfg, lang):
    return lang != "en" and bool((cfg.get("render") or {}).get("decimal_comma", False))


def num(v, fmt, use_comma=False):
    """Format a number; with use_comma the decimal point becomes a comma and thousands a point."""
    s = format(v, fmt)
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".") if use_comma else s


def tick_formatter(fmt, use_comma=False):
    from matplotlib.ticker import FuncFormatter
    return FuncFormatter(lambda v, _: num(v, fmt, use_comma))


def season_text(name, lang="en"):
    """m08 -> August/agosto; dry/wet -> seca/lluviosa; anything else unchanged."""
    if len(name) == 3 and name[0] == "m" and name[1:].isdigit() and 1 <= int(name[1:]) <= 12:
        return months(lang, "long")[int(name[1:]) - 1]
    key = f"season_{name}"
    return t(key, lang) if key in _table() else name


def poster_path(cfg, base, lang, tail=""):
    """Path stem (no extension) for a poster in `lang`; see the module note. The folder is created."""
    from pathlib import Path
    base = Path(str(base))
    langs = languages(cfg)
    if len(langs) > 1 and (cfg.get("render") or {}).get("language_folders", True):
        folder = base.parent / lang
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{base.name}{tail}"
    return base.parent / f"{base.name}{tail}{suffix(lang)}"
