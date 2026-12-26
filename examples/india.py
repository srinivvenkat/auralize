"""India's pandemic, cases in one ear and deaths in the other."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import BLUE, GRID, ORANGE, themed

DAY, LEAD = 0.05, 0.8  # seconds per day of data
CASES_PER_TAP, DEATHS_PER_TAP = 10_000, 100
START = pd.Timestamp("2020-03-01")
CASES, DEATHS = dict(pan=-1, low=1000, high=1600), dict(pan=1, low=380, high=600)


def load():
    """Seven-day averages, centred: they remove the weekly reporting rhythm and soften late batches."""
    df = pd.read_csv(Path(__file__).parent / "data" / "covid_india.csv", parse_dates=["date"]).set_index("date")
    return df.rolling(7, center=True, min_periods=4).mean().loc[START:].reset_index()


def when(date):
    return LEAD + (pd.to_datetime(date) - START) / pd.Timedelta(days=1) * DAY


def tap_times(df, field, unit, rng):
    count = np.diff(np.floor(df[field].cumsum().to_numpy() / unit).astype(int), prepend=0)
    return np.repeat(when(df.date).to_numpy(), count) + rng.random(count.sum()) * DAY


def build():
    df, rng = load(), np.random.default_rng(9)
    end = float(when(df.date.iloc[-1]) + DAY)
    span = [START.isoformat(), df.date.iloc[-1].isoformat()]

    def row(field, title, top, color, ticks, last):
        return alt.Chart(df).mark_area(color=color, opacity=0.95).encode(
            x=alt.X("date:T", title=None, scale=alt.Scale(domain=span, nice=False),
                    axis=alt.Axis(tickCount=12, format="%b %Y", grid=False, labels=last, ticks=last)),
            y=alt.Y(f"{field}:Q", scale=alt.Scale(domain=(0, top), nice=False), title=None,
                    axis=alt.Axis(values=ticks, format=",.0f", gridColor=GRID, minExtent=60)),
        ).properties(width=1000, height=200, title=alt.Title(title, anchor="start", frame="group", color="#efefef", fontSize=15, fontWeight="normal"))

    chart = themed(alt.vconcat(
        row("cases", "Left ear: cases a day", 450_000, BLUE, [0, 200_000, 400_000], False),
        row("deaths", "Right ear: deaths a day", 4_500, ORANGE, [0, 2_000, 4_000], True), spacing=10))

    sound = au.Soundscape(end + 1.2, wet=0, target_db=-21.0)  # no room: an echo would leak into the other ear
    sound.taps("cases", tap_times(df, "cases", CASES_PER_TAP, rng), **CASES)
    sound.taps("deaths", tap_times(df, "deaths", DEATHS_PER_TAP, rng), **DEATHS)
    years = pd.to_datetime(["2021-01-01", "2022-01-01", "2023-01-01"])
    sound.notes("new year", when(years), au.midi("A3"), voice="glass", role="landmark", db=4)

    def key(count, ear):
        return au.Soundscape(1.5, wet=0, target_db=-21.0).taps("key", 0.1 + rng.random(count), **ear)

    low, peak = trough(df), df.loc[df.cases.idxmax()]
    weeks = round((peak.date - low.date).days / 7)
    return au.Scene(
        id="india",
        title="How sudden was India’s Delta wave?",
        cue="Cases are in your left ear, deaths in your right. Wait for early 2021, when both have nearly gone quiet.",
        takeaway=(f"In {low.date:%B %Y} India was reporting about {low.cases / 1000:.0f},000 cases a day. By {peak.date:%-d %B}, {weeks} weeks later, it was {peak.cases / 1000:.0f},000. "
                  "Deaths peaked two weeks after cases, at about 4,200 a day. WHO estimates that the true toll was many times the reported one."),
        chart=chart,
        sound=sound,
        curtains=[(0, LEAD, end), (1, LEAD, end)],
        readout=[(0, "")] + [(float(t), d.strftime("%d %B %Y")) for t, d in zip(when(df.date), df.date)],
        layers=[
            ("cases", "One high tap for every 10,000 reported cases, in the left ear",
             "Nothing is rescaled, so the quiet of early 2021 and the roar of April come from one rule. That contrast is the suddenness."),
            ("deaths", "One low tap for every 100 reported deaths, in the right ear",
             "The units are chosen so that both ears are equally busy when one death is reported for every 100 cases. If the right ear lags or outweighs the left, that is in the data."),
            ("new year", "A glass note at the start of 2021, 2022 and 2023", "Three marks are enough to place the waves, and leave the ears free."),
        ],
        keys=[("50,000 cases a day", key(round(5 / DAY), CASES)), ("500 deaths a day", key(round(5 / DAY), DEATHS))],
        credit=("JHU CSSE COVID-19 Data (CC BY 4.0), to 9 March 2023, as seven-day averages by report date. Many deaths were never reported: WHO estimated "
                "4.7 million excess deaths in India in 2020 and 2021, against 481,000 reported, a figure India’s government disputes. Some states also added "
                "older deaths in batches, as Bihar did in June 2021. Best on headphones."),
    )


def trough(df):
    """The quietest day for cases between the first wave and the second."""
    between = df[df.date.between("2020-10-01", "2021-04-30")]
    return between.loc[between.cases.idxmin()]
