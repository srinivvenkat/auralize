"""Three Ebola scenes: West Africa by country, the DRC in 2026 by province, and the pace of three epidemics."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import AQUA, BLUE, GRID, MUTED, ORANGE, themed

HERE = Path(__file__).parent / "data"
LEAD = 0.8
# Taps for a place in the west, middle and east, each with its own band of pitch: (pan, low Hz, high Hz)
HIGH, MIDDLE, LOW = (1200, 1700), (650, 900), (400, 550)


def counts(cumulative, unit=1):
    """New units per row from a running total, so that rounding never adds or loses more than one."""
    return np.diff(np.floor(cumulative.to_numpy() / unit).astype(int), prepend=0)


def tap_times(start, count, width, rng):
    return np.repeat(start, count) + rng.random(count.sum()) * width


def strips(weekly, order, colors, span, title, top, date_format, ticks):
    """One strip of weekly bars per place, on a shared scale."""
    rows = []
    for i, name in enumerate(order):
        last = i == len(order) - 1
        rows.append(alt.Chart(weekly[weekly.place == name]).mark_rect(color=colors[i]).encode(
            x=alt.X("start:T", title=None, scale=alt.Scale(domain=span, nice=False),
                    axis=alt.Axis(format=date_format, tickCount=ticks, grid=False, labels=last, ticks=last)), x2="stop:T",
            y=alt.Y("cases:Q", title=title if i == 1 else None, scale=alt.Scale(domain=(0, top), nice=False),
                    axis=alt.Axis(tickCount=3, gridColor=GRID, minExtent=50)), y2=alt.datum(0),
            tooltip=["place:N", "start:T", "cases:Q"],
        ).properties(width=1000, height=128, title=alt.Title(name, anchor="start", frame="group", color="#efefef", fontSize=15, fontWeight="normal")))
    return themed(alt.vconcat(*rows, spacing=10))


def tap_key(count, seconds, band, pan, rng, room):
    return au.Soundscape(seconds + 1, **room).taps("key", 0.1 + rng.random(count) * seconds, pan, *band)


class west_africa:
    """Three countries, one tap per ten people reported."""

    WEEK, PEOPLE_PER_TAP = 0.48, 10
    PLACES = {"Sierra Leone": (-0.8, MIDDLE), "Guinea": (0.0, HIGH), "Liberia": (0.8, LOW)}  # west to east

    @classmethod
    def load(cls):
        df = pd.read_csv(HERE / "ebola_west_africa.csv", parse_dates=["week_ending"])
        return df[df.week_ending.between("2014-03-30", "2016-01-03")].reset_index(drop=True)

    @classmethod
    def build(cls):
        df, rng = cls.load(), np.random.default_rng(3)
        start = LEAD + np.arange(len(df)) * cls.WEEK
        monday = df.week_ending - pd.Timedelta(days=6)
        weekly = pd.concat([pd.DataFrame({"place": p, "start": monday, "stop": monday + pd.Timedelta(days=6), "cases": counts(df[p])})
                            for p in cls.PLACES])
        span = [monday.iloc[0].isoformat(), (df.week_ending.iloc[-1] + pd.Timedelta(days=1)).isoformat()]
        chart = strips(weekly, list(cls.PLACES), [ORANGE, BLUE, AQUA], span, "Reported cases a week", 1500, "%b %Y", 10)
        end, room = start[-1] + cls.WEEK, dict(room=1.2, wet=0.12, target_db=-21.0)
        sound = au.Soundscape(end + 2, **room)
        for place, (pan, band) in cls.PLACES.items():
            sound.taps(place, tap_times(start, counts(df[place], cls.PEOPLE_PER_TAP), cls.WEEK, rng), pan, *band)
        months = pd.date_range("2014-04-01", "2016-01-01", freq="MS")
        sound.ticks("months", LEAD + (months - monday.iloc[0]).days / 7 * cls.WEEK, db=-3)
        total = int(df[list(cls.PLACES)].iloc[-1].sum())
        spot = {"Sierra Leone": "on the left", "Guinea": "in the centre, highest", "Liberia": "on the right, lowest"}
        why = {"Sierra Leone": "Left to right is west to east. A side, a pitch band and a colour for each country keep three epidemics apart.",
               "Guinea": "The epidemic was found here first, and for two months this is almost all you hear.",
               "Liberia": "The steepest rise. Mute the other two to hear it alone."}
        return au.Scene(
            id="west-africa",
            title="West Africa, 2014 to 2015: one epidemic or three?",
            cue="Each tap is ten people reported with Ebola. Sierra Leone is on the left, Guinea in the centre, Liberia on the right.",
            takeaway=f"Three epidemics, linked but out of step. Guinea came first and never went quiet, Liberia rose fastest, and Sierra Leone took over by the end of 2014. More than {total // 100 * 100:,} people were reported ill, and over 11,000 died.",
            chart=chart, sound=sound, curtains=[(i, LEAD, float(end)) for i in range(3)],
            readout=[(0, "")] + [(float(t), d.strftime("Week to %d %b %Y")) for t, d in zip(start, df.week_ending)],
            layers=[(p, f"One tap per ten people reported ill in {p}, {spot[p]}", why[p]) for p in cls.PLACES]
            + [("months", "A click on the first of each month", "A time ruler. Timing inside a week is not meaningful.")],
            keys=[(f"{p}, 200 people in a week", tap_key(20, cls.WEEK, band, pan, rng, room)) for p, (pan, band) in cls.PLACES.items()],
            credit=("WHO situation reports via the Humanitarian Data Exchange, and OCHA before 29 August 2014 (CC0). Confirmed, probable and "
                    "suspected cases by the week they were reported. Reports came in batches, so single tall bars, such as Liberia's in "
                    "late October 2014, are backlogs rather than outbreaks."),
        )


class drc:
    """The epidemic that began in May 2026, one tap per person."""

    WEEK = 1.4
    PLACES = {"Other provinces": (-0.8, MIDDLE), "Nord-Kivu": (0.1, LOW), "Ituri": (0.8, HIGH)}  # west to east
    START = pd.Timestamp("2026-05-15")

    @classmethod
    def load(cls):
        return pd.read_csv(HERE / "ebola_drc_2026.csv", parse_dates=["date"]).query("date >= @start", local_dict={"start": cls.START}).reset_index(drop=True)

    @classmethod
    def weekly(cls, df):
        week = (df.date - cls.START).dt.days // 7
        new = pd.DataFrame({p: counts(df[p]) for p in cls.PLACES}).groupby(week).sum()
        return new[(df.groupby(week).size() == 7)]

    @classmethod
    def build(cls):
        df, rng = cls.load(), np.random.default_rng(4)
        day = cls.WEEK / 7
        start = LEAD + np.arange(len(df)) * day
        week = cls.START + pd.to_timedelta((df.date - cls.START).dt.days // 7 * 7, unit="D")
        weekly = pd.concat([pd.DataFrame({"place": p, "start": week, "cases": counts(df[p])}) for p in cls.PLACES])
        weekly = weekly.groupby(["place", "start"], as_index=False).cases.sum()
        weekly["stop"] = weekly.start + pd.Timedelta(days=6)
        last = df.date.iloc[-1]
        span = [cls.START.isoformat(), (last + pd.Timedelta(days=1)).isoformat()]
        chart = strips(weekly, list(cls.PLACES), [AQUA, ORANGE, BLUE], span, "Confirmed cases a week", 800, "%b %Y", 8)
        end, room = start[-1] + day, dict(room=1.2, wet=0.12, target_db=-21.0)
        sound = au.Soundscape(end + 2, **room)
        for place, (pan, band) in cls.PLACES.items():
            sound.taps(place, tap_times(start, counts(df[place]), day, rng), pan, *band)
        months = pd.date_range("2026-06-01", last, freq="MS")
        sound.ticks("months", LEAD + (months - cls.START).days * day, db=0)
        total = int(df[list(cls.PLACES)].iloc[-1].sum())
        return au.Scene(
            id="drc-2026",
            title="DRC, 2026: where is Ebola moving?",
            cue="Each tap is one person with confirmed Ebola. Ituri is high and on the right. Nord-Kivu is low, near the centre. Listen to the balance between them.",
            takeaway=f"The epidemic was still going on {last:%-d %B %Y}, with {total:,} people confirmed. Ituri has slowed since the summer. Nord-Kivu has not, and since late November it has had more new cases than Ituri.",
            chart=chart, sound=sound, curtains=[(i, LEAD, float(end)) for i in range(3)],
            readout=[(0, "")] + [(float(t), d.strftime("%d %B %Y")) for t, d in zip(start, df.date)],
            layers=[
                ("Ituri", "One tap per confirmed case in Ituri, high and on the right", "One tap is one person, as in the measles scene. The audience hears people, not an index."),
                ("Nord-Kivu", "One tap per confirmed case in Nord-Kivu, low and near the centre", "It lies south of Ituri, so it is lower. The shift between provinces becomes a shift from high to low."),
                ("Other provinces", "One tap per confirmed case elsewhere in the DRC, on the left", "The other provinces lie to the west. This layer tells you whether the epidemic is spreading out."),
                ("months", "A click on the first of each month", "A time ruler."),
            ],
            keys=[("Ituri, 200 cases in a week", tap_key(200, cls.WEEK, *cls.PLACES["Ituri"][::-1], rng, room)),
                  ("Nord-Kivu, 200 cases in a week", tap_key(200, cls.WEEK, *cls.PLACES["Nord-Kivu"][::-1], rng, room))],
            credit=(f"INSP situation reports, compiled by the ONE Campaign (MIT licence), to {last:%-d %B %Y}. Bundibugyo virus. Confirmed cases by "
                    "report date, recent counts may be revised, and jumps can be batches of late reports. Reports by province start on 31 May, and the days before are filled in evenly."),
        )


class pace:
    """Three epidemics from their first confirmed case, each one unbroken climbing tone."""

    WEEKS, STEP = 52, 0.62
    CASES, PITCH, LINE = (50, 20000), ("A2", "A5"), 10000
    EPIDEMICS = {"west_africa": ("West Africa 2014", "strings", -0.8, BLUE), "kivu_2018": ("Kivu and Ituri 2018", "clarinet", 0.0, AQUA),
                 "drc_2026": ("DRC 2026", "flute", 0.8, ORANGE)}

    @classmethod
    def load(cls):
        df = pd.read_csv(HERE / "ebola_pace.csv").melt("week", var_name="epidemic", value_name="cases").dropna()
        return df[(df.week <= cls.WEEKS) & (df.cases >= cls.CASES[0])].reset_index(drop=True)

    @classmethod
    def pitch(cls, cases):
        return au.scale(np.log10(cases), np.log10(cls.CASES), cls.PITCH)

    @classmethod
    def crossings(cls, df):
        """When each epidemic passed 10,000, in weeks, read off the same lines that are drawn and heard."""
        return {k: float(np.interp(np.log10(cls.LINE), np.log10(g.cases), g.week))
                for k, g in df.groupby("epidemic") if g.cases.max() >= cls.LINE}

    @classmethod
    def build(cls):
        df = cls.load()
        df["at"] = LEAD + df.week * cls.STEP
        df["name"] = df.epidemic.map({k: v[0] for k, v in cls.EPIDEMICS.items()})
        names, colors = [v[0] for v in cls.EPIDEMICS.values()], [v[3] for v in cls.EPIDEMICS.values()]
        x = alt.X("week:Q", title="Weeks since the first confirmed case", scale=alt.Scale(domain=(0, cls.WEEKS), nice=False),
                  axis=alt.Axis(tickCount=12))
        y = alt.Y("cases:Q", title="People confirmed so far (each step is ten times more)", axis=alt.Axis(values=[100, 1000, 10000], format=","),
                  scale=alt.Scale(type="log", domain=cls.CASES, nice=False))
        color = alt.Color("name:N", scale=alt.Scale(domain=names, range=colors), legend=alt.Legend(title=None, symbolType="stroke", symbolStrokeWidth=4))
        lines = alt.Chart(df).mark_line(strokeWidth=4, strokeCap="round", strokeJoin="round").encode(x=x, y=y, color=color)
        crossed = cls.crossings(df)
        meet = pd.DataFrame({"week": crossed.values(), "cases": cls.LINE, "name": [cls.EPIDEMICS[k][0] for k in crossed]})
        rule = alt.Chart(pd.DataFrame({"cases": [cls.LINE]})).mark_rule(color=MUTED, strokeDash=[6, 4], strokeWidth=1.5).encode(y=y)
        points = alt.Chart(meet, name="crossings").mark_circle(size=170, opacity=1, stroke="#efefef", strokeWidth=2).encode(x=x, y=y, color=color)
        chart = themed(alt.layer(rule, lines, points).properties(width=1000, height=440))
        end = LEAD + cls.WEEKS * cls.STEP
        rings = LEAD + np.array(list(crossed.values())) * cls.STEP
        sound = au.Soundscape(end + 2.0, wet=0.15)
        for k, (name, instrument, pan, _) in cls.EPIDEMICS.items():
            g = df[df.epidemic == k]
            sound.glide(name, g["at"], cls.pitch(g.cases), instrument, pan)
        sound.drone("10,000 people", [0.1, end], [cls.pitch(cls.LINE)] * 2, db=-9)
        sound.notes("crossing", rings, cls.pitch(cls.LINE), voice="glass", pan=[cls.EPIDEMICS[k][2] for k in crossed], role="landmark", db=8)

        def key(k):
            _, instrument, pan, _ = cls.EPIDEMICS[k]
            return au.Soundscape(2.8, wet=0.15).glide("key", [0.1, 2.3], cls.pitch([100, 10000]), instrument, pan)

        west, drc_now = round(crossed["west_africa"]), round(crossed["drc_2026"])
        return au.Scene(
            id="pace",
            title="How fast did three Ebola epidemics grow?",
            cue="Three epidemics climb from their first weeks towards a held tone at 10,000 people. Strings on the left: West Africa. Clarinet in the centre: Kivu 2018. Flute on the right: the DRC in 2026.",
            takeaway=f"The 2026 epidemic reached 10,000 confirmed cases after about {drc_now} weeks. West Africa took about {west}. Kivu, over its first year, stayed under 3,000.",
            chart=chart, sound=sound, curtains=[(0, LEAD, end)],
            reveals={"crossings": rings},
            readout=[(0, "")] + [(LEAD + w * cls.STEP, f"Week {w}") for w in range(cls.WEEKS + 1)],
            layers=[
                ("West Africa 2014", "Strings on the left. Pitch is the running total of confirmed cases", "An unbroken tone lets you hear the climb itself. How quickly the pitch rises is how quickly the epidemic grows."),
                ("Kivu and Ituri 2018", "A clarinet in the centre", "Three instruments and three positions, so each can be followed while the others play. The same region as part of the 2026 epidemic, with a different virus and a vaccine in use."),
                ("DRC 2026", "A flute on the right. It stops where the data stop", "When it goes silent, that is today. The other two carry on into weeks this epidemic has not reached."),
                ("10,000 people", "A held tone at 10,000 confirmed cases", "The level to climb to. As an instrument closes in, the two tones rub against each other, then merge."),
                ("crossing", "A glass note when an epidemic passes 10,000", "It marks the moment the ear is waiting for, on the side of the epidemic that got there."),
            ],
            keys=[(f"{cls.EPIDEMICS[k][1].capitalize()}, 100 to 10,000", key(k)) for k in cls.EPIDEMICS],
            credit=("ONE Campaign comparison of WHO and INSP reports (MIT licence), and UNICEF's record of the 2018 to 2020 epidemic, which ends in August "
                    "2019 (CC BY). Confirmed cases only, weekly, with the tone drawn between weeks. Each starts to sound at 50 cases. Testing was far scarcer in "
                    "2014, when many cases were never confirmed, so part of the gap is testing. The viruses differ too: Zaire in 2014 and 2018, Bundibugyo in 2026."),
        )
