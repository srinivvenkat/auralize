"""One week of earthquakes, M4.5 and up. Rhythm is not designed here: it is the data."""

import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import BLUE, ORANGE, SURFACE, themed

HERE = Path(__file__).parent / "data"
DAY, LEAD = 6.0, 0.8  # seconds per day of data
START = pd.Timestamp("2018-01-31", tz="UTC")
MAGNITUDE = (4.5, 6.5)
DEPTH = (5, 700)
ELSEWHERE, HUALIEN = "Elsewhere", "Hualien, Taiwan"


def load():
    df = pd.read_csv(HERE / "earthquakes_m45_2018-02.csv", parse_dates=["time"])
    df["sequence"] = np.where(df.place.str.contains("Hualian, Taiwan"), HUALIEN, ELSEWHERE)
    df["at"] = LEAD + (df.time - START) / pd.Timedelta(days=1) * DAY
    df["east"] = df.longitude % 360  # 0..360, so the Pacific is in the middle
    df["when"] = df.time.dt.strftime("%d %b %H:%M UTC")
    return df


def encode(df):
    return dict(
        pitch=au.scale(df.magnitude, MAGNITUDE, ("A3", "D2")),
        loudness=au.scale(df.magnitude, MAGNITUDE, (-20, 0)),
        length=au.scale(df.magnitude, MAGNITUDE, (0.7, 2.2)),
        bright=au.scale(np.log(df.depth_km), np.log(DEPTH), (1, 0.1), clamp=True),
        pan=au.scale(df.east, (0, 360), (-0.9, 0.9)),
        voice=np.where(df.sequence == HUALIEN, "gong", "drum"),
    )


def build():
    df = load()
    world = json.loads((HERE / "world-110m.json").read_text())
    land = alt.Chart(alt.Data(values=world, format=alt.TopoDataFormat(feature="land", type="topojson"))
                     ).mark_geoshape(fill="#333333", stroke=None)
    dots = alt.Chart(df.drop(columns=["time"]), name="dots").mark_circle(
        opacity=0.85, stroke=SURFACE, strokeWidth=1).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("magnitude:Q", scale=alt.Scale(type="pow", exponent=3, domain=(4, 6.5), range=(20, 1100)),
                      legend=None),
        color=alt.Color("sequence:N", scale=alt.Scale(domain=[HUALIEN, ELSEWHERE], range=[ORANGE, BLUE]),
                        legend=alt.Legend(title=None)),
        tooltip=["when:N", "magnitude:Q", "depth_km:Q", "place:N"],
    )
    chart = themed(alt.layer(land, dots).project("equirectangular", rotate=[-180, 0, 0])
                   .properties(width=1000, height=460))

    total = LEAD + 7 * DAY + 3.5
    sound = au.Soundscape(total, room=3.0, wet=0.3)
    sound.notes("earthquakes", df["at"], **encode(df))
    midnights = [LEAD + d * DAY for d in range(8)]
    sound.ticks("days", midnights, db=-15)

    def key(magnitude, depth, east=180.0, sequence=ELSEWHERE):
        row = pd.DataFrame(dict(magnitude=[magnitude], depth_km=[depth], east=[east], sequence=[sequence]))
        # A quiet key clip would be normalised up to full level, so pair it with the loudest event.
        both = pd.concat([row, row.assign(magnitude=6.5)])
        return au.Soundscape(4.0, room=3.0, wet=0.3).notes("key", [0.1, 1.5], **encode(both))

    def depth_key():
        row = pd.DataFrame(dict(magnitude=[5.5, 5.5], depth_km=[5, 600], east=[180.0] * 2, sequence=[ELSEWHERE] * 2))
        return au.Soundscape(3.4, room=3.0, wet=0.3).notes("key", [0.1, 1.5], **encode(row))

    def voice_key():
        row = pd.DataFrame(dict(magnitude=[5.5, 5.5], depth_km=[10, 10], east=[180.0] * 2,
                                sequence=[ELSEWHERE, HUALIEN]))
        return au.Soundscape(3.8, room=3.0, wet=0.3).notes("key", [0.1, 1.5], **encode(row))

    return au.Scene(
        id="quakes",
        title="What does a week of earthquakes sound like?",
        cue="Listen for the moments when the pulse stops being random. Small events are meant to be quiet.",
        takeaway="Most earthquakes keep no beat. Hualien came in bursts: 2 days before the magnitude 6.4 on 6 February, and again after it.",
        chart=chart,
        sound=sound,
        reveals={"dots": df["at"]},
        readout=[(0, "")] + [(LEAD + h * DAY / 24, (START + pd.Timedelta(hours=h)).strftime("%a %d %b, %H:00 UTC"))
                             for h in range(0, 7 * 24, 3)],
        layers=[
            ("earthquakes", "Rhythm is real time, a day every 6 seconds. Bigger is louder, lower and longer. Deeper is more muffled. West to east runs left to right",
             "Each unit of magnitude adds 10 dB, which is heard as about twice as loud. The Hualien sequence has its own voice, as it has its own colour."),
            ("days", "A click at midnight UTC",
             "Gives the ear a beat to judge clustering against."),
        ],
        keys=[("M4.5, then M6.5", key(4.5, 10)), ("5 km, then 600 km deep", depth_key()),
              ("Elsewhere, then Hualien", voice_key())],
        credit="USGS, 31 January to 6 February 2018, M4.5+. 17 people died in the Hualien earthquake.",
    )
