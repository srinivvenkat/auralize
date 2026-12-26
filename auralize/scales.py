"""Scales from data units to perceptual units.

Every sound channel is expressed in a unit in which equal steps sound roughly
equal: semitones for pitch, decibels for loudness, -1..1 for pan and
brightness. A linear scale into those units is therefore perceptually linear
in the data, which is the property we want from a y-axis.
"""

import re

import numpy as np

_STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(note):
    """MIDI number for a note name such as "A3" or "F#4" (numbers pass through)."""
    if not isinstance(note, str):
        return float(note)
    m = re.fullmatch(r"([A-G])([#b]?)(-?\d)", note)
    if not m:
        raise ValueError(f"not a note name: {note!r}")
    name, accidental, octave = m.groups()
    return float(_STEP[name] + {"#": 1, "b": -1, "": 0}[accidental] + 12 * (int(octave) + 1))


def scale(values, domain, range, clamp=False):
    """Map values linearly from a data domain to a sound range.

    `range` may be note names or numbers. Reversing it reverses the polarity.
    Values outside the domain raise unless `clamp` is set, because a silently
    clipped value is a silently wrong sound.
    """
    v = np.asarray(values, dtype=float)
    d0, d1 = domain
    r0, r1 = (midi(r) for r in range)
    if not np.isfinite(v).all():
        raise ValueError("missing values: decide how a gap should sound before scaling")
    lo, hi = min(d0, d1), max(d0, d1)
    if clamp:
        v = np.clip(v, lo, hi)
    elif v.size and (v.min() < lo or v.max() > hi):
        raise ValueError(f"values {v.min():g}..{v.max():g} fall outside the domain {lo:g}..{hi:g}")
    return r0 + (v - d0) / (d1 - d0) * (r1 - r0)
