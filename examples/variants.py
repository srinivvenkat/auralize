"""Variants replacing each other in the US. Each is an instrument whose loudness is its share of infections."""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd

import auralize as au

from .theme import AQUA, BLUE, SURFACE, themed

WEEK, LEAD = 0.18, 0.8  # seconds per week of data
# In order of arrival: instrument, note, color. The Omicron groups share one instrument and one hue.
GROUPS = {
    "Early lineages": ("strings", "E3", "#b9b9b9"),
    "Alpha": ("clarinet", "G#3", BLUE),
    "Delta": ("flute", "B3", AQUA),
    "BA.1 and BA.2": ("brass", "C#4", "#8a3510"),
    "BA.5": ("brass", "E4", "#e76624"),
    "XBB": ("brass", "F#4", "#a94613"),
    "JN.1": ("brass", "G#4", "#f39a6b"),
    "XFG": ("brass", "B4", "#c9541a"),
}
OTHERS = "#4a4a4a"


def load():
    return pd.read_csv(Path(__file__).parent / "data" / "covid_variants_us.csv", parse_dates=["week_ending"]).set_index("week_ending")


def when(date, first):
    return LEAD + (pd.to_datetime(date) - first) / pd.Timedelta(weeks=1) * WEEK


def reached(df, group, share):
    """The date a group's share first got this high, interpolated between reports."""
    y = df[group].to_numpy()
    k = int((y >= share).argmax())
    if y[k] < share or k == 0:
        return df.index[0] if y[k] >= share else None
    part = (share - y[k - 1]) / (y[k] - y[k - 1])
    return df.index[k - 1] + part * (df.index[k] - df.index[k - 1])


def takeover_weeks(df, group):
    """Weeks from a tenth to nine tenths of infections, or None if it never got that far."""
    end = reached(df, group, 0.9)
    return None if end is None else (end - reached(df, group, 0.1)) / pd.Timedelta(weeks=1)


def strength(share):
    """Power follows share. Shares under 1% are left silent: they are 20 dB down and would only blur the picture."""
    return np.sqrt(share.where(share >= 0.01, 0))


def build():
    df = load()
    first, last = df.index[0], df.index[-1]
    at = when(df.index, first).to_numpy()
    end = float(at[-1])
    order = [*GROUPS, "Others"]
    long = df[order].reset_index().melt("week_ending", var_name="group", value_name="share")
    long["order"] = long.group.map({g: i for i, g in enumerate(order)})
    span = [first.isoformat(), last.isoformat()]
    x = alt.X("week_ending:T", title=None, scale=alt.Scale(domain=span, nice=False), axis=alt.Axis(tickCount="year", format="%Y", grid=False))
    area = alt.Chart(long).mark_area(stroke=SURFACE, strokeWidth=1.5).encode(
        x=x, y=alt.Y("share:Q", stack="zero", title="Share of US infections", scale=alt.Scale(domain=(0, 1)),
                     axis=alt.Axis(format="%", values=[0, 0.5, 1])),
        color=alt.Color("group:N", legend=None, scale=alt.Scale(domain=order, range=[g[2] for g in GROUPS.values()] + [OTHERS])),
        order="order:O")
    # Each label sits where its group is at its widest.
    middle = {"Early lineages": "2021-02-06", "Alpha": "2021-05-08", "Delta": "2021-10-02", "BA.1 and BA.2": "2022-03-12", "BA.5": "2022-09-17",
              "XBB": "2023-07-22", "JN.1": "2024-11-16", "XFG": "2025-12-20"}
    stacked = df[order].cumsum(axis=1) - df[order] / 2
    near = {g: df.index[abs(df.index - pd.Timestamp(d)).argmin()] for g, d in middle.items()}
    labels = pd.DataFrame([{"week_ending": near[g], "y": stacked.loc[near[g], g], "label": {"Early lineages": "Early", "BA.1 and BA.2": "BA.1/2"}.get(g, g)}
                           for g in middle])
    dark = alt.condition(alt.FieldOneOfPredicate("label", ["Early", "JN.1", "BA.5"]), alt.value("#191919"), alt.value("#ffffff"))
    narrow = alt.FieldOneOfPredicate("label", ["Early", "Alpha"])  # too thin for a level label
    text = [alt.Chart(labels).transform_filter(test).mark_text(fontSize=15, fontWeight="bold", angle=angle).encode(
        x=x, y=alt.Y("y:Q", scale=alt.Scale(domain=(0, 1))), text="label:N", color=dark) for test, angle in ((narrow, 270), (~narrow, 0))]
    chart = themed(alt.layer(area, *text).properties(width=1000, height=430))

    pan = dict(zip(GROUPS, np.linspace(-0.7, 0.7, len(GROUPS))))
    sound = au.Soundscape(end + 1.8, wet=0.15)
    for group, (instrument, note, _) in GROUPS.items():
        sound.glide(group, at, au.midi(note), instrument, pan[group], strength=strength(df[group]))
    sound.glide("Others", at, au.midi("E2"), "strings", 0.0, strength=strength(df["Others"]), role="bed", db=-8)
    lead = {g: reached(df, g, 0.5) for g in list(GROUPS)[1:]}
    sound.notes("takeover", when(list(lead.values()), first), [au.midi(GROUPS[g][1]) + 12 for g in lead], voice="glass",
                pan=[pan[g] for g in lead], role="landmark", db=2)
    sound.ticks("new year", when([f"{y}-01-01" for y in range(2022, last.year + 1)], first), db=-2)

    def key(groups):
        clip = au.Soundscape(0.9 * len(groups) + 0.8, wet=0.15)
        for i, g in enumerate(groups):
            clip.glide(g, [0.1 + 0.9 * i, 0.9 + 0.9 * i], au.midi(GROUPS[g][1]), GROUPS[g][0], pan[g])
        return clip

    omicron, delta = takeover_weeks(df, "BA.1 and BA.2"), takeover_weeks(df, "Delta")
    kin = "Part of Omicron, so it shares the brass and steps up from the group before."
    about = {
        "Early lineages": ("Strings: the original virus and its early descendants, including D614G", "Each group's loudness is its share of infections, so all of them together stay equally loud. What changes is who is playing."),
        "Alpha": ("Clarinet: B.1.1.7", "The first three groups are distant relatives, so each has an instrument of its own."),
        "Delta": ("Flute: B.1.617.2 and its AY descendants", "For five months it is almost the only sound."),
        "BA.1 and BA.2": ("Brass: the first Omicron groups", "All of Omicron is brass. You hear a family take over, and then its members replace each other."),
        "BA.5": ("Brass: BA.4, BA.5 and BQ.1", kin), "XBB": ("Brass: XBB recombinants, such as XBB.1.5 and EG.5", kin),
        "JN.1": ("Brass: BA.2.86, JN.1 and descendants, such as KP.3 and LP.8.1", kin),
        "XFG": ("Brass: XFG and descendants", "XFG is a cross between two JN.1 descendants. It is the only branch since JN.1 to lead for long enough to be heard as an era of its own."),
        "Others": ("A quiet low string tone: Beta, Gamma, Epsilon, Iota, Mu, BA.3.2 and unnamed lineages", "None of these led in the US. The layer is kept 8 dB down on purpose, so it is quieter than its share."),
    }
    return au.Scene(
        id="variants",
        title="What does one variant replacing another sound like?",
        cue="Each variant is an instrument, and its loudness is its share of US infections. Strings, clarinet and flute come first. Omicron is brass, one step higher with each new branch.",
        takeaway=(f"The first Omicron wave was the abrupt one: from a tenth of infections to nine tenths in about {round(omicron)} weeks. Delta took about {round(delta)}. "
                  "Everything that has led since is part of the Omicron family."),
        chart=chart,
        sound=sound,
        curtains=[(0, LEAD, end)],
        readout=[(0, "")] + [(float(when(d, first)), d.strftime("%B %Y")) for d in pd.date_range("2021-01-02", last, freq="7D")],
        layers=[(g, *about[g]) for g in order] + [
            ("takeover", "A glass note when a group passes half of all infections", "The change of majority, in the pitch of the new group."),
            ("new year", "A click at the start of each year", "A time ruler.")],
        keys=[("Early, Alpha, Delta", key(list(GROUPS)[:3])), ("The Omicron family", key(list(GROUPS)[3:]))],
        credit=(f"CDC variant proportions, to {last:%d %B %Y}. Weighted estimates until May 2025, then raw shares over four weeks, from few samples in late 2026. "
                "Pitch shows the order of arrival and nothing else. Shares under 1% are not played. A share says nothing about how many people were infected."),
    )
