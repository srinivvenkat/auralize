"""US measles by state and year, 1928-2002: a wall of cases, then the vaccine."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import themed

YEAR, LEAD = 0.5, 0.8  # seconds per year of data
YEARS = (1928, 2003)
VACCINE = 1963
RATE_PER_TAP = 25  # reported cases per 100,000, per state
WEST_EAST = (-160, -67)


def load():
    return pd.read_csv(Path(__file__).parent / "data" / "measles_tycho_1928-2002.csv")


def when(year):
    return LEAD + (np.asarray(year, dtype=float) - YEARS[0]) * YEAR


def pan(longitude):
    return au.scale(longitude, WEST_EAST, (-0.9, 0.9))


def tap_times(df, rng):
    """One tap each time a state's running total passes another 25 per 100,000.

    Counting on the running total means small years are carried over, not
    rounded away.
    """
    at, side = [], []
    for _, g in df.sort_values("year").groupby("state"):
        steps = np.floor(g.rate.cumsum() / RATE_PER_TAP).astype(int)
        count = np.diff(steps, prepend=0)
        at.append(np.repeat(when(g.year), count) + rng.random(count.sum()) * YEAR)
        side.append(np.full(count.sum(), float(pan(g.longitude.iloc[0]))))
    return np.concatenate(at), np.concatenate(side)


def build():
    df = load()
    df["end"] = df.year + 1
    # Colour stops at 1,000 so that one extreme state-year does not wash out the rest.
    df["shade"] = df.rate.clip(upper=1000)
    x = alt.X("year:Q", title=None, scale=alt.Scale(domain=YEARS, nice=False),
              axis=alt.Axis(format="d", values=list(range(1930, 2003, 10)), grid=False))
    cells = alt.Chart(df).mark_rect().encode(
        x=x, x2="end:Q",
        y=alt.Y("state:N", title=None, axis=alt.Axis(labelFontSize=8, ticks=False, domain=False, labelOverlap=False)),
        color=alt.Color("shade:Q", scale=alt.Scale(type="sqrt", domain=(0, 1000), range=["#20262e", "#1757ac", "#519ced", "#e6f1fe"]),
                        legend=alt.Legend(title="Reported cases per 100,000", orient="top", gradientLength=260,
                                          values=[0, 100, 500, 1000], labelExpr="datum.value == 1000 ? '1,000+' : datum.label",
                                          labelFontSize=12)))
    line = alt.Chart(pd.DataFrame({"year": [VACCINE]})).mark_rule(color="#efefef", strokeWidth=1.5, strokeDash=[6, 4]).encode(x=x)
    label = line.mark_text(align="left", dx=8, y=-9, fontSize=13).encode(text=alt.value("1963: vaccine licensed"))
    chart = themed(alt.layer(cells, line, label).properties(width=1000, height=500))

    rng = np.random.default_rng(5)
    at, side = tap_times(df, rng)
    end = float(when(YEARS[1]))
    sound = au.Soundscape(end + 2.0, room=1.2, wet=0.12, target_db=-21.0)
    sound.taps("cases", at, side)
    sound.notes("vaccine", when(VACCINE), au.midi("A4"), voice="glass", length=2.0, role="landmark", db=4)
    decades = np.arange(1930, 2003, 10)
    sound.ticks("decades", when(decades), db=-6)

    def key(rate):
        count = int(50 * rate / RATE_PER_TAP * 1.0 / YEAR)
        return au.Soundscape(1.8, room=1.2, wet=0.12).taps("key", 0.1 + rng.random(count), rng.uniform(-0.8, 0.6, count))

    return au.Scene(
        id="vaccine",
        title="What did the measles vaccine sound like?",
        cue="Every tap is a fixed number of reported cases. Listen for the waves, and then for the bell.",
        takeaway="Measles came in waves, year after year, in every state. Within five years of the vaccine the roar was nearly gone.",
        chart=chart,
        sound=sound,
        curtains=[(0, float(when(YEARS[0])), end)],
        readout=[(0, "")] + [(float(when(y)), str(y)) for y in range(*YEARS)],
        layers=[
            ("cases", "One tap for every 25 reported cases per 100,000 people in a state. Western states are on the left, eastern on the right",
             "A count is mapped to a count. Nothing is rescaled between eras, so the quiet after 1968 is as real as the noise before it."),
            ("vaccine", "A bell in 1963, when the first vaccine was licensed",
             "The one event the audience needs to place, so it is the only held note in the scene."),
            ("decades", "A click at 1930, 1940 and so on",
             "A time ruler, so the ear can judge how fast the fall was."),
        ],
        keys=[("All states at 25 per 100,000", key(25)), ("All states at 400 per 100,000", key(400))],
        credit="Project Tycho, University of Pittsburgh (yearly totals by state, via the dslabs R package), scaled up for weeks not reported. Blank cells had under 10 weeks of reports.",
    )
