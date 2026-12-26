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

    @cached_property
    def stems(self):
        """Rendered once, then shared by the audio file and the page."""
        return self.sound.stems()

    def save_audio(self, path):
        sf.write(path, sum(self.stems.values()), SR)
        return path


def _mp3(x):
    buffer = io.BytesIO()
    sf.write(buffer, x, SR, format="MP3", bitrate_mode="VARIABLE", compression_level=0.45)
    return base64.b64encode(buffer.getvalue()).decode()


def _payload(scene):
    stems = scene.stems
    described = {name for name, _, _ in scene.layers}
    if described != set(stems):
        raise ValueError(f"{scene.id}: layers described {described} but rendered {set(stems)}")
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
        "layers": [{"name": n, "meaning": m, "why": w, "audio": _mp3(stems[n])}
                   for n, m, w in scene.layers],
        "keys": [{"label": label, "audio": _mp3(sum(clip.stems().values()))}
                 for label, clip in scene.keys],
    }


def build_page(scenes, path, title="Auralize"):
    template = (Path(__file__).parent / "player.html").read_text()
    data = json.dumps([_payload(s) for s in scenes]).replace("</", "<\\/")
    path = Path(path)
    path.write_text(template.replace("__TITLE__", title).replace("__SCENES__", data))
    return path
