"""Anscombe's quartet. The bed plays the shared regression line; the points disagree with it."""

import altair as alt
import numpy as np
import pandas as pd
from vega_datasets import data

import auralize as au

from examples.theme import AQUA, MUTED, SURFACE, themed

X, Y = (3, 20), (2, 14)
PITCH = ("A2", "A5")  # 3 semitones per unit of y
PHRASE, GAP, LEAD = 7.5, 1.5, 0.6
STRUM = 0.03  # points that share an x are strummed, lowest first
NAMES = ["I", "II", "III", "IV"]


def load():
    df = data.anscombe().rename(columns={"Series": "dataset", "X": "x", "Y": "y"})
    df["phrase"] = df.dataset.map(NAMES.index)
    df = df.sort_values(["phrase", "x", "y"]).reset_index(drop=True)
    df["start"] = LEAD + df.phrase * (PHRASE + GAP)
    df["at"] = df.start + au.scale(df.x, X, (0, PHRASE))
    ties = df.groupby(["phrase", "x"])
    df["at"] += STRUM * (ties.cumcount() - (ties.y.transform("size") - 1) / 2)
    return df


def fit(df):
    """One least-squares line per dataset (they agree to two decimals)."""
    return [np.polyfit(g.x, g.y, 1) for _, g in df.groupby("phrase")]


def build():
    df = load()
    lines = fit(df)
    ends = pd.DataFrame([{"dataset": n, "x": x, "y": np.polyval(p, x)}
                         for n, p in zip(NAMES, lines) for x in X])

    x = alt.X("x:Q", scale=alt.Scale(domain=X, nice=False), axis=alt.Axis(values=[5, 10, 15, 20]))
    y = alt.Y("y:Q", scale=alt.Scale(domain=Y, nice=False), axis=alt.Axis(values=[4, 8, 12]))
    size = dict(width=235, height=330)
    line = alt.Chart(ends, name="fit").mark_line(color=MUTED, strokeWidth=1.5, strokeDash=[6, 4]).encode(x=x, y=y)
    dots = alt.Chart(df, name="dots").mark_circle(color=AQUA, size=150, opacity=1, stroke=SURFACE,
                                                  strokeWidth=2).encode(x=x, y=y)
    panels = [
        alt.layer(line.transform_filter(alt.datum.dataset == n), dots.transform_filter(alt.datum.dataset == n))
        .properties(title=alt.Title(f"Dataset {n}", color="#efefef", fontSize=15, fontWeight="normal"), **size)
        for n in NAMES
    ]
    chart = themed(alt.hconcat(*panels, spacing=34))

    starts = [LEAD + i * (PHRASE + GAP) for i in range(4)]
    sound = au.Soundscape(starts[-1] + PHRASE + 2.0)
    sound.drone("summary", [[s, s + PHRASE] for s in starts],
                [au.scale(np.polyval(p, X), Y, PITCH) for p in lines], db=-9)
    sound.notes("points", df["at"], au.scale(df.y, Y, PITCH), voice="mallet",
                pan=au.scale(df.x, X, (-0.8, 0.8)))
    grid = np.array([5, 10, 15, 20])
    sound.ticks("ruler", np.concatenate([s + au.scale(grid, X, (0, PHRASE)) for s in starts]),
                pan=np.tile(au.scale(grid, X, (-0.8, 0.8)), 4), db=-12)

    key = lambda *values: au.Soundscape(2.6).notes(  # noqa: E731
        "key", 0.1 + 0.6 * np.arange(len(values)), au.scale(values, Y, PITCH))
    return au.Scene(
        id="anscombe",
        title="Four datasets share one summary. Do they share a shape?",
        cue="Listen for the rising drone, and for how far the notes stray from it.",
        takeaway="The drone is the regression line, and it is the same drone four times. Only the points tell the datasets apart.",
        chart=chart,
        sound=sound,
        curtains=[(i, s, s + PHRASE) for i, s in enumerate(starts)],
        reveals={"dots": df["at"]},
        readout=[(0, "")] + [(s, f"Dataset {n}") for n, s in zip(NAMES, starts)],
        layers=[
            ("points", "Each point is a note: height is pitch, left to right is time and pan",
             "Pitch is the most used and most intuitive channel for quantity. The voice never changes, because nothing about the voice is data."),
            ("summary", "The drone glides along the fitted line",
             "A note on the line melts into the drone. A note off the line stands clear of it, so the residual is audible."),
            ("ruler", "Clicks at x = 5, 10, 15, 20",
             "Without a ruler, the long silence in dataset IV has no size."),
        ],
        keys=[("y = 4, 8, 12", key(4, 8, 12))],
        credit="Anscombe (1973), via vega_datasets",
    )

