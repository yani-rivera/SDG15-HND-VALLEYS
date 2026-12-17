"""Event list test:  python tests/smoke_events.py — parsing, source required, month spans."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from common import events  # noqa: E402

ev = events.parse({"events": [
    {"label": "Eta & Iota", "start": "2020-11", "kind": "storm", "source": "NHC"},
    {"label": "El Niño", "start": "2023", "end": "2024", "kind": "climate", "source": "NOAA CPC ONI"}]})
assert ev[0]["start"] == (2020, 11) and ev[0]["end"] == (2020, 11)
assert ev[1]["start"] == (2023, 1) and ev[1]["end"] == (2024, 12) and len(list(events.months_in(ev[1]))) == 24
for bad in ({"label": "x", "start": "2020"}, {"label": "x", "start": "2020-13", "source": "s"},
            {"label": "x", "start": "2021", "end": "2020", "source": "s"}):
    try:
        events.parse({"events": [bad]})
        raise AssertionError(f"accepted {bad}")
    except ValueError:
        pass
print("ok  events parsed; missing source, bad month and reversed dates rejected; El Niño 2023-2024 = 24 months")
