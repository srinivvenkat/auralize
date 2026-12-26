"""A soundscape is a set of named layers on one clock.

Layers play one of three roles, after Schafer's soundscape vocabulary:

* bed       what the scene is about, sensed rather than followed (keynote)
* figure    the observations, meant to be followed (signal)
* landmark  the axes, spoken in sound (soundmark)
"""

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from . import synth
from .synth import SR

ROLES = ("bed", "figure", "landmark")


@dataclass
class Layer:
    name: str
    role: str
    kind: str
    params: dict
    db: float


@dataclass
class Soundscape:
    """Collects layers, then renders them to stereo stems that sum to the mix."""

    seconds: float
    room: float = 1.6  # reverb time in seconds
    wet: float = 0.22
    seed: int = 7
    target_db: float = -29.0  # A-weighted level of the loudest 3 s, matched across scenes
    ceiling_db: float = -1.0  # peak limit; wins over the target
    layers: list = field(default_factory=list)
    gain: float = field(default=None, init=False)  # master gain, known once rendered

    def _add(self, name, role, kind, db, **params):
        if role not in ROLES:
            raise ValueError(f"role must be one of {ROLES}")
        if any(layer.name == name for layer in self.layers):
            raise ValueError(f"layer {name!r} already exists")
        self.layers.append(Layer(name, role, kind, params, db))
        return self

    def notes(self, name, at, pitch, voice="mallet", loudness=0.0, pan=0.0, bright=1.0,
              length=1.0, role="figure", db=0.0):
        """One note per observation. Every channel takes a scalar or an array."""
        at = np.asarray(at, dtype=float)
        columns = np.broadcast_arrays(at, pitch, voice, loudness, pan, bright, length)
        keys = ("at", "pitch", "voice", "loudness", "pan", "bright", "length")
        return self._add(name, role, "notes", db, **{k: np.atleast_1d(c) for k, c in zip(keys, columns)})

    def drone(self, name, at, pitch, bright=0.3, role="bed", db=-14.0):
        """A continuous pad through (at, pitch, bright) breakpoints.

        Pass 2-D arrays, one row per segment, for a pad that stops and restarts.
        """
        columns = np.broadcast_arrays(*(np.asarray(a, dtype=float) for a in (at, pitch, bright)))
        at, pitch, bright = (np.atleast_2d(c) for c in columns)
        return self._add(name, role, "drone", db, at=at, pitch=pitch, bright=bright)

    def glide(self, name, at, pitch, instrument, pan=0.0, strength=1.0, role="figure", db=0.0):
        """One sustained instrument through (at, pitch, strength) breakpoints. See synth.INSTRUMENTS.

        Strength is an amplitude from 0 to 1. Pass 2-D arrays, one row per
        segment, for a tone that stops and restarts.
        """
        columns = np.broadcast_arrays(*(np.asarray(a, dtype=float) for a in (at, pitch, strength)))
        at, pitch, strength = (np.atleast_2d(c) for c in columns)
        return self._add(name, role, "glide", db, at=at, pitch=pitch, strength=strength, instrument=instrument, pan=pan)

    def taps(self, name, at, pan=0.0, low=500.0, high=1400.0, role="figure", db=-6.0):
        """One tap per entry in `at`: a unit chart in sound. Each tap's pitch is random between low and high Hz."""
        at, pan = np.broadcast_arrays(np.asarray(at, dtype=float), pan)
        return self._add(name, role, "taps", db, at=np.atleast_1d(at), pan=np.atleast_1d(pan),
                         low=low, high=high)

    def plucks(self, name, at, hertz, hold=1.0, pan=0.0, role="figure", db=0.0):
        """Plucked strings at exact frequencies in Hz, for hearing small differences.

        Put two layers at the same times and places: strings d Hz apart beat d
        times a second, and equal strings ring as one.
        """
        at, hertz, hold, pan = (np.atleast_1d(c) for c in np.broadcast_arrays(*(np.asarray(a, dtype=float) for a in (at, hertz, hold, pan))))
        return self._add(name, role, "plucks", db, at=at, hertz=hertz, hold=hold, pan=pan)

    def wind(self, name, at, strength, role="bed", db=-12.0):
        """Wind noise whose strength (0..1) follows the data."""
        return self._add(name, role, "wind", db, at=np.asarray(at, dtype=float),
                         strength=np.asarray(strength, dtype=float))

    def around(self, name, at, source, strikes, places, listener, own=False, role="figure", db=0.0):
        """Sounds at fixed places, heard by a listener who stands at one of them.

        source    index into `places` for each onset in `at`
        strikes   one synth.strike recipe per place
        places    data frame with name, lon and lat
        own       play only the sounds of the listener's own place
        The web page can render this layer again when the listener moves.
        """
        return self._add(name, role, "around", db, at=np.asarray(at, dtype=float), source=np.asarray(source, dtype=int),
                         strikes=strikes, lon=places.lon.to_numpy(), lat=places.lat.to_numpy(),
                         listener=places.name.tolist().index(listener), own=own)

    def ticks(self, name, at, pitch="C6", pan=0.0, db=-16.0):
        """Quiet clicks that act as axis ticks."""
        from .scales import midi

        return self.notes(name, at, midi(pitch), voice="tick", pan=pan, role="landmark", db=db)

    # --- rendering ---------------------------------------------------------

    def _render_layer(self, layer, n, index):
        rng = np.random.default_rng([self.seed, index])
        p = layer.params
        if layer.kind == "notes":
            out = np.zeros((n, 2))
            for at, pitch, voice, loudness, pan, bright, length in zip(
                p["at"], p["pitch"], p["voice"], p["loudness"], p["pan"], p["bright"], p["length"]
            ):
                x = synth.note(str(voice), pitch, length, bright, rng)
                synth.place(out, x, at, pan, 10 ** (loudness / 20))
        elif layer.kind == "drone":
            out = np.zeros((n, 2))
            for at, pitch, bright in zip(p["at"], p["pitch"], p["bright"]):
                first = max(0, int(at[0] * SR))
                size = min(n, int(at[-1] * SR) + 1) - first
                out[first : first + size] += synth.drone(size, at - first / SR, pitch, bright)
        elif layer.kind == "taps":
            out = synth.taps(n, p["at"], p["pan"], rng, p["low"], p["high"])
        elif layer.kind == "plucks":
            out = synth.plucks(n, **p)
        elif layer.kind == "glide":
            out = np.zeros((n, 2))
            for at, pitch, strength in zip(p["at"], p["pitch"], p["strength"]):
                first = max(0, int(at[0] * SR))
                size = min(n, int(at[-1] * SR) + 1) - first
                out[first : first + size] += synth.glide(size, at - first / SR, pitch, strength, p["instrument"], p["pan"], rng)
        elif layer.kind == "around":
            out = synth.around(n, **p)
        else:
            out = synth.wind(n, p["at"], p["strength"], rng)
        return out * 10 ** (layer.db / 20)

    def dry(self):
        """Stems before reverb and master gain. Used to check what was encoded."""
        n = int(self.seconds * SR)
        return {layer.name: self._render_layer(layer, n, i) for i, layer in enumerate(self.layers)}

    def stems(self):
        """Finished stems. One gain is applied to all, so their balance is preserved."""
        wet = {}
        for name, x in self.dry().items():
            wet[name] = synth.reverb(x, self.room, self.wet, np.random.default_rng(self.seed))
        mix = sum(wet.values())
        loud = max(synth.level(mix[:, 0], 3.0), synth.level(mix[:, 1], 3.0))
        if not loud:
            raise ValueError("the soundscape is silent")
        gain = min(10 ** (self.target_db / 20) / loud,
                   10 ** (self.ceiling_db / 20) / np.abs(mix).max())
        self.gain = gain
        return {name: (x * gain).astype(np.float32) for name, x in wet.items()}

    def save(self, path):
        """Write the full mix (WAV, FLAC or MP3, by extension)."""
        path = Path(path)
        sf.write(path, sum(self.stems().values()), SR)
        return path
