"""Flu admissions rising across the states, placed around a listener."""

import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au
from auralize import synth

from .theme import AQUA, GRID, ORANGE, SURFACE, themed

HERE = Path(__file__).parent / "data"
SEASONS = {2022: "2022-23", 2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
WEEKS = 28  # early October to mid April
STEP, GAP, LEAD = 0.5, 1.6, 0.6
RATE_PER_TAP = 2  # admissions per 100,000 people
LATITUDE = (25, 48)
LISTENER = "Kansas"  # nearest the middle of the country


def load():
    """Weekly admissions per 100,000, one row per state, season and week. Week 0 is the first full week of October."""
    df = pd.read_csv(HERE / "flu_admissions.csv", parse_dates=["week_ending"])
    out = []
    for season in SEASONS:
        first = pd.date_range(f"{season}-10-07", periods=7)
        first = first[first.dayofweek == 5][0]
        weeks = pd.date_range(first, periods=WEEKS, freq="7D")
        wide = df.pivot(index="week_ending", columns="state", values="rate").loc[weeks].interpolate(limit_direction="both")
        long = wide.reset_index(drop=True).rename_axis("week").reset_index().melt("week", var_name="state", value_name="rate")
        out.append(long.assign(season=season))
    return pd.concat(out, ignore_index=True)


def places():
    return pd.DataFrame(json.loads((HERE / "us-places.json").read_text()))


def starts():
    return {s: LEAD + i * (WEEKS * STEP + GAP) for i, s in enumerate(SEASONS)}


def arrivals(df):
    """When each state first passes half of its own peak for the season, in weeks, interpolated between reports."""
    rows = []
    for (season, state), g in df.groupby(["season", "state"]):
        rate, half = g.rate.to_numpy(), g.rate.max() / 2
        k = int((rate >= half).argmax())
        week = k if k == 0 else k - 1 + (half - rate[k - 1]) / (rate[k] - rate[k - 1])
        rows.append((season, state, week, rate.max()))
    return pd.DataFrame(rows, columns=["season", "state", "week", "peak"])


def tap_times(df, rng):
    """One tap each time a state's running total passes another 2 admissions per 100,000."""
    at, state = [], []
    for (season, name), g in df.groupby(["season", "state"]):
        count = np.diff(np.floor(g.rate.cumsum().to_numpy() / RATE_PER_TAP).astype(int), prepend=0)
        at.append(starts()[season] + (np.repeat(g.week.to_numpy(), count) + rng.random(count.sum())) * STEP)
        state += [name] * count.sum()
    return np.concatenate(at), np.array(state)


def build():
    df, spots = load(), places()
    us = df[df.state == "United States"]
    df = df[df.state != "United States"].reset_index(drop=True)
    begin, index = starts(), {name: i for i, name in enumerate(spots.name)}
    came = arrivals(df)
    came["at"] = came.season.map(begin) + came.week * STEP
    came = came.sort_values("at", ignore_index=True).merge(spots[["name", "lon", "lat"]], left_on="state", right_on="name")

    states = json.loads((HERE / "us-states.json").read_text())
    land = alt.Chart(alt.Data(values=states, format=alt.TopoDataFormat(feature="states", type="topojson")),
                     name="land").mark_geoshape(fill="#262626", stroke=SURFACE, strokeWidth=1)
    top = df.groupby("state").rate.max()
    circles = spots[["name", "lon", "lat"]].assign(peak=spots.name.map(top))
    size = alt.Size("peak:Q", scale=alt.Scale(domain=(0, 40), range=(0, 2400)),
                    legend=alt.Legend(title="Per 100,000 a week", orient="right", values=[5, 10, 20, 40],
                                      symbolFillColor=ORANGE, symbolStrokeWidth=0))
    dots = alt.Chart(circles, name="spots").mark_circle(color=ORANGE, opacity=0.75, stroke=SURFACE, strokeWidth=0.5).encode(
        longitude="lon:Q", latitude="lat:Q", size=size)
    rings = alt.Chart(came, name="arrivals").mark_circle(opacity=0, size=160).encode(longitude="lon:Q", latitude="lat:Q")
    usa = alt.layer(land, dots, rings).project("albersUsa").properties(width=1000, height=385)

    panels = []
    for i, season in enumerate(SEASONS):
        panels.append(alt.Chart(us[us.season == season]).mark_area(color=AQUA, opacity=0.9).encode(
            x=alt.X("week:Q", title=None, scale=alt.Scale(domain=(0, WEEKS), nice=False),
                    axis=alt.Axis(values=[4.4, 13.1, 21.6], grid=False,
                                  labelExpr="datum.value < 5 ? 'Nov' : datum.value < 14 ? 'Jan' : 'Mar'")),
            y=alt.Y("rate:Q", title="US, per 100,000" if i == 0 else None, scale=alt.Scale(domain=(0, 18), nice=False),
                    axis=alt.Axis(values=[0, 8, 16], gridColor=GRID, labels=i == 0, minExtent=30)),
        ).properties(width=205, height=95, title=alt.Title(SEASONS[season], color="#efefef", fontSize=14, fontWeight="normal")))
    chart = themed(alt.vconcat(usa, alt.hconcat(*panels, spacing=26), spacing=6))

    end = LEAD + len(SEASONS) * (WEEKS * STEP + GAP)
    sound = au.Soundscape(end + 0.6, wet=0, target_db=-21.0)
    rng = np.random.default_rng(5)
    at, name = tap_times(df, rng)
    hertz = au.scale(spots.lat, LATITUDE, (np.log2(400), np.log2(1600)), clamp=True)
    taps = [synth.strike([(2**h, 1, 0.003 + 5 / 2**h)], 0.0006, 0.05) for h in hertz]
    pitch = au.scale(spots.lat, LATITUDE, ("A3", "A5"), clamp=True)
    where = dict(places=spots, listener=LISTENER)
    sound.around("admissions", at, [index[s] for s in name], taps, role="bed", db=-8, **where)
    sound.around("arrivals", came["at"], [index[s] for s in came.state], [synth.struck("glass", p) for p in pitch], db=0, **where)
    sound.around("your state", came["at"], [index[s] for s in came.state],
                 [synth.struck("gong", au.midi("A2"))] * len(spots), own=True, role="landmark", db=5, **where)
    sound.ticks("new year", [b + 13 * STEP for b in begin.values()], db=-6)

    curves = {(s, n): g.sort_values("week") for (s, n), g in df.groupby(["season", "state"])}
    growth = [[[round(begin[season] + w * STEP, 2), round(r / top[n], 3)]
               for season in SEASONS for w, r in [*zip(curves[season, n].week, curves[season, n].rate), (WEEKS, 0)]]
              for n in spots.name]

    def key(state):
        return au.Soundscape(1.6, wet=0).around("key", [0.1], [index[state]], [synth.struck("glass", p) for p in pitch], **where)

    return au.Scene(
        id="wave",
        title="Which way does flu cross the country?",
        cue="You are standing in one state. A note rings where flu takes off, left for west and right for east. The low gong is your own state.",
        takeaway="It took a different route each winter: from the Deep South up to New England in 2022-23, from the West to the East in 2024-25, and nearly everywhere at once in 2025-26.",
        chart=chart,
        sound=sound,
        curtains=[(i + 1, b, b + WEEKS * STEP) for i, b in enumerate(begin.values())],
        reveals={"arrivals": came["at"]},
        growth={"spots": growth},
        readout=[(0, "")] + [(b + w * STEP, f"{SEASONS[s]}, week {w + 1}") for s, b in begin.items() for w in range(WEEKS)],
        listener={"place": LISTENER, "shapes": "land", "places": spots.to_dict("records")},
        layers=[
            ("admissions", "One soft tap for every 2 flu hospital admissions per 100,000 people, from the direction of the state",
             "Rates, not counts, so a large state is not louder just for being large. How busy the tapping is tells you how bad the week was."),
            ("arrivals", "A glass note where a state passes half of its peak for that winter",
             "One moment per state makes the route audible. Direction gives west and east, higher pitch means further north, and nearer states are louder."),
            ("your state", "A low gong when flu takes off where you are",
             "It places the listener inside the wave: what came before you, and what came after."),
            ("new year", "A click at the turn of the year", "The same clock mark as in the other flu scenes."),
        ],
        keys=[(f"From {s}", key(s)) for s in ("Washington", "Texas", "Maine")],
        credit=("CDC National Healthcare Safety Network, laboratory-confirmed flu admissions. Hospital reporting was voluntary from May to "
                "October 2024. Two speakers cannot place a sound in front or behind, so north and south are told by pitch. "
                "Your location is worked out inside this page and is not sent anywhere."),
    )
