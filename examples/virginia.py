"""Virginia, January 2020 to April 2021: staying home returns to normal, the weekly rhythm does not."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import AQUA, BLUE, MUTED, ORANGE, SURFACE, themed

DAY, LEAD = 0.13, 0.8  # seconds per day of data
HOME = (0.15, 0.5)
PITCH = ("A2", "A5")
CASES_PER_TAP = 100
ORDER = pd.Timestamp("2020-03-30")


def load():
    df = pd.read_csv(Path(__file__).parent / "data" / "virginia_mobility_covid.csv", parse_dates=["date"])
    df["at"] = when(df.date)
    df["day"] = np.where(df.date.dt.dayofweek >= 5, "Weekend", "Weekday")
    return df


def when(date):
    return LEAD + (pd.to_datetime(date) - pd.Timestamp("2020-01-01")) / pd.Timedelta(days=1) * DAY


def normal(df):
    """The January and February weekday 2020 average: what an ordinary day looked like."""
    return df.home[(df.date < "2020-03-01") & (df.day == "Weekday")].mean()


def tap_times(df, rng):
    """One tap each time the running total passes another 100 cases."""
    count = np.diff(np.floor(df.cases.cumsum() / CASES_PER_TAP).astype(int), prepend=0)
    return np.repeat(df["at"].to_numpy(), count) + rng.random(count.sum()) * DAY


def build():
    df = load()
    usual = normal(df)
    end = float(df["at"].iloc[-1] + DAY)
    span = [df.date.iloc[0].isoformat(), (df.date.iloc[-1] + pd.Timedelta(days=1)).isoformat()]
    left = dict(minExtent=50, maxExtent=50)

    def x(**axis):
        return alt.X("date:T", title=None, scale=alt.Scale(domain=span, nice=False), axis=alt.Axis(tickCount="month", **axis))

    y = alt.Y("home:Q", title="Devices that stayed home all day", scale=alt.Scale(domain=HOME, nice=False),
              axis=alt.Axis(format="%", values=[0.2, 0.3, 0.4, 0.5], **left))
    base = alt.Chart(pd.DataFrame({"home": [usual]})).mark_rule(color=MUTED, strokeWidth=1.5, strokeDash=[6, 4]).encode(y=y)
    order = alt.Chart(pd.DataFrame({"date": [ORDER]})).mark_rule(color="#efefef", strokeWidth=1.5).encode(x=x(labels=False, ticks=False))
    order_label = order.mark_text(align="left", dx=8, y=14, fontSize=13).encode(text=alt.value("30 March: stay-at-home order"))
    dots = alt.Chart(df, name="days").mark_circle(size=42, opacity=1, stroke=SURFACE, strokeWidth=0.5).encode(
        x=x(labels=False, ticks=False), y=y,
        color=alt.Color("day:N", scale=alt.Scale(domain=["Weekday", "Weekend"], range=[BLUE, ORANGE]), legend=alt.Legend(title=None)))
    top = alt.layer(base, order, dots, order_label).properties(width=1000, height=300)
    bars = alt.Chart(df).mark_rule(color=AQUA, strokeWidth=1.6).encode(
        x=x(labelExpr="timeFormat(datum.value, month(datum.value) == 0 ? '%b %Y' : '%b')", labelAlign="left"),
        y=alt.Y("cases:Q", title="COVID-19 cases a day", axis=alt.Axis(tickCount=3, **left)), y2=alt.datum(0),
    ).properties(width=1000, height=120)
    chart = themed(alt.vconcat(top, bars, spacing=12))

    sound = au.Soundscape(end + 2.0, room=1.4, wet=0.18)
    weekend = (df.day == "Weekend").to_numpy()
    sound.notes("staying home", df["at"], au.scale(df.home, HOME, PITCH),
                voice=np.where(weekend, "glass", "mallet"), length=np.where(weekend, 0.3, 0.4),
                pan=np.where(weekend, 0.4, -0.4))
    sound.drone("ordinary day", [LEAD, end], au.scale([usual, usual], HOME, PITCH), bright=0.2, db=-11)
    rng = np.random.default_rng(2)
    sound.taps("cases", tap_times(df, rng), role="bed", db=-16)
    sound.notes("order", float(when(ORDER)), au.midi("A2"), voice="gong", length=1.2, role="landmark", db=-2)
    months = pd.date_range("2020-02-01", df.date.iloc[-1], freq="MS")
    sound.ticks("months", when(months), db=-10)

    def key(values, weekend):
        return au.Soundscape(2.2).notes("key", 0.1 + 0.5 * np.arange(len(values)), au.scale(values, HOME, PITCH),
                                        voice=np.where(weekend, "glass", "mallet"))

    return au.Scene(
        id="virginia",
        title="What happened to the weekend in Virginia?",
        cue="One note a day. Listen for the weekly beat of the weekend notes, and for whether it comes back.",
        takeaway="By April 2021 people were nearly back to their usual level of going out. The weekend was not: its beat faded in spring 2020 and had not returned.",
        chart=chart,
        sound=sound,
        curtains=[(0, LEAD, end), (1, LEAD, end)],
        reveals={"days": df["at"]},
        readout=[(0, "")] + [(float(t), d.strftime("%a %d %B %Y")) for t, d in zip(df["at"], df.date)],
        layers=[
            ("staying home", "One note a day. Higher pitch is more people at home. Weekdays are wooden on the left, weekends glass on the right",
             "The week is a rhythm already, seven beats long. Hearing it fail is easier than seeing it in a noisy line."),
            ("ordinary day", "The held tone is an average weekday in January and February",
             "A reference line in sound: how far the notes climb above it is the change in behaviour."),
            ("cases", "One soft tap per 100 confirmed COVID-19 cases",
             "Kept in the background as context. The two happened together, and the piece does not claim which drove which."),
            ("order", "A low gong on 30 March, the stay-at-home order",
             "Lets the ear check what changed before the order and what changed after it."),
            ("months", "A click on the first of each month", "A time ruler for the long middle stretch."),
        ],
        keys=[("20%, 30%, 40% at home", key([0.2, 0.3, 0.4], False)), ("Weekday, then weekend", key([0.3, 0.3], [False, True]))],
        credit="SafeGraph mobility and JHU CSSE case counts, via the Delphi Epidata API. Phones are a sample, not everyone. The mobility data ends on 16 April 2021.",
    )
