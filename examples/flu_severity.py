"""ILINet against hospital admissions: the same four winters, measured at two doors."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import BLUE, ORANGE, SURFACE, themed

HERE = Path(__file__).parent / "data"
SEASONS = {2022: "2022-23", 2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
WEEKS = 33  # from epidemiological week 40
STEP, GAP, LEAD = 0.38, 1.5, 0.6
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
        chart = alt.Chart(df[df.season == season], name=f"{field}{i}").mark_circle(
            color=color, size=80, opacity=1, stroke=SURFACE, strokeWidth=1.5).encode(
            x=alt.X("week:Q", title=None, scale=alt.Scale(domain=(0, WEEKS), nice=False),
                    axis=alt.Axis(values=[4.4, 13.1, 21.6, 30.3], labelExpr=months, labels=row == 1)),
            y=alt.Y(f"{field}:Q", title=title if i == 0 else None, scale=alt.Scale(domain=domain, nice=False),
                    axis=alt.Axis(values=ticks, minExtent=30)))
        name = alt.Title(SEASONS[season] if row == 0 else "", color="#efefef", fontSize=15, fontWeight="normal")
        return chart.properties(width=235, height=185, title=name)

    rows = [alt.hconcat(*(panel(r, i, s) for i, s in enumerate(SEASONS)), spacing=30) for r in (0, 1)]
    chart = themed(alt.vconcat(*rows, spacing=8))

    sound = au.Soundscape(starts[2025] + WEEKS * STEP + 1.8)
    sound.notes("clinic visits", df["at"], au.scale(df.wili, VISITS, PITCH), voice="mallet", pan=-0.7, length=0.7)
    sound.notes("hospital admissions", df["at"] + STEP / 2, au.scale(df.rate, ADMISSIONS, PITCH), voice="glass", pan=0.7, length=0.5)
    sound.ticks("new year", [s + 13 * STEP for s in starts.values()], db=-8)

    def key(values, domain, voice, pan):
        return au.Soundscape(2.4).notes("key", 0.1 + 0.6 * np.arange(3), au.scale(values, domain, PITCH), voice=voice, pan=pan)

    n, curtains = len(SEASONS), []
    for i, s in enumerate(starts.values()):
        curtains += [(i, s, s + WEEKS * STEP), (n + i, s, s + WEEKS * STEP)]
    reveals = {f"wili{i}": df["at"][df.season == s] for i, s in enumerate(SEASONS)}
    reveals |= {f"rate{i}": df["at"][df.season == s] + STEP / 2 for i, s in enumerate(SEASONS)}
    return au.Scene(
        id="severity",
        title="Did a bad winter at the clinic mean a bad winter in the hospital?",
        cue="Wood on the left is clinic visits for flu-like illness. Glass on the right is flu admissions. Listen for winters when only the right side climbs higher.",
        takeaway="Clinic visits peaked near 7 or 8 percent every winter. Hospital admissions did not keep to that: the 2024-25 peak was twice the 2022-23 one.",
        chart=chart,
        sound=sound,
        curtains=curtains,
        reveals=reveals,
        readout=[(0, "")] + [(s, SEASONS[k]) for k, s in starts.items()],
        layers=[
            ("clinic visits", "One wooden note a week. Higher pitch is a larger share of outpatient visits for flu-like illness (ILINet)",
             "Each measure has its own side and its own voice, so two lines can be followed at once."),
            ("hospital admissions", "One glass note a week, just after the wooden one. Higher pitch is more flu admissions per 100,000 (NHSN)",
             "The two have different units, so each has its own scale. Compare the shape and the change between winters, not one side's pitch with the other's."),
            ("new year", "A click at the turn of the year", "Fixes the peak in time."),
        ],
        keys=[("Visits: 2, 5, 8%", key([2, 5, 8], VISITS, "mallet", -0.7)),
              ("Admissions: 2, 8, 16 per 100,000", key([2, 8, 16], ADMISSIONS, "glass", 0.7))],
        credit=("CDC ILINet via the Delphi Epidata API, and CDC NHSN hospital reports. Flu-like illness includes COVID-19, RSV and other "
                "viruses, and NHSN counts laboratory-confirmed flu only, which is part of why the two differ."),
    )
