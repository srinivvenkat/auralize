"""Can the data be read back out of the rendered audio?

These tests decode sound without looking at the score. If one fails, the chart
and the soundscape disagree.
"""

import altair as alt
import numpy as np
import pandas as pd
import pytest

import auralize as au
from auralize import synth
from auralize.synth import SR
from examples import anscombe, barley, quakes, seattle


@pytest.fixture(scope="module")
def solo():
    """Render one note at a time through the real layer path."""

    def render(**channels):
        return au.Soundscape(3.0).notes("n", 0.0, **channels).dry()["n"]

    return render


def heard_pitch(x):
    """Strongest spectral peak as a MIDI number, by parabolic interpolation."""
    mono = x.sum(axis=1)[: SR // 2] * np.hanning(SR // 2)
    s = np.log(np.abs(np.fft.rfft(mono, 1 << 18)) + 1e-12)
    i = int(s.argmax())
    a, b, c = s[i - 1 : i + 2]
    f = (i + 0.5 * (a - c) / (a - 2 * b + c)) * SR / (1 << 18)
    return 69 + 12 * np.log2(f / 440)


def heard_pan(x):
    left, right = np.sqrt((x**2).mean(axis=0))
    return np.arctan2(right, left) * 4 / np.pi - 1


def heard_level(x):
    return 20 * np.log10(np.hypot(synth.level(x[:, 0]), synth.level(x[:, 1])))


def test_anscombe_values_can_be_read_back(solo):
    df = anscombe.load()
    pitch = au.scale(df.y, anscombe.Y, anscombe.PITCH)
    pan = au.scale(df.x, anscombe.X, (-0.8, 0.8))
    clips = [solo(pitch=p, pan=q) for p, q in zip(pitch, pan)]
    y = au.scale([heard_pitch(c) for c in clips], [au.midi(p) for p in anscombe.PITCH], anscombe.Y)
    x = au.scale([heard_pan(c) for c in clips], (-0.8, 0.8), anscombe.X, clamp=True)
    assert np.abs(y - df.y).max() < 0.05
    assert np.abs(x - df.x).max() < 0.05


def test_magnitude_is_loudness_whatever_the_depth(solo):
    """A step of one magnitude must be 10 dB for shallow and deep quakes alike."""
    df = pd.DataFrame([dict(magnitude=m, depth_km=d, east=180.0, sequence=s)
                       for s in (quakes.ELSEWHERE, quakes.HUALIEN) for d in (5, 50, 600) for m in (4.5, 5.5, 6.5)])
    enc = pd.DataFrame(quakes.encode(df))
    heard = np.array([heard_level(solo(**row)) for row in enc.to_dict("records")])
    assert np.abs(heard - (df.magnitude - 6.5) * 10).max() < 0.5


@pytest.mark.parametrize("voice", sorted(synth.VOICES))
def test_pitch_and_pan_do_not_change_loudness(solo, voice):
    levels = [heard_level(solo(pitch=p, pan=q, voice=voice)) for p in (45, 57, 69, 81) for q in (-0.9, 0, 0.9)]
    assert np.ptp(levels) < 0.5


def test_one_drop_per_millimetre():
    df = seattle.load()
    drops = seattle.drop_times(df, np.random.default_rng(0))
    year = np.digitize(drops, [df["at"][df.date.dt.year == y].iloc[0] for y in range(2012, 2016)]) + 2011
    heard = pd.Series(year).value_counts().sort_index()
    fell = df.precipitation.groupby(df.date.dt.year).sum()
    assert (np.abs(heard - fell) / fell).max() < 0.02


def test_barley_direction_of_change():
    wide = barley.load()
    rises = (wide.y1932 > wide.y1931).groupby(wide.site).sum()
    assert rises["Morris"] == 10
    assert rises.drop("Morris").sum() == 2


def test_hualien_bursts():
    """The takeaway: bursts about two days before the M6.4 and again after it."""
    h = quakes.load().query("sequence == 'Hualien, Taiwan'")
    main = h.loc[h.magnitude.idxmax()]
    assert main.magnitude == 6.4
    hours = (h.time - main.time) / pd.Timedelta(hours=1)
    assert len(h) == 20
    assert ((hours > -51) & (hours < -46)).sum() == 7
    assert ((hours > 0) & (hours < 8)).sum() == 8


def test_from_chart_follows_the_encodings():
    df = pd.DataFrame(dict(x=[0, 5, 10], y=[1, 2, 3], g=["a", "b", "a"], s=[1, 2, 3]))
    chart = alt.Chart(df).mark_point().encode(x="x", y="y", color="g", size="s")
    sound, onsets = au.from_chart(chart, seconds=4)
    p = sound.layers[0].params
    assert np.allclose(onsets, [0.5, 2.5, 4.5])
    assert (np.diff(p["pitch"]) > 0).all() and (np.diff(p["pan"]) > 0).all() and (np.diff(p["loudness"]) > 0).all()
    assert p["voice"].tolist() == ["mallet", "glass", "mallet"]


def test_from_chart_plays_facets_as_phrases():
    df = pd.DataFrame(dict(x=[0, 1, 0, 1], y=[1, 2, 2, 1], g=["a", "a", "b", "b"]))
    _, onsets = au.from_chart(alt.Chart(df).mark_point().encode(x="x", y="y", column="g:N"), seconds=2, gap=1)
    assert np.allclose(onsets, [0.5, 2.5, 3.5, 5.5])


def test_from_chart_refuses_what_it_cannot_translate():
    df = pd.DataFrame(dict(x=[0, 1], y=[1, 2]))
    with pytest.raises(ValueError, match="aggregated"):
        au.from_chart(alt.Chart(df).mark_bar().encode(x="x:Q", y="mean(y):Q"))
    with pytest.raises(ValueError, match="outside the domain"):
        au.scale([11], (0, 10), (0, 1))


@pytest.mark.parametrize("module", [anscombe, seattle, quakes, barley])
def test_marks_match_onsets_and_mix_is_clean(module):
    """Every mark on the chart has a sound, in the same order, and nothing clips."""
    import re

    import vl_convert as vlc

    scene = module.build()
    svg = vlc.vegalite_to_svg(scene.chart.to_dict())
    for mark, onsets in scene.reveals.items():
        groups = re.findall(rf'<g class="mark-\w+ role-mark {mark}\w*_marks"[^>]*>(.*?)</g>', svg, re.S)
        assert sum(len(re.findall(r"<(?:path|line)\b", g)) for g in groups) == len(onsets)
    mix = sum(scene.sound.stems().values())
    assert 0.02 < np.abs(mix).max() <= 0.9
    assert {n for n, _, _ in scene.layers} == {layer.name for layer in scene.sound.layers}


def test_anscombe_shape_survives_the_finished_mix():
    """Decode pitch from the final mix, with drone, ruler, room and neighbouring notes in the way."""
    df = anscombe.load()
    df = df[df.phrase < 3]  # dataset IV is a strummed cluster, not a melody
    mix = sum(anscombe.build().sound.stems().values()).sum(axis=1)
    size, n = int(0.16 * SR), 1 << 16
    f = np.fft.rfftfreq(n, 1 / SR)
    midi = 69 + 12 * np.log2(np.maximum(f, 1) / 440)
    band = (midi > 44) & (midi < 82)

    def spectrum(at):
        i = int(at * SR)
        return np.abs(np.fft.rfft(mix[i : i + size] * np.hanning(size), n))

    heard = []
    for at in df["at"]:
        new = spectrum(at + 0.01) - spectrum(at - 0.17)  # what this onset added
        heard.append(midi[band][new[band].argmax()])
    y = au.scale(heard, [au.midi(p) for p in anscombe.PITCH], anscombe.Y, clamp=True)
    error = np.abs(y - df.y)
    print(f"median error {error.median():.3f}, max {error.max():.3f} (y units)")
    assert error.median() < 0.1
    assert error.max() < 0.4
