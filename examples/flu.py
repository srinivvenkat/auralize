"""Ten flu seasons, each played against the same typical season."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import AQUA, MUTED, SURFACE, themed

WEEKS = 33  # from epidemiological week 40, early October to mid May
PERCENT = (0, 35)
PITCH = ("A2", "A5")
STEP, GAP, LEAD = 0.15, 0.95, 0.6  # seconds per week, between seasons, before the first
SHOWN = {y: f"{y}-{y % 100 + 1}" for y in range(2016, 2026)}  # every complete season on record
ROW = 5


def load():
    df = pd.read_csv(Path(__file__).parent / "data" / "flu_percent_positive.csv")
    year, week = df.epiweek // 100, df.epiweek % 100
    df["season"] = np.where(week >= 40, year, year - 1)
    df["week"] = df.groupby("season").cumcount()  # 0 is week 40
    df = df[df.week < WEEKS]
    return df[df.groupby("season").week.transform("size") == WEEKS].reset_index(drop=True)


def typical(df):
    """Median across the ten seasons, week by week."""
    return df.groupby("week").percent_positive.median()


def build():
    df = load()
    norm = typical(df)
    starts = [LEAD + i * (WEEKS * STEP + GAP) for i in range(len(SHOWN))]

    base = pd.DataFrame({"week": norm.index, "percent_positive": norm.to_numpy()})
    first = pd.Timestamp("2025-10-01")
    ticks = [((first + pd.DateOffset(months=m)) - first).days / 7 for m in (1, 3, 5, 7)]
    names = {round(t, 3): (first + pd.DateOffset(months=m)).strftime("%b") for t, m in zip(ticks, (1, 3, 5, 7))}
    label = " : ".join(f"abs(datum.value - {t}) < 0.01 ? '{n}'" for t, n in names.items()) + " : ''"
    x = alt.X("week:Q", title=None, scale=alt.Scale(domain=(0, WEEKS), nice=False),
              axis=alt.Axis(values=list(names), labelExpr=label))
    panels = []
    for i, (season, name) in enumerate(SHOWN.items()):
        y = alt.Y("percent_positive:Q", title="Flu tests positive (%)" if i % ROW == 0 else None,
                  scale=alt.Scale(domain=PERCENT, nice=False), axis=alt.Axis(values=[0, 10, 20, 30], minExtent=30))
        dash = alt.Chart(base).mark_line(color=MUTED, strokeWidth=1.5, strokeDash=[6, 4]).encode(x=x, y=y)
        dots = alt.Chart(df[df.season == season], name=f"weeks{i}").mark_circle(
            color=AQUA, size=55, opacity=1, stroke=SURFACE, strokeWidth=1).encode(x=x, y=y)
        panels.append(alt.layer(dash, dots).properties(
            width=185, height=175, title=alt.Title(name, color="#efefef", fontSize=15, fontWeight="normal")))
    chart = themed(alt.vconcat(*(alt.hconcat(*panels[k:k + ROW], spacing=24) for k in range(0, len(panels), ROW)), spacing=12))

    pieces = [df[df.season == s] for s in SHOWN]
    at = [s + p.week.to_numpy() * STEP for s, p in zip(starts, pieces)]
    values = np.concatenate([p.percent_positive for p in pieces])
    sound = au.Soundscape(starts[-1] + WEEKS * STEP + 2.0)
    sound.notes("this season", np.concatenate(at), au.scale(values, PERCENT, PITCH), voice="mallet", length=0.5,
                pan=np.tile(np.linspace(-0.8, 0.8, WEEKS), len(SHOWN)))
    sound.drone("typical season", [s + norm.index.to_numpy() * STEP for s in starts],
                au.scale(norm.to_numpy(), PERCENT, PITCH), db=-9)
    new_year = 13 * STEP
    sound.ticks("new year", [s + new_year for s in starts], db=-8)

    def key(*percent):
        return au.Soundscape(2.6).notes("key", 0.1 + 0.6 * np.arange(len(percent)), au.scale(percent, PERCENT, PITCH))

    return au.Scene(
        id="flu",
        title="Flu comes every winter. Does it come the same way?",
        cue="The drone is a typical season, the same each time. Listen for notes that leave it, and for when.",
        takeaway="No two winters matched. Flu all but vanished in 2020-21, came weeks early in 2022-23, and reached its two highest peaks in the last two winters.",
        chart=chart,
        sound=sound,
        curtains=[(i, s, s + WEEKS * STEP) for i, s in enumerate(starts)],
        reveals={f"weeks{i}": a for i, a in enumerate(at)},
        readout=[(0, "")] + list(zip(starts, SHOWN.values())),
        layers=[
            ("this season", "One note a week. Higher pitch is a larger share of tests positive for flu",
             "Pitch traces the epidemic curve, so an early, late or missing peak is a change of melody."),
            ("typical season", "The drone follows the median of these ten seasons, week by week",
             "A season only means something against a baseline. Where the two agree they fuse, and where they differ you hear both."),
            ("new year", "A click at the turn of the year",
             "Fixes the peak in time: before the click or after it."),
        ],
        keys=[("0%, 15%, 30% positive", key(0, 15, 30))],
        credit="CDC clinical laboratories, national, via the Delphi Epidata API",
    )
