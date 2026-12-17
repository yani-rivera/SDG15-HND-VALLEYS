"""Known events (hurricanes, El Niño, dams…) shown on the time-series posters.

Config (top level, shared by every poster):

    events:
      - {label: "Eta & Iota", start: "2020-11", end: "2020-11", kind: storm,
         source: "NHC Tropical Cyclone Reports AL292020, AL312020"}
      - {label: "El Niño", start: "2023-06", end: "2024-05", kind: climate, source: "NOAA CPC ONI"}

start/end are YYYY or YYYY-MM. Every event must say where it comes from (source).
"""
from datetime import date

KIND_COLORS = {"storm": "#3A78B5", "climate": "#B5853B", "human": "#8A8178"}


def _ym(v, end=False):
    s = str(v).strip()
    if len(s) == 4:
        return int(s), 12 if end else 1
    y, m = s.split("-")[:2]
    if not 1 <= int(m) <= 12:
        raise ValueError(f"events: bad month in {s}")
    return int(y), int(m)


def parse(cfg):
    out = []
    for e in cfg.get("events") or []:
        missing = [k for k in ("label", "start", "source") if not str(e.get(k, "")).strip()]
        if missing:
            raise ValueError(f"events: entry {e.get('label', '?')} missing {', '.join(missing)}")
        s, en = _ym(e["start"]), _ym(e.get("end", e["start"]), end=True)
        if en < s:
            raise ValueError(f"events: {e['label']} ends before it starts")
        item = {"label": str(e["label"]), "start": s, "end": en, "kind": str(e.get("kind", "other")),
                "source": str(e["source"])}
        for k, v in e.items():                      # label_es, label_fr…: the label in other languages
            if str(k).startswith("label_") and str(v).strip():
                item[k] = str(v)
        out.append(item)
    return out


def as_records(events):
    return [{"label": e["label"], "start": f"{e['start'][0]}-{e['start'][1]:02d}",
             "end": f"{e['end'][0]}-{e['end'][1]:02d}", "kind": e["kind"], "source": e["source"],
             **{k: v for k, v in e.items() if k.startswith("label_")}} for e in events]


def localized(events, lang="en"):
    """Copies of the events with 'label' in that language (label_es…), English when not given."""
    return [{**e, "label": e.get(f"label_{lang}", e["label"])} for e in events]


def label_rows(events, y0, y1):
    """Row index per event so labels of overlapping or nearby events never sit on the same line.
    'Nearby' scales with the axis span, since a label takes more years on a long axis."""
    gap = max(1, (y1 - y0) // 7)
    rows, ends = [], []
    for e in sorted(events, key=lambda e: e["start"]):
        a, b = max(e["start"][0], y0), min(e["end"][0], y1)
        for r, last in enumerate(ends):
            if a > last + gap:
                ends[r] = b
                rows.append((e, r))
                break
        else:
            ends.append(b)
            rows.append((e, len(ends) - 1))
    return rows


def draw_years(ax, events, y0, y1, fg, label=True):
    """Shade each event's years; labels stacked in rows above the plot, clear of each other.
    Returns the number of label rows used (so the caller can lift the panel title)."""
    shown = [e for e in events if not (e["end"][0] < y0 or e["start"][0] > y1)]
    for e in shown:
        a, b = max(e["start"][0], y0), min(e["end"][0], y1)
        ax.axvspan(a - .4, b + .4, color=KIND_COLORS.get(e["kind"], fg), alpha=.10, lw=0, zorder=0)
    if not label or not shown:
        return 0
    rows = label_rows(shown, y0, y1)
    for e, r in rows:
        a, b = max(e["start"][0], y0), min(e["end"][0], y1)
        ax.text((a + b) / 2, 1.01 + .065 * r, e["label"], transform=ax.get_xaxis_transform(), ha="center",
                va="bottom", fontsize=7.5, color=KIND_COLORS.get(e["kind"], fg), clip_on=False)
    return 1 + max(r for _, r in rows)


def months_in(e):
    y, m = e["start"]
    while (y, m) <= e["end"]:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def footer_text(events, width=None, lang="en"):
    """One line per event when width is given (wrapped), else a single joined line.
    lang: the word between the two dates ('to' / 'a'); labels are taken as given (see localized)."""
    from common.i18n import t
    to = t("to", lang)
    parts = [f"{e['label']} ({e['start'][0]}-{e['start'][1]:02d}"
             + ("" if e["start"] == e["end"] else f" {to} {e['end'][0]}-{e['end'][1]:02d}")
             + f"; {e['source']})" for e in events]
    if width:
        import textwrap
        return "\n".join(textwrap.fill(p, width) for p in parts)
    return " · ".join(parts)


def n_months(e):
    return (e["end"][0] - e["start"][0]) * 12 + e["end"][1] - e["start"][1] + 1
