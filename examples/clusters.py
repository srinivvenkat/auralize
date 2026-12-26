"""Two counties with nearly the same average vaccination, and very different numbers of unvaccinated students per square mile."""

import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import AQUA, MUTED, ORANGE, themed

HERE = Path(__file__).parent / "data"
COUNTIES = {"Gaines": "Gaines County, Texas", "Spartanburg": "Spartanburg County, South Carolina"}
MILE = 69.0  # miles per degree of latitude
WIDE, HIGH = 52.0, 44.0  # miles shown for each county, the same for both
SPREAD = 0.066  # degrees; the smoothing distance of the preprint, about four miles
PER_TAP = 10  # unvaccinated students
OPENING, SWEEP, GAP = 2.4, 16.0, 1.6  # seconds: the average alone, west to east, silence
STARTS = {"Gaines": 0.6, "Spartanburg": 0.6 + OPENING + SWEEP + GAP}
COVERAGE = ("C2", "C4")  # 0% to 100% vaccinated
NORTH = (400.0, 1600.0)  # Hz, south edge to north edge


def load():
    return pd.read_csv(HERE / "measles_clusters.csv")


def averages(df):
    total = df.groupby("county")[["students", "unvaccinated"]].sum()
    return 1 - total.unvaccinated / total.students


def outlines():
    """County borders in miles from the middle of the county, and that middle in degrees."""
    borders, middles = {}, {}
    for county, ring in json.loads((HERE / "measles-counties.json").read_text()).items():
        ring = np.array(ring)
        middles[county] = (ring.min(axis=0) + ring.max(axis=0)) / 2
        borders[county] = miles(ring[:, 0], ring[:, 1], middles[county])
    return borders, middles


def miles(lon, lat, middle):
    return np.column_stack([(lon - middle[0]) * MILE * np.cos(np.radians(middle[1])), (lat - middle[1]) * MILE])


def inside(points, ring):
    """Even-odd test: which points lie within the border."""
    (x, y), (x0, y0), (x1, y1) = points.T[:, :, None], ring[:-1].T[:, None], ring[1:].T[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        crosses = ((y0 > y) != (y1 > y)) & (x < x0 + (y - y0) * (x1 - x0) / (y1 - y0))
    return crosses.sum(axis=1) % 2 == 1


def students(df, borders, middles, rng):
    """One row per ten unvaccinated students, scattered around their school or district and kept inside the county.

    The scatter is not data. It applies the same smoothing distance to both
    counties, so that three district points and 91 schools can be compared.
    """
    out = []
    for county, group in df.dropna().groupby("county"):
        # Every tenth student in the list, so that schools with fewer than ten still count towards the total.
        tenth = np.arange(PER_TAP // 2, group.unvaccinated.sum(), PER_TAP)
        home = group.iloc[np.searchsorted(group.unvaccinated.cumsum(), tenth, side="right")]
        lonlat = home[["longitude", "latitude"]].to_numpy()
        spot, redo = np.zeros_like(lonlat), np.ones(len(home), dtype=bool)
        while redo.any():
            draw = lonlat[redo] + rng.normal(0, SPREAD, (redo.sum(), 2))
            spot[redo] = miles(draw[:, 0], draw[:, 1], middles[county])
            redo = ~inside(spot, borders[county])
        out.append(pd.DataFrame({"county": county, "east": spot[:, 0], "north": spot[:, 1]}))
    return pd.concat(out, ignore_index=True)


def when(county, east):
    return STARTS[county] + OPENING + au.scale(east, (-WIDE / 2, WIDE / 2), (0, SWEEP))


def pan(east):
    return au.scale(east, (-WIDE / 2, WIDE / 2), (-0.9, 0.9))


def tap_hz(north):
    low, high = NORTH
    return low * (high / low) ** au.scale(north, (-HIGH / 2, HIGH / 2), (0, 1))


def panel(county, df, dots, border, middle):
    x = alt.X("east:Q", axis=None, scale=alt.Scale(domain=(-WIDE / 2, WIDE / 2), nice=False))
    y = alt.Y("north:Q", axis=None, scale=alt.Scale(domain=(-HIGH / 2, HIGH / 2), nice=False))
    outline = pd.DataFrame(border, columns=["east", "north"]).reset_index()
    group = df[df.county == county].dropna()
    where = miles(group.longitude, group.latitude, middle)
    sites = pd.DataFrame({"east": where[:, 0], "north": where[:, 1], "Students": group.students, "Unvaccinated": group.unvaccinated,
                          "Kind": "School district" if county == "Gaines" else "School"})
    ruler = pd.DataFrame({"east": [WIDE / 2 - 11, WIDE / 2 - 1], "north": [-HIGH / 2 + 1.2] * 2})
    share = averages(df)[county]
    total = df[df.county == county].unvaccinated.sum()
    return alt.layer(
        alt.Chart(outline).mark_line(color="#5a5a5a", strokeWidth=1.5, fill="#262626").encode(x=x, y=y, order="index:O"),
        alt.Chart(dots[dots.county == county]).mark_circle(color=ORANGE, size=20, opacity=0.8).encode(x=x, y=y),
        alt.Chart(sites).mark_point(shape="cross", filled=True, color=AQUA, size=34, opacity=1).encode(
            x=x, y=y, tooltip=["Kind:N", "Students:Q", "Unvaccinated:Q"]),
        alt.Chart(ruler).mark_line(color=MUTED, strokeWidth=2).encode(x=x, y=y),
        alt.Chart(ruler.mean().to_frame().T).mark_text(color=MUTED, dy=-10, fontSize=13, text="10 miles").encode(x=x, y=y),
    ).properties(width=490, height=round(490 * HIGH / WIDE), title=alt.TitleParams(
        COUNTIES[county], subtitle=f"{share:.0%} vaccinated on average. {total:,} students are not.", anchor="start",
        color="#efefef", subtitleColor=MUTED, fontSize=17, subtitleFontSize=14, subtitlePadding=6, offset=10))


def build():
    df = load()
    borders, middles = outlines()
    dots = students(df, borders, middles, np.random.default_rng(5))
    share = averages(df)
    chart = themed(alt.hconcat(*(panel(c, df, dots, borders[c], middles[c]) for c in COUNTIES), spacing=20))

    end = STARTS["Spartanburg"] + OPENING + SWEEP
    sound = au.Soundscape(end + 1.6, room=1.2, wet=0.12, target_db=-21.0)
    tone = au.scale([share[c] for c in COUNTIES], (0, 1), COVERAGE)
    spans = np.array([STARTS[c] + np.array([0, OPENING - 0.4, OPENING, OPENING + SWEEP]) for c in COUNTIES])
    sound.glide("average", spans, np.tile(tone[:, None], 4), "strings", strength=[1, 1, 0.4, 0.4], role="bed", db=-20)
    at = np.concatenate([when(c, dots.east[dots.county == c]) for c in COUNTIES])
    hz = tap_hz(dots.north.to_numpy())
    sound.taps("unvaccinated students", at, pan(dots.east.to_numpy()), low=hz, high=hz, db=0)

    def average_key(value):
        pitch = au.scale(value, (0, 1), COVERAGE)
        return au.Soundscape(2.0, wet=0.12).glide("key", [0.1, 1.6], [pitch, pitch], "strings")

    rng = np.random.default_rng(3)
    place_key = au.Soundscape(3.4, wet=0.12, target_db=-21.0)
    for i, (east, north) in enumerate([(-20, -18), (-20, 18), (20, -18), (20, 18)]):
        place_key.taps(str(i), 0.1 + 0.8 * i + np.sort(rng.random(5)) * 0.4, pan(east), low=tap_hz(north), high=tap_hz(north))

    gaines, spartanburg = (df[df.county == c] for c in COUNTIES)
    times = spartanburg.unvaccinated.sum() / gaines.unvaccinated.sum()
    seconds = {c: when(c, 0) for c in COUNTIES}
    readout = [(0, "")]
    for c in COUNTIES:
        readout += [(STARTS[c], f"{c}: the average, {share[c]:.0%} vaccinated"), (STARTS[c] + OPENING, f"{c}: west"),
                    (float(seconds[c]) - SWEEP / 6, f"{c}: middle"), (float(seconds[c]) + SWEEP / 6, f"{c}: east")]
    return au.Scene(
        id="clusters",
        title="Can two counties with the same average carry different risk?",
        cue=f"First a held tone: the county's average. Then the map plays from west to east, one tap for every {PER_TAP} unvaccinated students. Compare the tones, then compare the taps.",
        takeaway=(f"The averages are close, {share.Gaines:.0%} and {share.Spartanburg:.0%}. But Spartanburg has {times:.0f} times as many unvaccinated students "
                  "in a smaller area. An average hides how many unvaccinated children are near each other."),
        chart=chart,
        sound=sound,
        curtains=[(i, STARTS[c] + OPENING, STARTS[c] + OPENING + SWEEP) for i, c in enumerate(COUNTIES)],
        readout=readout,
        layers=[
            ("average", "Strings. Pitch is the share of students vaccinated, on a scale from 0% to 100%",
             "It opens alone, then steps back and holds under the taps. The two tones are less than a semitone apart, which is how similar the counties look in a table."),
            ("unvaccinated students", f"One tap for every {PER_TAP} students. Left is west, right is east. A higher tap is further north",
             "Both maps use the same scale and the same speed, so closer taps mean more unvaccinated students in the same number of miles."),
        ],
        keys=[("85% average", average_key(0.85)), ("95%, the usual target", average_key(0.95)),
              ("Southwest, northwest, southeast, northeast", place_key)],
        credit=("Counts from Chen, Hupert and Bento (medRxiv, 2026; data MIT licence), based on state school reports. Crosses are schools in South Carolina but whole districts "
                "in Texas. Around each one, taps are scattered by about four miles, the smoothing used in the preprint. They are not home addresses, and gaps between "
                "them mean nothing. School locations from NCES. One South Carolina school with 3 unvaccinated students has no known location. "
                "The vaccination measures also differ: a full set of required vaccines in South Carolina, measles vaccine in Texas."),
    )
