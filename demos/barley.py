"""Barley yields, 1931 and 1932. A pair of notes falls or rises; one site goes the other way."""

import altair as alt
import numpy as np
from vega_datasets import data

import auralize as au

from examples.theme import BLUE, MUTED, ORANGE, SURFACE, themed

YIELD = (10, 70)
PITCH = ("A2", "A5")
PAIR, SECOND, SITE_GAP, LEAD = 0.95, 0.36, 1.0, 0.8
YEARS = [1931, 1932]


def load():
    raw = data.barley()
    raw["year"] = raw.year.astype(int)
    wide = raw.pivot(index=["site", "variety"], columns="year", values="yield").reset_index()
    wide.columns = ["site", "variety", "y1931", "y1932"]
    change = (wide.y1932 - wide.y1931).groupby(wide.site).mean().sort_values()
    wide["order"] = wide.site.map({s: i for i, s in enumerate(change.index)})
    wide = wide.sort_values(["order", "variety"]).reset_index(drop=True)
    wide["at"] = LEAD + np.arange(len(wide)) * PAIR + wide.order * SITE_GAP
    return wide


def build():
    wide = load()
    sites = list(wide.site.unique())
    dots = wide.melt(["site", "variety", "order", "at"], ["y1931", "y1932"], "year", "yield")
    dots["year"] = dots.year.str[1:].astype(int)
    dots["at"] += np.where(dots.year == 1932, SECOND, 0)
    dots = dots.sort_values(["order", "variety", "year"]).reset_index(drop=True)
    dots["label"] = dots.year.astype(str)

    x = alt.X("yield:Q", scale=alt.Scale(domain=YIELD, nice=False), axis=alt.Axis(values=[20, 40, 60], title="bushels per acre"))
    panels = []
    for i, site in enumerate(sites):
        y = alt.Y("variety:N", title=None, axis=alt.Axis(labels=i == 0, ticks=False, domain=False, grid=False, labelLimit=140))
        links = alt.Chart(wide[wide.site == site], name=f"links{i}").mark_rule(color=MUTED, strokeWidth=2).encode(
            x=alt.X("y1931:Q", scale=alt.Scale(domain=YIELD, nice=False)), x2="y1932:Q", y=y)
        points = alt.Chart(dots[dots.site == site], name=f"dots{i}").mark_circle(
            size=130, opacity=1, stroke=SURFACE, strokeWidth=2).encode(
            x=x, y=y,
            color=alt.Color("label:N", scale=alt.Scale(domain=["1931", "1932"], range=[BLUE, ORANGE]),
                            legend=alt.Legend(title=None)))
        panels.append(alt.layer(links, points).properties(
            width=145, height=340, title=alt.Title(site, color="#efefef", fontSize=15, fontWeight="normal")))
    chart = themed(alt.hconcat(*panels, spacing=18))

    first = dots.year == 1931
    total = dots["at"].max() + 2.5
    sound = au.Soundscape(total, room=1.4, wet=0.18)
    sound.notes("yields", dots["at"], au.scale(dots["yield"], YIELD, PITCH),
                voice=np.where(first, "pluck", "glass"), pan=np.where(first, -0.45, 0.45))
    starts = [float(wide["at"][wide.site == s].min()) for s in sites]
    means = [wide.y1931[wide.site == s].mean() for s in sites]
    length = 10 * PAIR
    sound.drone("site average", [[s - 0.4, s + length + 0.2] for s in starts],
                au.scale(np.array(means)[:, None], YIELD, PITCH), bright=0.15, db=-13)

    def pair_key(a, b):
        return au.Soundscape(2.0).notes("key", [0.1, 0.1 + SECOND * 2], au.scale([a, b], YIELD, PITCH),
                                        voice=np.array(["pluck", "glass"]), pan=[-0.45, 0.45])

    reveals = {}
    for i, s in enumerate(sites):
        reveals[f"dots{i}"] = dots["at"][dots.site == s]
        reveals[f"links{i}"] = wide["at"][wide.site == s] + SECOND
    return au.Scene(
        id="barley",
        title="Six sites, ten varieties, two harvests. Which site is the odd one out?",
        cue="Each variety is two notes, 1931 then 1932. Listen for whether the second note falls or rises.",
        takeaway="At five sites the second note almost always falls. At Morris all ten rise.",
        chart=chart,
        sound=sound,
        reveals=reveals,
        readout=[(0, "")] + list(zip([s - 0.5 for s in starts], sites)),
        layers=[
            ("yields", "Two notes per variety: 1931 plucked on the left, 1932 glass on the right. Higher yield is higher pitch",
             "The comparison is within the pair, so the pair is the sound. Up or down is easier to hear than two separate levels."),
            ("site average", "The held tone is the site's 1931 average",
             "A reference tone, the audible version of a reference line."),
        ],
        keys=[("Yield fell 40 to 30", pair_key(40, 30)), ("Yield rose 30 to 40", pair_key(30, 40))],
        credit="Immer et al. (1934), via vega_datasets",
    )
