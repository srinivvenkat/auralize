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
from demos import anscombe, barley
from examples import clusters, ebola, flu, flu_severity, flu_wave, india, kindergarten, resurgence, vaccine, variants, virginia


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


@pytest.mark.parametrize("voice", sorted(synth.VOICES))
def test_only_the_loudness_channel_changes_loudness(solo, voice):
    levels = [heard_level(solo(pitch=p, pan=q, bright=b, voice=voice))
              for p in (45, 57, 69, 81) for q, b in ((-0.9, 1), (0, 0.5), (0.9, 0.2))]
    assert np.ptp(levels) < 0.5
    step = heard_level(solo(pitch=57, voice=voice, loudness=-10)) - heard_level(solo(pitch=57, voice=voice))
    assert abs(step + 10) < 0.5


def test_vaccine_taps_follow_the_reported_rate():
    df = vaccine.load()
    at, _ = vaccine.tap_times(df, np.random.default_rng(0))
    years = np.floor((at - vaccine.LEAD) / vaccine.YEAR).astype(int) + vaccine.YEARS[0]
    for first, last in ((1928, 1945), (1946, 1962), (1963, 1967), (1968, 2002)):
        taps = ((years >= first) & (years <= last)).sum() * vaccine.RATE_PER_TAP
        rate = df.rate[df.year.between(first, last)].sum()
        assert abs(taps - rate) < 51 * vaccine.RATE_PER_TAP  # at most one tap per state
    # The takeaway: within five years, the typical state is down by more than 95%.
    typical = df.groupby("year").rate.median()
    assert typical[1968] < 0.05 * typical.loc[1953:1962].mean()


def test_resurgence_is_one_tap_per_person():
    df = resurgence.load()
    at, side = resurgence.tap_times(df, np.random.default_rng(0))
    assert len(at) == len(side) == df.cases.sum()
    week = np.floor((at - resurgence.LEAD) / resurgence.WEEK + 1e-9).astype(int)
    expected = df.groupby((df.week - resurgence.START).dt.days // 7).cases.sum()
    assert pd.Series(week).value_counts().sort_index().tolist() == expected.tolist()
    steps = resurgence.growth(df, resurgence.places(df))
    assert all(s[-1][1] == 1 for s in steps)


def test_county_taps_are_ten_students_each():
    df = clusters.load()
    borders, middles = clusters.outlines()
    dots = clusters.students(df, borders, middles, np.random.default_rng(0))
    placed = df.dropna()
    for county, group in placed.groupby("county"):
        mine = dots[dots.county == county]
        assert abs(len(mine) * clusters.PER_TAP - group.unvaccinated.sum()) <= clusters.PER_TAP
        assert clusters.inside(mine[["east", "north"]].to_numpy(), borders[county]).all()
        # Scattering must not move the crowd: its middle stays within a mile and a half of the schools' middle.
        where = clusters.miles(group.longitude, group.latitude, middles[county])
        assert np.abs(mine[["east", "north"]].mean() - np.average(where, axis=0, weights=group.unvaccinated)).max() < 1.5
    assert df.unvaccinated.sum() - placed.unvaccinated.sum() == 3


def test_county_averages_sound_alike_and_taps_do_not():
    share = clusters.averages(clusters.load())
    assert share.round(3).to_dict() == {"Gaines": 0.851, "Spartanburg": 0.888}
    stems = clusters.build().sound.dry()
    pitch, energy = {}, {}
    for county, start in clusters.STARTS.items():
        pitch[county] = heard_pitch(stems["average"][int((start + 0.5) * SR) :])
        first = int((start + clusters.OPENING) * SR)
        energy[county] = (stems["unvaccinated students"][first : first + int(clusters.SWEEP * SR)] ** 2).sum()
    heard = au.scale(list(pitch.values()), [au.midi(p) for p in clusters.COVERAGE], (0, 1))
    assert np.abs(heard - share[list(pitch)]).max() < 0.01
    assert abs(pitch["Spartanburg"] - pitch["Gaines"]) < 1
    assert 8 < energy["Spartanburg"] / energy["Gaines"] < 16  # 12 times as many students


def test_guitar_strings_wobble_once_a_second_per_point():
    from scipy.signal import butter, sosfiltfilt

    df = kindergarten.load().set_index("state")
    assert (len(df), (df.short == 0).sum(), df.index[-1], kindergarten.national()) == (49, 10, "Idaho", 92.4)
    assert abs(np.average(df.coverage, weights=df.kindergartners) - 92.4) < 0.05
    assert df.code[["Idaho", "Iowa", "Wyoming", "District of Columbia"]].tolist() == ["ID", "IA", "WY", "DC"]
    mix = sum(kindergarten.build().sound.stems().values()).sum(axis=1)
    slot = kindergarten.ALONE + kindergarten.TOGETHER + kindergarten.REST
    for i, state in enumerate(kindergarten.EXAMPLES):
        first = int((kindergarten.LEAD + i * slot + kindergarten.ALONE + 0.15) * SR)
        x = mix[first : first + int(2.3 * SR)]
        level = np.sqrt(np.maximum(sosfiltfilt(butter(3, 45, fs=SR, output="sos"), x**2), 1e-12))
        level *= np.exp(np.arange(len(x)) / SR / synth.STRING[0][1])  # undo the natural fade
        if df.short[state] == 0:
            steady = level[SR // 2 : 2 * SR]
            assert steady.min() > 0.9 * steady.max()  # rings clean
            continue
        spectrum = np.abs(np.fft.rfft((level - level.mean()) * np.hanning(len(x)), 1 << 19))
        f = np.fft.rfftfreq(1 << 19, 1 / SR)
        spectrum[(f < 1) | (f > 30)] = 0
        assert abs(f[spectrum.argmax()] - df.short[state]) < 0.15


def test_flu_takeaway():
    df = flu.load()
    peak = df.loc[df.groupby("season").percent_positive.idxmax()].set_index("season")
    typical = flu.typical(df)
    assert list(peak.index) == list(flu.SHOWN)
    assert peak.percent_positive[2020] < 1
    assert set(peak.percent_positive.nlargest(2).index) == {2024, 2025}
    assert peak.epiweek[2022] == 202249 and peak.week[2022] < typical.idxmax() - 4
    assert peak.epiweek[2025] == 202552 and peak.percent_positive[2025] > typical.max()


def test_clinic_visits_and_admissions_tell_different_stories():
    df = flu_severity.load()
    assert (df.groupby("season").size() == flu_severity.WEEKS).all()
    peak = df.groupby("season")[["wili", "rate"]].max()
    assert peak.wili.between(6.7, 8.4).all()
    assert peak.rate[2024] > 2 * peak.rate[2022]


def test_the_wave_takes_a_different_route_each_winter():
    came = flu_wave.arrivals(flu_wave.load()).query("state != 'United States'").merge(
        flu_wave.places(), left_on="state", right_on="name")
    south = ["Alabama", "Georgia", "Mississippi", "Louisiana", "South Carolina"]
    first = came[came.season == 2022].nsmallest(5, "week").state
    assert set(first) <= {*south, "District Of Columbia", "Virginia"}
    g = {s: d for s, d in came.groupby("season")}
    print({s: (round(d.week.corr(d.lon), 2), round(d.week.corr(d.lat), 2), round(d.week.quantile(0.9) - d.week.quantile(0.1), 2)) for s, d in g.items()})
    assert g[2022].week.corr(g[2022].lat) > 0.4  # south first
    assert g[2024].week.corr(g[2024].lon) > 0.3  # west first
    spread = {s: d.week.quantile(0.9) - d.week.quantile(0.1) for s, d in g.items()}
    assert min(spread, key=spread.get) == 2025  # nearly everywhere at once


def test_wave_taps_follow_admission_rates():
    df = flu_wave.load().query("state != 'United States'")
    at, state = flu_wave.tap_times(df, np.random.default_rng(0))
    taps = pd.Series(state).value_counts() * flu_wave.RATE_PER_TAP
    total = df.groupby("state").rate.sum()
    assert (taps - total).abs().max() < flu_wave.RATE_PER_TAP * len(flu_wave.SEASONS)


def test_places_sound_from_their_own_direction():
    spots = flu_wave.places()
    row = {name: i for i, name in enumerate(spots.name)}
    pan, gain = synth.bearings(spots.lon.to_numpy(), spots.lat.to_numpy(), row["Virginia"])
    assert pan[row["Virginia"]] == 0 and gain[row["Virginia"]] == 1
    assert pan[row["California"]] < -0.5 and pan[row["Rhode Island"]] > 0.4
    assert gain[row["Maryland"]] > gain[row["Maine"]] > gain[row["Hawaii"]]
    from_maine, _ = synth.bearings(spots.lon.to_numpy(), spots.lat.to_numpy(), row["Maine"])
    assert from_maine[row["Virginia"]] < 0  # move, and Virginia is on the other side


def test_ebola_taps_are_people():
    rng = np.random.default_rng(0)
    for scene, unit in ((ebola.drc, 1), (ebola.west_africa, ebola.west_africa.PEOPLE_PER_TAP)):
        df = scene.load()
        for place in scene.PLACES:
            count = ebola.counts(df[place], unit)
            assert (count >= 0).all() and count.sum() == df[place].iloc[-1] // unit
            assert len(ebola.tap_times(np.arange(len(df)), count, 1, rng)) == count.sum()


def check_tone(name, stem, at, pitch):
    """Pitch read from a rendered tone must match the data, and its loudness must not drift as it climbs."""
    # 0.38 s spans two vibrato cycles; the glide inside it is close to straight
    clips = [stem[int((t - 0.19) * SR) : int((t + 0.19) * SR)] for t in at]
    heard = []
    for clip, truth in zip(clips, pitch):
        s = np.abs(np.fft.rfft(clip.sum(axis=1) * np.hanning(len(clip)), 1 << 17))
        midi = 69 + 12 * np.log2(np.maximum(np.fft.rfftfreq(1 << 17, 1 / SR), 1) / 440)
        near = np.abs(midi - truth) < 4
        heard.append((midi[near] * s[near] ** 2).sum() / (s[near] ** 2).sum())
    error = np.abs(np.array(heard) - pitch)
    levels = [heard_level(c) for c in clips]
    print(name, "semitones off: median", np.median(error).round(3), "max", error.max().round(2), "level range dB", np.ptp(levels).round(2))
    assert np.median(error) < 0.15 and np.ptp(levels) < 1.5


def test_pace_tones_follow_the_cases():
    df, stems = ebola.pace.load(), ebola.pace.build().sound.dry()
    for k, (name, _, _, _) in ebola.pace.EPIDEMICS.items():
        g = df[df.epidemic == k].iloc[1:-1]
        check_tone(name, stems[name], ebola.LEAD + g.week.to_numpy() * ebola.pace.STEP, ebola.pace.pitch(g.cases))


def test_severity_tones_follow_visits_and_admissions():
    sound = flu_severity.build().sound
    stems = sound.dry()
    for layer in sound.layers[:2]:
        at, pitch = layer.params["at"][:, 1:-1].ravel(), layer.params["pitch"][:, 1:-1].ravel()
        check_tone(layer.name, stems[layer.name], at, pitch)


def test_india_keeps_cases_and_deaths_in_their_own_ears():
    df, rng = india.load(), np.random.default_rng(0)
    for field, unit in (("cases", india.CASES_PER_TAP), ("deaths", india.DEATHS_PER_TAP)):
        assert len(india.tap_times(df, field, unit, rng)) == int(df[field].sum() // unit)
    stems = india.build().sound.stems()
    assert np.abs(stems["cases"][:, 1]).max() < 1e-6 and np.abs(stems["deaths"][:, 0]).max() < 1e-6
    low, peak = india.trough(df), df.loc[df.cases.idxmax()]
    assert low.date.strftime("%Y-%m") == "2021-02" and peak.date.strftime("%Y-%m") == "2021-05"
    assert peak.cases > 30 * low.cases
    late = df.loc[df.deaths.idxmax()]
    assert 12 <= (late.date - peak.date).days <= 16 and 4100 < late.deaths < 4250


def test_variant_loudness_is_its_share():
    df, stems = variants.load(), variants.build().sound.dry()
    assert np.allclose(df.sum(axis=1), 1, atol=0.002)
    at = variants.when(df.index, df.index[0]).to_numpy()
    for group in variants.GROUPS:
        level = {}
        for i in range(3, len(df) - 3):
            if df[group].iloc[i - 1 : i + 2].min() > 0.05:
                a = int(at[i] * SR)
                level[i] = heard_level(stems[group][a - 2205 : a + 2205]) - 10 * np.log10(df[group].iloc[i])
        assert np.ptp(list(level.values())) < 2  # dB, over a 13 dB range of shares
    assert variants.takeover_weeks(df, "BA.1 and BA.2") < 3.5 < 6 < variants.takeover_weeks(df, "Delta")
    since = df.loc["2022-01-15":, ["BA.1 and BA.2", "BA.5", "XBB", "JN.1", "XFG"]].sum(axis=1)
    assert since.min() > 0.85


@pytest.mark.parametrize("lineage, group", [
    ("AY.3", "Delta"), ("BQ.1.1", "BA.5"), ("EG.5", "XBB"), ("KP.3.1.1", "JN.1"), ("XEC", "JN.1"), ("XFG.1.1", "XFG"), ("P.1", "Others"), ("B.1.2", "Early lineages")])
def test_lineages_are_grouped_by_ancestry(lineage, group):
    from examples.prepare_data import variant_group

    alias = {"AY": "B.1.617.2", "BQ": "B.1.1.529.5.3.1.1.1.1", "EG": "XBB.1.9.2", "KP": "B.1.1.529.2.86.1.1.11.1", "P": "B.1.1.28",
             "XBB": ["BJ.1", "BM.1.1.1"], "XEC": ["KS.1.1", "KP.3.3"], "KS": "B.1.1.529.2.86.1.1.13.1", "XFG": ["LF.7", "LP.8.1.2"]}
    assert variant_group(lineage, alias) == group


def test_ebola_takeaways():
    new = ebola.drc.weekly(ebola.drc.load())
    late = new.iloc[-4:]
    assert (late["Nord-Kivu"] > late["Ituri"]).all()
    assert late["Ituri"].mean() < 0.5 * new["Ituri"].iloc[9:14].mean()
    west = ebola.west_africa.load().set_index("week_ending")
    assert west.iloc[-1].drop("Guinea").min() > west.Guinea.iloc[-1] > 3700
    new = west.diff().loc["2014-12-01":"2014-12-31"].sum()
    assert new.idxmax() == "Sierra Leone"
    df = ebola.pace.load()
    crossed = ebola.pace.crossings(df)
    assert set(crossed) == {"drc_2026", "west_africa"}
    assert 22 < crossed["drc_2026"] < 23 and 34 < crossed["west_africa"] < 35
    assert df[df.epidemic == "kivu_2018"].cases.max() < 3000


def test_virginia_level_returns_but_the_weekend_does_not():
    df = virginia.load()
    last = df[df.date >= "2021-03-18"]  # the final 30 days
    assert len(last) == 30 and last.date.max() == pd.Timestamp("2021-04-16")
    weekend = last.day == "Weekend"
    april_2020 = df.home[df.date.between("2020-04-01", "2020-04-30")].mean()
    usual = virginia.normal(df)
    returned = 1 - (last.home[~weekend].mean() - usual) / (april_2020 - usual)
    print("share of the rise undone", returned, "weekend gap", last.home[weekend].mean() - last.home[~weekend].mean())
    assert returned > 0.85
    assert last.home[weekend].mean() - last.home[~weekend].mean() < 0.02
    gap = {}
    for month, g in df[df.date < "2020-07-01"].groupby(df.date.dt.month):
        gap[month] = g.home[g.day == "Weekend"].mean() - g.home[g.day == "Weekday"].mean()
    assert gap[1] > 0.05 and gap[2] > 0.035
    assert abs(gap[5]) < 0.01 and abs(gap[6]) < 0.01
    fortnight = df.home[df.date.between("2020-03-16", "2020-03-29")].mean()
    assert fortnight > virginia.normal(df) + 0.08  # the rise came before the order


def test_barley_direction_of_change():
    wide = barley.load()
    rises = (wide.y1932 > wide.y1931).groupby(wide.site).sum()
    assert rises["Morris"] == 10
    assert rises.drop("Morris").sum() == 2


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


@pytest.mark.parametrize("module", [
    anscombe, barley, clusters, flu, flu_severity, flu_wave, india, kindergarten, resurgence, vaccine, variants, virginia, ebola.drc, ebola.west_africa, ebola.pace])
def test_marks_match_onsets_and_mix_is_clean(module):
    """Every mark on the chart has a sound, in the same order, and nothing clips."""
    import re

    import vl_convert as vlc

    scene = module.build()
    svg = vlc.vegalite_to_svg(scene.chart.to_dict())
    for mark, onsets in {**scene.reveals, **scene.growth}.items():
        groups = re.findall(rf'<g class="mark-\w+ role-mark {mark}\w*_marks"[^>]*>(.*?)</g>', svg, re.S)
        assert sum(len(re.findall(r"<(?:path|line)\b", g)) for g in groups) == len(onsets)
    mix = sum(scene.sound.stems().values())
    assert 0.02 < np.abs(mix).max() <= 0.9
    assert {n for n, _, _ in scene.layers} == {layer.name for layer in scene.sound.layers}


def decode(mix, onsets, domain):
    """Pitch of each onset in a finished mix, read back into data units."""
    mix = mix.sum(axis=1)
    size, n = int(min(0.16, np.diff(onsets).min() * 0.97) * SR), 1 << 16
    f = np.fft.rfftfreq(n, 1 / SR)
    midi = 69 + 12 * np.log2(np.maximum(f, 1) / 440)
    band = (midi > 44) & (midi < 82)

    def spectrum(at):
        i = int(at * SR)
        return np.abs(np.fft.rfft(mix[i : i + size] * np.hanning(size), n))

    heard = []
    for at in onsets:
        # Discount what was already ringing, but only by half: a repeated note must not cancel itself.
        new = spectrum(at + 0.01) - 0.5 * spectrum(at - 0.01 - size / SR)
        heard.append(midi[band][new[band].argmax()])
    return au.scale(heard, [au.midi("A2"), au.midi("A5")], domain, clamp=True)


def test_anscombe_shape_survives_the_finished_mix():
    """Drone, ruler, room and neighbouring notes are all in the way."""
    df = anscombe.load()
    df = df[df.phrase < 3]  # dataset IV is a strummed cluster, not a melody
    y = decode(sum(anscombe.build().sound.stems().values()), df["at"], anscombe.Y)
    error = np.abs(y - df.y)
    print("anscombe median", error.median(), "max", error.max())
    assert error.median() < 0.1 and error.max() < 0.4


@pytest.mark.parametrize("module, name, domain, tolerance", [
    (flu, "this season", flu.PERCENT, 1.0), (virginia, "staying home", virginia.HOME, 0.01)])
def test_epidemic_curves_survive_the_finished_mix(module, name, domain, tolerance):
    """At four notes a second, most weeks or days must still decode, and the curve must correlate."""
    sound = module.build().sound
    p = next(layer.params for layer in sound.layers if layer.name == name)
    truth = au.scale(p["pitch"], [au.midi("A2"), au.midi("A5")], domain)
    heard = decode(sum(sound.stems().values()), p["at"], domain)
    error = np.abs(heard - truth)
    print(name, "median", np.median(error), "p90", np.quantile(error, 0.9), "misses", (error > 0.03 * (domain[1] - domain[0])).sum(), "of", len(error), "r", np.corrcoef(heard, truth)[0, 1])
    assert np.median(error) < tolerance
    assert np.corrcoef(heard, truth)[0, 1] > 0.9
