"""Seattle weather, 2012-2015. Rain sounds like rain: one drop per millimetre."""

import altair as alt
import numpy as np
import pandas as pd
from vega_datasets import data

import auralize as au

from .theme import AQUA, BLUE, ORANGE, themed

YEAR, LEAD = 10.0, 0.8  # seconds per year of data
TEMP = (0, 35)
PITCH = ("A2", "A4")
WIND = (0, 7)


def load():
    df = data.seattle_weather()[["date", "precipitation", "temp_max", "wind"]].copy()
    smooth = df[["temp_max", "wind"]].rolling(14, center=True, min_periods=1).mean()
    df["temp_smooth"], df["wind_smooth"] = smooth.temp_max, smooth.wind
    days = (df.date - df.date.iloc[0]).dt.days
    df["at"] = LEAD + days * YEAR / 365.25
    return df


def drop_times(df, rng):
    """One drop per millimetre, scattered inside the day it fell on."""
    count = np.round(df.precipitation).astype(int)
    day = YEAR / 365.25
    return np.repeat(df["at"].to_numpy(), count) + rng.random(count.sum()) * day


def build():
    df = load()
    end = df["at"].iloc[-1] + YEAR / 365.25
    span = [df.date.iloc[0].isoformat(), (df.date.iloc[-1] + pd.Timedelta(days=1)).isoformat()]
    axis = alt.Axis(format="%Y", tickCount="year", title=None)
    x = alt.X("date:T", scale=alt.Scale(domain=span, nice=False), axis=axis)
    hidden = alt.X("date:T", scale=alt.Scale(domain=span, nice=False),
                   axis=alt.Axis(labels=False, ticks=False, tickCount="year", title=None))
    left = dict(minExtent=46, maxExtent=46, titlePadding=8)

    def title(text):
        return alt.Title(text, anchor="start", color="#efefef", fontSize=14, fontWeight="normal")

    temp = alt.Chart(df).mark_line(color=ORANGE, strokeWidth=2).encode(
        x=hidden, y=alt.Y("temp_smooth:Q", scale=alt.Scale(domain=TEMP),
                          axis=alt.Axis(values=[0, 10, 20, 30], title="°C", **left)),
    ).properties(width=1000, height=140, title=title("Daily high, 14-day mean"))
    rain = alt.Chart(df).mark_rule(color=BLUE, strokeWidth=1.2).encode(
        x=hidden, y=alt.Y("precipitation:Q", scale=alt.Scale(domain=(0, 60)),
                          axis=alt.Axis(values=[0, 30, 60], title="mm", **left)), y2=alt.datum(0),
    ).properties(width=1000, height=130, title=title("Precipitation, daily"))
    wind = alt.Chart(df).mark_line(color=AQUA, strokeWidth=2).encode(
        x=x, y=alt.Y("wind_smooth:Q", scale=alt.Scale(domain=WIND),
                     axis=alt.Axis(values=[0, 3.5, 7], title="m/s", **left)),
    ).properties(width=1000, height=80, title=title("Wind, 14-day mean"))
    chart = themed(alt.vconcat(temp, rain, wind, spacing=14))

    rng = np.random.default_rng(3)
    at = df["at"].to_numpy()
    sound = au.Soundscape(end + 2.0, room=2.2, wet=0.18)
    sound.drops("rain", drop_times(df, rng), db=-9)
    sound.drone("temperature", at, au.scale(df.temp_smooth, TEMP, PITCH),
                bright=au.scale(df.temp_smooth, TEMP, (0, 1)), db=-15)
    sound.wind("wind", at, au.scale(df.wind_smooth, WIND, (0, 1)), db=-15)
    new_years = [LEAD + (pd.Timestamp(y, 1, 1) - df.date.iloc[0]).days * YEAR / 365.25
                 for y in range(2012, 2016)]
    sound.notes("new year", new_years, au.midi("A5"), voice="glass", role="landmark", db=-14)

    def temp_key(c):
        level = au.scale([c, c], TEMP, PITCH)
        return au.Soundscape(2.2).drone("key", [0, 2], level, bright=au.scale([c, c], TEMP, (0, 1)))

    def rain_key(mm):
        return au.Soundscape(1.6).drops("key", 0.1 + rng.random(mm))

    return au.Scene(
        id="seattle",
        title="When does it actually rain in Seattle?",
        cue="Listen for the drops to thin out, and for what the drone is doing when they do.",
        takeaway="Every summer the drone rises and the rain stops. Seattle's dry season is as regular as its wet one.",
        chart=chart,
        sound=sound,
        curtains=[(i, float(at[0]), float(end)) for i in range(3)],
        readout=[(0, "")] + [(float(t), d.strftime("%B %Y")) for t, d in
                             zip(df["at"][df.date.dt.day == 1], df.date[df.date.dt.day == 1])],
        layers=[
            ("rain", "One drop per millimetre of rain",
             "A unit chart in sound. The data sounds like what it measures, so nobody has to learn the code."),
            ("temperature", "Warmer is a higher, brighter drone",
             "Listeners asked to match temperature to pitch mostly pick warmer as higher. Brightness repeats the message for ears that miss the glide."),
            ("wind", "Stronger wind is louder, higher wind noise",
             "Sits in the bed: context to sense, not a series to read."),
            ("new year", "A bell each 1 January",
             "The time axis. It also makes the year audible as a repeating bar."),
        ],
        keys=[("0 °C", temp_key(0)), ("30 °C", temp_key(30)),
              ("5 mm in 1 s", rain_key(5)), ("50 mm in 1 s", rain_key(50))],
        credit="NOAA daily observations, via vega_datasets",
    )
