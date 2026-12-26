"""Bundle scenes into one self-contained HTML presentation.

Charts are Altair charts rendered to SVG; audio is the pre-rendered stems. The
page only plays the audio and moves the picture along with it, so what the
audience hears is exactly what was rendered and checked in Python.
"""

import base64
import io
import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import altair as alt
import numpy as np
import soundfile as sf
import vl_convert as vlc

from .soundscape import Soundscape
from .synth import SR


@dataclass
class Scene:
    """One slide: a chart, its soundscape, and how the two move together.

    curtains  [(panel index, start s, end s)] wipes a panel open left to right
    reveals   {mark name: onset per datum in s} shows and pulses marks as they sound
    growth    {mark name: [[(s, share)] per datum]} grows marks to their full area
    readout   [(s, text)] label for the current position
    layers    [(layer name, what it means, why it sounds that way)]
    keys      [(label, Soundscape)] short clips that act as the legend
    listener  {"place": name, "shapes": mark name of the map, "places": [{name, shape, lon, lat, rings}]}
              lets people move; layers made with Soundscape.around follow them
    """

    id: str
    title: str
    cue: str  # what to listen for, shown until the piece ends
    takeaway: str
    chart: alt.TopLevelMixin
    sound: Soundscape
    curtains: list = field(default_factory=list)
    reveals: dict = field(default_factory=dict)
    growth: dict = field(default_factory=dict)
    readout: list = field(default_factory=list)
    layers: list = field(default_factory=list)
    keys: list = field(default_factory=list)
    credit: str = ""
    listener: dict = None

    @cached_property
    def stems(self):
        """Rendered once, then shared by the audio file and the page."""
        return self.sound.stems()

    def save_audio(self, path):
        sf.write(path, sum(self.stems.values()), SR)
        return path


def _trimmed(x, floor=1e-4):
    """Cut the silence (below -80 dBFS) around a layer. Decoded audio is large, and phones have to hold every layer."""
    loud = np.flatnonzero(np.abs(x).max(axis=1) > floor)
    first, last = loud[0] // SR * SR, loud[-1] + 1  # start on a whole second
    return {"audio": _mp3(x[first:last]), "from": int(first // SR)}


def _mp3(x):
    buffer = io.BytesIO()
    sf.write(buffer, x, SR, format="MP3", bitrate_mode="VARIABLE", compression_level=0.45)
    return base64.b64encode(buffer.getvalue()).decode()


def _audio(layer, stem, gain):
    """Recorded sound, or the recipe for a layer that the page renders around the listener."""
    if layer.kind != "around":
        return _trimmed(stem)
    p = layer.params
    used = sorted(set(p["source"].tolist()))
    return {"around": {
        "at": np.round(p["at"] * SR).astype(int).tolist(), "source": p["source"].tolist(), "own": p["own"],
        "strikes": {k: p["strikes"][k] for k in used}, "lon": p["lon"].tolist(), "lat": p["lat"].tolist(),
        "gain": float(gain * 10 ** (layer.db / 20)),
    }}


def _key(label, clip):
    stems = clip.stems()
    if [layer.kind for layer in clip.layers] == ["around"]:
        return {"label": label, "seconds": clip.seconds, **_audio(clip.layers[0], None, clip.gain)}
    return {"label": label, "audio": _mp3(sum(stems.values()))}


def _payload(scene):
    stems = scene.stems
    described = {name for name, _, _ in scene.layers}
    if described != set(stems):
        raise ValueError(f"{scene.id}: layers described {described} but rendered {set(stems)}")
    if scene.sound.wet and any(layer.kind == "around" for layer in scene.sound.layers):
        raise ValueError(f"{scene.id}: the page renders around layers without a room, so set wet=0")
    by_name = {layer.name: layer for layer in scene.sound.layers}
    return {
        "id": scene.id,
        "title": scene.title,
        "cue": scene.cue,
        "takeaway": scene.takeaway,
        "credit": scene.credit,
        "seconds": scene.sound.seconds,
        "svg": vlc.vegalite_to_svg(scene.chart.to_dict()),
        "curtains": scene.curtains,
        "reveals": [{"mark": k, "at": [round(float(t), 3) for t in v]}
                    for k, v in scene.reveals.items()],
        "growth": [{"mark": k, "steps": v} for k, v in scene.growth.items()],
        "readout": scene.readout,
        "layers": [{"name": n, "meaning": m, "why": w, **_audio(by_name[n], stems[n], scene.sound.gain)}
                   for n, m, w in scene.layers],
        "keys": [_key(label, clip) for label, clip in scene.keys],
        "listener": scene.listener,
    }


def build_page(scenes, path, title="Auralize", nav=(), icon=""):
    """nav is [(label, href)]; the link to this page itself is shown as current. icon is an image URL."""
    template = (Path(__file__).parent / "player.html").read_text()
    data = json.dumps([_payload(s) for s in scenes]).replace("</", "<\\/")
    path = Path(path)
    links = "".join(f'<a href="{href}"{" aria-current=page" if href == path.name else ""}>{label}</a>' for label, href in nav)
    path.write_text(template.replace("__TITLE__", title).replace("__NAV__", links).replace("__ICON__", icon and f'<link rel="icon" href="{icon}">').replace("__SCENES__", data))
    return path
