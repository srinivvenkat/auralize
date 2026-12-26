"""Read an Altair chart and propose a soundscape for it.

The defaults follow the chart: what is laid out along x is laid out in time and
in pan, y becomes pitch, colour becomes voice, size becomes loudness, and small
multiples become phrases. Anything this module cannot translate raises an error
rather than producing a sound that disagrees with the picture.
"""

import numpy as np
import pandas as pd

from .scales import scale
from .soundscape import Soundscape

VOICE_ORDER = ("mallet", "glass", "pluck")
_FACETS = ("column", "row", "facet")


def _encodings(chart):
    spec = chart.to_dict()
    if "encoding" not in spec:
        raise ValueError("from_chart reads single-view charts; compose layers with Soundscape")
    if spec.get("transform"):
        raise ValueError("chart transforms run in Vega; apply them in pandas first")
    out = {}
    for channel, enc in spec["encoding"].items():
        if "field" not in enc:
            continue
        if enc.get("bin") or enc.get("aggregate") or enc.get("timeUnit"):
            raise ValueError(f"{channel} is binned or aggregated in Vega; do it in pandas first")
        out[channel] = enc
    return out


def _numbers(series):
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.astype("int64").to_numpy(dtype=float)
    if not pd.api.types.is_numeric_dtype(series):
        raise ValueError(f"{series.name} must be numeric or datetime")
    return series.to_numpy(dtype=float)


def _domain(enc, values):
    explicit = (enc.get("scale") or {}).get("domain")
    if explicit and not isinstance(explicit[0], (dict, str)):
        return tuple(explicit)
    lo, hi = float(values.min()), float(values.max())
    return (lo, hi) if hi > lo else (lo - 0.5, hi + 0.5)


def from_chart(chart, seconds=8.0, gap=1.0, pitch=("A2", "A5")):
    """Return (soundscape, onsets), with one onset in seconds per row of the chart's data."""
    enc = _encodings(chart)
    if "x" not in enc or "y" not in enc:
        raise ValueError("from_chart needs both an x and a y field")
    df = chart.data
    if not isinstance(df, pd.DataFrame):
        raise ValueError("from_chart needs a chart built from a pandas DataFrame")
    x, y = _numbers(df[enc["x"]["field"]]), _numbers(df[enc["y"]["field"]])

    facet = next((enc[c]["field"] for c in _FACETS if c in enc), None)
    if facet:
        panels = sorted(df[facet].unique())
        panel = df[facet].map({p: i for i, p in enumerate(panels)}).to_numpy()
    else:
        panels, panel = [None], np.zeros(len(df), dtype=int)

    dx = _domain(enc["x"], x)
    onsets = 0.5 + panel * (seconds + gap) + scale(x, dx, (0, seconds))

    voice = VOICE_ORDER[0]
    if "color" in enc:
        groups = sorted(df[enc["color"]["field"]].unique())
        if len(groups) > len(VOICE_ORDER):
            raise ValueError(f"{len(groups)} colour groups; listeners track about {len(VOICE_ORDER)}")
        voice = df[enc["color"]["field"]].map(dict(zip(groups, VOICE_ORDER))).to_numpy(dtype=str)
    loudness = 0.0
    if "size" in enc:
        s = _numbers(df[enc["size"]["field"]])
        loudness = scale(s, _domain(enc["size"], s), (-18, 0))

    total = 0.5 + len(panels) * (seconds + gap) + 1.5
    sound = Soundscape(total).notes(
        "observations", onsets, scale(y, _domain(enc["y"], y), pitch), voice=voice,
        loudness=loudness, pan=scale(x, dx, (-0.8, 0.8)))
    return sound, onsets
