"""US measles since January 2025, county by county. One tap is one person."""

import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import BLUE, GRID, ORANGE, SURFACE, themed

HERE = Path(__file__).parent / "data"
START = pd.Timestamp("2024-12-29")  # a Sunday, the start of epidemiological week 1
WEEK, LEAD = 0.4, 0.8  # seconds per week of data
WEST_EAST = (-160, -67)
STATUS_LOST = pd.Timestamp("2026-11-17")


def when(date):
    return LEAD + (pd.to_datetime(date) - START) / pd.Timedelta(weeks=1) * WEEK


def load():
    df = pd.read_csv(HERE / "measles_jhu_county.csv", parse_dates=["date"])
    week = (df.date - START).dt.days // 7
    df["week"] = START + pd.to_timedelta(week * 7, unit="D")
    df["at"] = when(df.week)
    return df


def tap_times(df, rng):
    """One tap per confirmed case, scattered inside the week it was reported."""
    at = np.repeat(df["at"].to_numpy(), df.cases) + rng.random(df.cases.sum()) * WEEK
    return at, np.repeat(au.scale(df.longitude, WEST_EAST, (-0.9, 0.9)), df.cases)


def places(df):
    """One row per map position, largest first so that small circles stay visible."""
    spots = df.groupby(["longitude", "latitude"], as_index=False).agg(
        cases=("cases", "sum"), place=("place", "first"), exact=("located", "all"))
    state = spots.place.str.rsplit(", ", n=1).str[1]
    spots["place"] = np.where(spots.exact, spots.place, state + ", county not given")
    return spots.sort_values("cases", ascending=False, ignore_index=True)


def growth(df, spots):
    """For each circle, the share of its final total reported by each week."""
    grouped = df.groupby(["longitude", "latitude"])
    out = []
    for spot in spots.itertuples():
        weekly = grouped.get_group((spot.longitude, spot.latitude)).groupby("at").cases.sum().cumsum()
        out.append([[round(t, 2), round(c / spot.cases, 4)] for t, c in weekly.items()])
    return out


def build():
    df = load()
    spots = places(df)
    weekly = df.groupby("week", as_index=False).cases.sum()
    end_date = df.week.max() + pd.Timedelta(weeks=1)
    weekly["next"] = weekly.week + pd.Timedelta(days=6)

    states = json.loads((HERE / "us-states.json").read_text())
    land = alt.Chart(alt.Data(values=states, format=alt.TopoDataFormat(feature="states", type="topojson"))
                     ).mark_geoshape(fill="#262626", stroke=SURFACE, strokeWidth=1)
    dots = alt.Chart(spots, name="spots").mark_circle(color=ORANGE, opacity=0.65, stroke=SURFACE, strokeWidth=0.5).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("cases:Q", scale=alt.Scale(domain=(0, 1000), range=(0, 2600)),
                      legend=alt.Legend(title="Cases so far", orient="right", values=[10, 100, 500, 1000],
                                        symbolFillColor=ORANGE, symbolStrokeWidth=0)),
        tooltip=["place:N", "cases:Q"])
    us = alt.layer(land, dots).project("albersUsa").properties(width=1000, height=400)
    span = [START.isoformat(), end_date.isoformat()]
    bars = alt.Chart(weekly).mark_rect(color=BLUE).encode(
        x=alt.X("week:T", title=None, scale=alt.Scale(domain=span, nice=False),
                axis=alt.Axis(format="%b %Y", tickCount=8, grid=False)), x2="next:T",
        y=alt.Y("cases:Q", title="Cases per week", axis=alt.Axis(tickCount=3, gridColor=GRID)), y2=alt.datum(0),
    ).properties(width=1000, height=110)
    chart = themed(alt.vconcat(us, bars, spacing=10))

    end = float(when(end_date))
    sound = au.Soundscape(end + 2.0, room=1.2, wet=0.12, target_db=-21.0)
    rng = np.random.default_rng(11)
    at, side = tap_times(df, rng)
    sound.taps("cases", at, side)
    sound.notes("status lost", float(when(STATUS_LOST)), au.midi("A3"), voice="gong", length=1.6, role="landmark", db=8)
    months = pd.date_range("2025-01-01", df.date.max(), freq="MS")
    sound.ticks("months", when(months), db=-2)

    def key(cases, east=0.0):
        return au.Soundscape(1.4, room=1.2, wet=0.12).taps("key", 0.1 + np.sort(rng.random(cases)) * WEEK, east)

    total = f"{df.cases.sum():,}"
    return au.Scene(
        id="resurgence",
        title="What does losing measles elimination sound like?",
        cue="Every tap is one person with confirmed measles. Listen for where they are, left to right, and for how close together.",
        takeaway=f"{total} people in 24 months. It moved from Texas to Utah and South Carolina, then to Pennsylvania and Wisconsin, and got faster.",
        chart=chart,
        sound=sound,
        curtains=[(1, LEAD, end)],
        growth={"spots": growth(df, spots)},
        readout=[(0, "")] + [(float(t), w.strftime("Week of %d %b %Y")) for t, w in zip(when(weekly.week), weekly.week)],
        layers=[
            ("cases", "One tap per confirmed case, placed left to right by longitude",
             "One to one is the most literal mapping there is. The audience hears people, not an index."),
            ("status lost", "A low gong on 17 November 2026, when the US lost its elimination status",
             "The date the story turns on. It is lower and longer than anything else, so it is not mistaken for data."),
            ("months", "A click on the first of each month",
             "A time ruler. Cases come in weekly reports, so the rhythm inside a week is not meaningful."),
        ],
        keys=[("10 cases in a week", key(10)), ("100 in a week", key(100)), ("1,000 in a week", key(1000))],
        credit=(f"JHU Measles Tracking Team Data (CC BY 4.0), to {df.date.max():%d %b %Y}, by date reported. CDC counts by rash onset "
                "and its total is lower. Cases with no exact county sit at the centre of their state."),
    )
