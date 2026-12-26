"""ILINet against hospital admissions: the same four winters, measured at two doors."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import BLUE, ORANGE, themed

HERE = Path(__file__).parent / "data"
SEASONS = {2022: "2022-23", 2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
WEEKS = 33  # from epidemiological week 40
STEP, GAP, LEAD = 0.32, 1.5, 0.6
VISITS, ADMISSIONS = (0, 9), (0, 18)  # percent of visits; admissions per 100,000
PITCH = ("A2", "A5")


def load():
    ili = pd.read_csv(HERE / "flu_ilinet.csv")
    year, week = ili.epiweek // 100, ili.epiweek % 100
    ili["season"] = np.where(week >= 40, year, year - 1)
    ili["week"] = ili.groupby("season").cumcount()
    # Epidemiological weeks end on Saturdays, as the NHSN weeks do, and week 1 holds 4 January.
    fourth = pd.to_datetime(year.astype(str) + "-01-04")
    ili["week_ending"] = fourth + pd.to_timedelta((5 - fourth.dt.dayofweek) % 7 + (week - 1) * 7, unit="D")
    nhsn = pd.read_csv(HERE / "flu_admissions.csv", parse_dates=["week_ending"])
    nhsn = nhsn[nhsn.state == "United States"][["week_ending", "rate"]]
    df = ili.merge(nhsn, on="week_ending", validate="one_to_one")
    return df[(df.week < WEEKS) & df.season.isin(SEASONS)].reset_index(drop=True)


def build():
    df = load()
    starts = dict(zip(SEASONS, LEAD + np.arange(len(SEASONS)) * (WEEKS * STEP + GAP)))
    df["at"] = df.season.map(starts) + df.week * STEP

    def panel(row, i, season):
        field, domain, color, title, ticks = (
            ("wili", VISITS, BLUE, "Visits for flu-like illness (%)", [0, 4, 8]) if row == 0 else
            ("rate", ADMISSIONS, ORANGE, "Flu admissions per 100,000", [0, 8, 16]))
        months = "datum.value < 5 ? 'Nov' : datum.value < 14 ? 'Jan' : datum.value < 22 ? 'Mar' : 'May'"
        chart = alt.Chart(df[df.season == season]).mark_line(color=color, strokeWidth=3.5, strokeJoin="round").encode(
            x=alt.X("week:Q", title=None, scale=alt.Scale(domain=(0, WEEKS), nice=False),
                    axis=alt.Axis(values=[4.4, 13.1, 21.6, 30.3], labelExpr=months, labels=row == 1)),
            y=alt.Y(f"{field}:Q", title=title if i == 0 else None, scale=alt.Scale(domain=domain, nice=False),
                    axis=alt.Axis(values=ticks, minExtent=30)))
        name = alt.Title(SEASONS[season] if row == 0 else "", color="#efefef", fontSize=15, fontWeight="normal")
        return chart.properties(width=235, height=185, title=name)

    rows = [alt.hconcat(*(panel(r, i, s) for i, s in enumerate(SEASONS)), spacing=30) for r in (0, 1)]
    chart = themed(alt.vconcat(*rows, spacing=8))

    sound = au.Soundscape(starts[2025] + WEEKS * STEP + 1.8)
    at, visits, admissions = (df[c].to_numpy().reshape(len(SEASONS), WEEKS) for c in ("at", "wili", "rate"))
    sound.glide("clinic visits", at, au.scale(visits, VISITS, PITCH), "strings", pan=-0.8)
    sound.glide("hospital admissions", at, au.scale(admissions, ADMISSIONS, PITCH), "clarinet", pan=0.8)
    sound.ticks("new year", [s + 13 * STEP for s in starts.values()], db=0)

    def key(values, domain, instrument, pan):
        steps = np.array([[0.1, 0.7], [0.8, 1.4], [1.5, 2.1]])
        return au.Soundscape(2.6).glide("key", steps, np.repeat(au.scale(values, domain, PITCH)[:, None], 2, axis=1), instrument, pan)

    n, curtains = len(SEASONS), []
    for i, s in enumerate(starts.values()):
        curtains += [(i, s, s + WEEKS * STEP), (n + i, s, s + WEEKS * STEP)]
    return au.Scene(
        id="severity",
        title="Did a bad winter at the clinic mean a bad winter in the hospital?",
        cue="Strings on the left are clinic visits for flu-like illness. The clarinet on the right is flu admissions. Listen for winters when only the clarinet climbs higher.",
        takeaway="Clinic visits peaked near 7 or 8 percent every winter. Hospital admissions did not keep to that: the 2024-25 peak was twice the 2022-23 one.",
        chart=chart,
        sound=sound,
        curtains=curtains,
        readout=[(0, "")] + [(s, SEASONS[k]) for k, s in starts.items()],
        layers=[
            ("clinic visits", "Strings. Higher pitch is a larger share of outpatient visits for flu-like illness (ILINet)",
             "Each measure has its own side and its own instrument, and neither breaks off, so two lines can be followed at once."),
            ("hospital admissions", "A clarinet. Higher pitch is more flu admissions per 100,000 (NHSN)",
             "The two have different units, so each has its own scale. Compare the shape and the change between winters, not one side's pitch with the other's."),
            ("new year", "A click at the turn of the year", "Fixes the peak in time."),
        ],
        keys=[("Visits: 2, 5, 8%", key([2, 5, 8], VISITS, "strings", -0.8)),
              ("Admissions: 2, 8, 16 per 100,000", key([2, 8, 16], ADMISSIONS, "clarinet", 0.8))],
        credit=("CDC ILINet via the Delphi Epidata API, and CDC NHSN hospital reports. Flu-like illness includes COVID-19, RSV and other "
                "viruses, and NHSN counts laboratory-confirmed flu only, which is part of why the two differ."),
    )
