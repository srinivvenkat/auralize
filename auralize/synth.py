"""Offline stereo synthesis in NumPy.

Two rules keep the sound honest:

* Every note is normalised by its A-weighted level before the data-driven
  loudness is applied, so pitch, timbre and brightness do not leak into
  loudness.
* Nothing here compresses or limits. A master compressor would rewrite the
  loudness channel.
"""

import numpy as np
from scipy.signal import istft, oaconvolve, stft

SR = 44100


def hz(midi):
    return 440.0 * 2.0 ** ((np.asarray(midi, dtype=float) - 69) / 12)


# --- loudness -------------------------------------------------------------


def a_weight(freq):
    """A-weighting as a linear gain, limited to 14 dB of correction at the low end.

    The limit stops very low notes from being boosted until they swamp the mix.
    """
    f2 = np.maximum(np.asarray(freq, dtype=float), 1.0) ** 2
    ra = (12194**2 * f2**2) / (
        (f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194**2)
    )
    return np.maximum(ra * 10 ** (2.0 / 20), 10 ** (-14 / 20))


def level(x, window=0.1):
    """A-weighted RMS of the loudest `window` seconds of a mono signal."""
    n = len(x)
    w = np.fft.irfft(np.fft.rfft(x) * a_weight(np.fft.rfftfreq(n, 1 / SR)), n)
    k = min(n, int(window * SR))
    energy = np.concatenate([[0.0], np.cumsum(w * w)])
    return float(np.sqrt((energy[k:] - energy[:-k]).max() / k))


# --- struck and plucked voices ---------------------------------------------

# name: (partial ratios, partial gains, decay of each partial in s, noise, attack in s)
VOICES = {
    "mallet": ([1, 3.93, 9.2], [1, 0.22, 0.06], [0.55, 0.16, 0.05], 0.02, 0.003),
    "pluck": ([1, 2, 3, 4, 5, 6, 7], [1, 0.62, 0.45, 0.3, 0.2, 0.13, 0.09],
              [0.5, 0.36, 0.27, 0.2, 0.15, 0.12, 0.09], 0.03, 0.002),
    "glass": ([1, 2.0, 3.01, 5.43], [1, 0.12, 0.2, 0.07], [0.9, 0.6, 0.4, 0.16], 0.0, 0.012),
    "drum": ([1, 1.59, 2.14, 2.65, 3.5], [1, 0.6, 0.4, 0.28, 0.15],
             [0.32, 0.2, 0.15, 0.11, 0.08], 0.9, 0.003),
    "gong": ([1, 2.0, 2.76, 4.1, 5.4, 6.8], [1, 0.8, 0.65, 0.5, 0.38, 0.25],
             [1.3, 1.1, 0.9, 0.7, 0.5, 0.35], 0.12, 0.004),
    "tick": ([1, 2.7], [1, 0.3], [0.03, 0.015], 0.15, 0.001),
}


def note(voice, midi, seconds, bright, rng):
    """One note, normalised to an A-weighted level of 1.

    `seconds` stretches the decay (1 = as designed). `bright` in 0..1 closes a
    low-pass filter from open (1) to muffled (0).
    """
    ratios, gains, decays, noise, attack = VOICES[voice]
    f0 = float(hz(midi))
    n = int(SR * min(6.0, 6 * max(decays) * seconds + 0.05))
    t = np.arange(n) / SR
    x = np.zeros(n)
    for r, g, d in zip(ratios, gains, decays):
        if f0 * r < SR / 2.2:
            x += g * np.exp(-t / (d * seconds)) * np.sin(2 * np.pi * f0 * r * t)
    if noise:
        burst = rng.standard_normal(n) * np.exp(-t / (0.05 * seconds))
        x += noise * burst
    if bright < 1:
        cutoff = 250.0 * (32.0 ** bright)
        f = np.fft.rfftfreq(n, 1 / SR)
        x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / cutoff) ** 4), n)
    a = max(2, int(attack * SR))
    x[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    release = min(n, int(0.03 * SR))
    x[-release:] *= np.linspace(1, 0, release)
    return x / level(x)


def pan_gains(pan):
    """Constant-power pan law: moving a sound does not change its loudness."""
    angle = (np.asarray(pan, dtype=float) + 1) * np.pi / 4
    return np.cos(angle), np.sin(angle)


def place(out, x, at, pan, gain=1.0):
    """Mix a mono signal into a stereo buffer at `at` seconds."""
    i = int(np.round(at * SR))
    if i >= len(out):
        return
    x = x[: len(out) - i]
    left, right = pan_gains(pan)
    out[i : i + len(x), 0] += gain * left * x
    out[i : i + len(x), 1] += gain * right * x


# --- continuous voices -------------------------------------------------------


def _curve(at, values, n):
    return np.interp(np.arange(n) / SR, at, values)


def _fade(at, n, fade):
    t = np.arange(n) / SR
    return np.clip((t - at[0]) / fade, 0, 1) * np.clip((at[-1] - t) / fade, 0, 1)


def drone(n, at, midi, bright, fade=0.4):
    """A gliding pad. Brightness tilts its harmonics; level is held constant."""
    f = hz(_curve(at, midi, n))
    b = _curve(at, bright, n)
    tilt = 3.2 - 2.2 * b  # exponent of the harmonic roll-off
    out = np.zeros((n, 2))
    for detune, side in ((-0.04, 0), (0.0, None), (0.04, 1)):
        phase = 2 * np.pi * np.cumsum(f * 2 ** (detune / 12)) / SR
        x = np.zeros(n)
        weight = np.zeros(n)
        for h in range(1, 9):
            g = h**-tilt * np.where(f * h < 9000, 1.0, 0.0)
            x += g * np.sin(h * phase)
            weight += (g * a_weight(f * h)) ** 2
        x /= np.sqrt(weight / 2)
        if side is None:
            out += 0.45 * x[:, None]
        else:
            out[:, side] += 0.55 * x
    return out * _fade(at, n, fade)[:, None]


def taps(n, at, pan, rng, low=500.0, high=1400.0):
    """One short dry tap per entry in `at`. Every tap has the same level, so density is the data."""
    out = np.zeros((n, 2))
    t = np.arange(int(0.05 * SR)) / SR
    attack = np.linspace(0, 1, 24)
    freqs = low * (high / low) ** rng.random(len(at))
    for when, side, f in zip(at, pan, freqs):
        x = np.exp(-t / (0.003 + 5.0 / f)) * np.sin(2 * np.pi * f * t)
        x[:24] *= attack
        place(out, x / a_weight(f), when, side)
    return out


# A plucked guitar string: (gain, seconds to fade to a third) of each harmonic. The fundamental outlasts the rest,
# so when two strings beat against each other, the rate that is heard is the difference of their fundamentals.
STRING = [(1, 2.6), (0.34, 1.0), (0.3, 0.5), (0.24, 0.3), (0.2, 0.2), (0.14, 0.14), (0.1, 0.1), (0.08, 0.08)]


def plucks(n, at, hertz, hold, pan):
    """Guitar strings at exact frequencies, each stopped after `hold` seconds. All start in phase and equally strong.

    Two strings in the same place that differ by d Hz swell and fade d times a second.
    """
    out = np.zeros((n, 2))
    for when, f, length, side in zip(at, hertz, hold, pan):
        t = np.arange(int(length * SR)) / SR
        x = sum(g * np.exp(-t / d) * np.sin(2 * np.pi * f * h * t) for h, (g, d) in enumerate(STRING, start=1))
        x *= np.clip(t / 0.002, 0, 1) * np.clip((length - t) / 0.05, 0, 1)
        place(out, x, when, side)
    return out


# Sustained instruments: (gain of each harmonic, vibrato in semitones, breath noise). Vibrato and
# breath are the same at every value, so they identify the instrument and carry no data.
INSTRUMENTS = {
    "strings": ([1, 0.85, 0.7, 0.45, 0.42, 0.3, 0.26, 0.2, 0.16, 0.13, 0.1, 0.08], 0.14, 0.0),
    "clarinet": ([1, 0.04, 0.62, 0.06, 0.38, 0.07, 0.2, 0.06, 0.1], 0.0, 0.0),
    "brass": ([1, 0.95, 0.85, 0.75, 0.6, 0.45, 0.33, 0.24, 0.17, 0.12, 0.08], 0.0, 0.0),
    "flute": ([1, 0.28, 0.08, 0.02], 0.05, 0.05),
}


def glide(n, at, midi, strength, instrument, pan, rng, fade=0.12):
    """One sustained voice through (at, midi, strength) breakpoints. Strength is the only thing that moves its level."""
    gains, vibrato, breath = INSTRUMENTS[instrument]
    t = np.arange(n) / SR
    pitch = _curve(at, midi, n)
    f = hz(pitch + vibrato * np.sin(2 * np.pi * 5.3 * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    x, weight = np.zeros(n), np.zeros(n)
    for h, g in enumerate(gains, start=1):
        g = g * np.clip((10000 - f * h) / 1000, 0, 1)
        x += g * np.sin(h * phase)
        weight += (g * a_weight(f * h)) ** 2
    x /= np.sqrt(weight / 2)
    if breath:
        air = np.fft.rfft(rng.standard_normal(n))
        octaves = np.log2(np.maximum(np.fft.rfftfreq(n, 1 / SR), 1) / 1500)
        air = np.fft.irfft(air * np.exp(-0.5 * (octaves / 0.8) ** 2), n)
        x += breath * air / air.std()
    x *= _curve(at, strength, n)
    left, right = pan_gains(pan)
    return (x * _fade(at, n, fade))[:, None] * [left, right]


# --- places around a listener ------------------------------------------------
# player.html repeats strike(), bearings() and around() so that a listener can move. Keep them in step.

NEAR = 800.0  # km at which a sound has lost 6 dB


def strike(partials, attack, seconds):
    """A recipe that Python and the page render alike: [(Hz, gain, decay in s)], levelled to 1."""
    recipe = {"partials": [list(map(float, p)) for p in partials], "attack": attack, "seconds": seconds, "gain": 1.0}
    recipe["gain"] = 1 / level(_ring(recipe))
    return recipe


def struck(voice, midi):
    """The strike recipe of a voice in VOICES, without its noise."""
    ratios, gains, decays, _, attack = VOICES[voice]
    f0 = float(hz(midi))
    return strike([(f0 * r, g, d) for r, g, d in zip(ratios, gains, decays)], attack, 3 * max(decays))


def _ring(recipe):
    t = np.arange(int(recipe["seconds"] * SR)) / SR
    x = sum(g * np.exp(-t / d) * np.sin(2 * np.pi * f * t) for f, g, d in recipe["partials"])
    return x * recipe["gain"] * np.minimum(t / recipe["attack"], 1) * np.minimum((t[-1] - t) / 0.01, 1)


def bearings(lon, lat, listener):
    """Pan and gain of each place for a listener at one of them.

    Pan is the east-west part of the bearing, eased to the centre within a few
    hundred km. Gain falls with distance.
    """
    here, there, turn = np.radians(lat[listener]), np.radians(lat), np.radians(lon - lon[listener])
    east = np.sin(turn) * np.cos(there)
    north = np.cos(here) * np.sin(there) - np.sin(here) * np.cos(there) * np.cos(turn)
    away = np.hypot(east, north)
    km = 6371 * np.arctan2(away, np.sin(here) * np.sin(there) + np.cos(here) * np.cos(there) * np.cos(turn))
    pan = np.where(away > 1e-9, east / np.maximum(away, 1e-9), 0) * km / (km + 200)
    return pan, 1 / (1 + km / NEAR)


def around(n, at, source, strikes, lon, lat, listener, own):
    """Strikes at places. Gains are levelled over the piece, so every listener hears the same total loudness."""
    out = np.zeros((n, 2))
    pan, gain = bearings(lon, lat, listener)
    if own:
        at, source = at[source == listener], source[source == listener]
    else:
        gain = gain / np.sqrt((gain[source] ** 2).mean())
    rings = {k: _ring(strikes[k]) for k in set(source.tolist())}
    for when, k in zip(at, source):
        place(out, rings[k], when, pan[k], gain[k])
    return out


def wind(n, at, strength, rng, fade=0.5):
    """Filtered noise. Strength 0..1 raises both its level (24 dB) and its centre frequency."""
    size = 2048
    out = np.zeros((n, 2))
    for side in (0, 1):
        f, frames, z = stft(rng.standard_normal(n), SR, nperseg=size)
        s = np.interp(frames, at, strength)
        centre = 220.0 * 6.0**s
        octaves = np.log2(np.maximum(f, 1.0)[:, None] / centre[None, :])
        gain = np.exp(-0.5 * (octaves / 0.55) ** 2)
        gain /= np.sqrt(((gain * a_weight(f)[:, None]) ** 2).mean(axis=0))
        _, x = istft(z * gain * 10 ** ((s - 1) * 24 / 20), SR, nperseg=size)
        out[:, side] = np.pad(x, (0, max(0, n - len(x))))[:n]
    return out * _fade(at, n, fade)[:, None]


# --- room --------------------------------------------------------------------


def reverb(x, seconds, wet, rng):
    """Add a decorrelated stereo tail. Shared by all layers, so it carries no data."""
    if not wet:
        return x
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-6.9 * t / seconds)[:, None]
    spectrum = np.fft.rfft(ir, axis=0)
    f = np.fft.rfftfreq(n, 1 / SR)
    spectrum *= (1 / np.sqrt(1 + (f / 3500) ** 2) * (f / np.sqrt(f**2 + 180**2)))[:, None]
    ir = np.fft.irfft(spectrum, n, axis=0)
    ir /= np.sqrt((ir**2).sum(axis=0))
    pre = int(0.018 * SR)  # a short gap keeps the dry onset clear
    tail = np.stack([oaconvolve(x.mean(axis=1), ir[:, c])[: len(x)] for c in (0, 1)], axis=1)
    out = x.copy()
    out[pre:] += wet * tail[: len(x) - pre]
    return out
