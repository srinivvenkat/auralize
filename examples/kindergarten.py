"""How far each state's kindergartners are from 95% MMR coverage, as two guitar strings that are not quite in tune."""

import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import AQUA, GRID, MUTED, ORANGE, SURFACE, TEXT, themed

HERE = Path(__file__).parent / "data"
TARGET = 95.0
STRING = 330.0  # Hz, near a guitar's open top string, high enough for a phone speaker
HZ_PER_POINT = 1.0  # one wobble a second for every point short
EXAMPLES = ["Connecticut", "Texas", "Utah", "Idaho"]
LEAD, ALONE, TOGETHER, REST = 0.5, 0.8, 2.6, 0.4  # seconds: the target string by itself, then both
STEP = 0.9  # seconds per state in the full list
LIST = LEAD + len(EXAMPLES) * (ALONE + TOGETHER + REST) + 0.8
WEST_EAST = (-125, -67)
CODES = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX "
         "UT VT VA WA WV WI WY").split()  # in order of state name


def load():
    """States with a figure, from the highest coverage to the lowest."""
    df = pd.read_csv(HERE / "measles_kindergarten.csv")
    df = df[(df.fips > 0) & df.coverage.notna()].sort_values(["coverage", "state"], ascending=[False, True], ignore_index=True)
    places = pd.DataFrame(json.loads((HERE / "us-places.json").read_text())).sort_values("name").assign(code=CODES)
    places = places.set_index(places.name.str.replace(" Of ", " of "))
    df["lon"], df["code"] = df.state.map(places.lon), df.state.map(places.code)
    df["short"] = (TARGET - df.coverage).clip(lower=0).round(1)
    df["place"] = np.arange(len(df)) + 0.5
    df["at"] = LIST + np.arange(len(df)) * STEP
    return df


def national():
    df = pd.read_csv(HERE / "measles_kindergarten.csv")
    return float(df.loc[df.state == "United States", "coverage"].iloc[0])


def hertz(short):
    """The state's string. The scale is even in Hz, not in semitones, because beats count Hz."""
    return STRING - np.asarray(short, dtype=float) * HZ_PER_POINT


def said(short):
    return "on target" if short == 0 else f"{short:.1f} points short"


def pair(sound, at, short, hold, pan=0.0, names=("95% string", "state string")):
    sound.plucks(names[0], at, STRING, hold, pan, role="landmark")
    return sound.plucks(names[1], at, hertz(short), hold, pan)


def build():
    df = load()
    states = json.loads((HERE / "us-states.json").read_text())
    shapes = alt.Data(values=states, format=alt.TopoDataFormat(feature="states", type="topojson"))
    colour = alt.Color("short:Q", scale=alt.Scale(domain=[0, 0.01, 10, 20], range=[AQUA, "#5b3a2a", ORANGE, "#ffd2b0"], clamp=True), legend=None)
    tips = [alt.Tooltip("state:N", title="State"), alt.Tooltip("coverage:Q", title="Vaccinated, %"),
            alt.Tooltip("short:Q", title="Points short of 95%"), alt.Tooltip("percent_surveyed:Q", title="Kindergartners surveyed, %")]

    def filled(rows, name, **mark):
        return alt.Chart(rows[["fips", "state", "coverage", "short", "percent_surveyed"]], name=name).transform_lookup(
            lookup="fips", from_=alt.LookupData(shapes, "id", ["type", "geometry"])).mark_geoshape(**mark).encode(color=colour, tooltip=tips)

    chosen = df.set_index("state", drop=False).loc[EXAMPLES]
    usa = alt.layer(
        alt.Chart(shapes).mark_geoshape(fill="#262626", stroke=SURFACE, strokeWidth=1),
        filled(chosen, "examples", stroke=SURFACE, strokeWidth=1),
        filled(df, "states", stroke=SURFACE, strokeWidth=1),
    ).project("albersUsa").properties(width=1000, height=350)

    x = alt.X("place:Q", scale=alt.Scale(domain=(0, len(df)), nice=False), axis=None)
    y = alt.Y("coverage:Q", title="Vaccinated", scale=alt.Scale(domain=(71, 102), nice=False),
              axis=alt.Axis(values=[75, 85, 95], labelExpr="datum.value + '%'", gridColor=GRID))
    ranked = alt.layer(
        alt.Chart(df).mark_rule(strokeWidth=2, opacity=0.8).encode(x=x, y=y, y2=alt.datum(TARGET), color=colour),
        alt.Chart(pd.DataFrame({"y": [TARGET]})).mark_rule(color=TEXT, strokeWidth=1.5).encode(y="y:Q"),
        alt.Chart(df).mark_circle(size=70, opacity=1).encode(x=x, y=y, color=colour, tooltip=tips),
        alt.Chart(df[df.short > 0]).mark_text(dy=14, fontSize=11, color=MUTED).encode(x=x, y=y, text="code:N"),
        alt.Chart(df[df.short == 0]).mark_text(dy=-11, fontSize=11, color=MUTED).encode(x=x, y=y, text="code:N"),
    ).properties(width=1000, height=160)
    chart = themed(alt.vconcat(usa, ranked, spacing=8))

    end = LIST + len(df) * STEP
    first = LEAD + np.arange(len(EXAMPLES)) * (ALONE + TOGETHER + REST)
    side = lambda lon: au.scale(lon, WEST_EAST, (-0.7, 0.7), clamp=True)  # noqa: E731
    sound = au.Soundscape(end + 1.2, room=1.0, wet=0.08)
    at = np.r_[first + ALONE, df["at"]]
    hold = np.r_[np.full(len(first), TOGETHER), np.full(len(df), STEP - 0.03)]
    pan = side(np.r_[chosen.lon, df.lon])
    sound.plucks("95% string", np.r_[first, at], STRING, np.r_[np.full(len(first), ALONE - 0.03), hold], np.r_[side(chosen.lon), pan], role="landmark")
    sound.plucks("state string", at, hertz(np.r_[chosen.short, df.short]), hold, pan)

    def key(short):
        return pair(au.Soundscape(3.4, room=1.0, wet=0.08), 0.1, short, 3.0)

    met, us, last = int((df.short == 0).sum()), national(), df.iloc[-1]
    return au.Scene(
        id="kindergarten",
        title="How far is each state from enough measles vaccination?",
        cue="Two guitar strings. One is tuned to 95%, the other to a state. In tune, the state is on target. Every point short adds one wobble a second. Four states first, then all of them, from best to worst.",
        takeaway=(f"Only {met} of the {int((df.state != 'District of Columbia').sum())} states with figures have 95% of kindergartners vaccinated against measles. The country is {TARGET - us:.1f} points short, which sounds like a gentle wobble. "
                  f"{last.state}, {last.short:.1f} points short, is a buzz."),
        chart=chart,
        sound=sound,
        curtains=[(1, LIST, end)],
        reveals={"examples": first + ALONE, "states": df["at"]},
        readout=[(0, "")] + [(float(t), f"{s.state}, {said(s.short)}") for t, s in zip(np.r_[first, df["at"]], [*chosen.itertuples(), *df.itertuples()])],
        layers=[
            ("95% string", "A guitar string that never changes. It stands for 95% coverage, the level usually given for stopping measles from spreading",
             "Turn it off and the wobble disappears. Neither string wobbles by itself: what you hear is the gap between them."),
            ("state string", "The same string, tuned lower by one hertz for each point short of 95%. States at 95% or more are exactly in tune",
             "Two strings a few hertz apart swell and fade together at exactly that rate. The ear is far better at hearing this than at judging two close notes one after the other. "
             "Above about ten a second the wobble turns into a flutter and then a buzz. Left is west and right is east."),
        ],
        keys=[(label, key(short)) for label, short in (("On target", 0), ("1 point short", 1), (f"The US, {TARGET - us:.1f}", TARGET - us), ("5 points", 5), ("10 points", 10), ("20 points", 20))],
        credit=("CDC SchoolVaxView, 2025-26 school year: kindergartners with two doses of MMR. Kansas and Montana have no figure. Some are based on samples: Hawaii and Delaware surveyed "
                "under 13% of kindergartners and South Carolina 26%, so a gap of a point there may not be real. How far a state is above 95% is on the chart but not in the sound. "
                "A state average can also hide places with far lower coverage."),
    )
