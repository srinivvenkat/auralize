"""Render the public health scenes, one page per disease and a front page: python -m examples.build [output directory]"""

import base64
import html
import io
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import vl_convert as vlc
from PIL import Image

import auralize as au

from . import clusters, ebola, flu, flu_severity, flu_wave, india, kindergarten, resurgence, vaccine, variants, virginia

DISEASES = [
    ("Measles", "measles.html", [vaccine, resurgence, kindergarten, clusters]),
    ("Flu", "flu.html", [flu, flu_severity, flu_wave]),
    ("COVID-19", "covid.html", [india, variants, virginia]),
    ("Ebola", "ebola.html", [ebola.drc, ebola.west_africa, ebola.pace]),
]
NAV = [("Auralize", "index.html")] + [(name, page) for name, page, _ in DISEASES]


def render(modules, out, page, title, nav=()):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scenes = [m.build() for m in modules]
    for scene in scenes:
        scene.save_audio(out / f"{scene.id}.wav")
    au.build_page(scenes, out / page, title=title, nav=nav, icon="cover/logo.svg")
    return [card(s, page) for s in scenes]


def card(scene, page):
    """A link to a scene, with a small picture of its chart."""
    image = Image.open(io.BytesIO(vlc.vegalite_to_png(scene.chart.to_dict(), scale=1))).convert("RGB")
    image.thumbnail((560, 300), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=80)
    picture = base64.b64encode(buffer.getvalue()).decode()
    seconds = round(scene.sound.seconds)
    return (f'<li><a href="{page}#{scene.id}"><img src="data:image/webp;base64,{picture}" alt="" width="{image.width}" height="{image.height}">'
            f"<span>{html.escape(scene.title)}</span></a><small>{seconds} seconds</small></li>")


def _render(job):
    name, page, _ = DISEASES[job[0]]
    return render(DISEASES[job[0]][2], job[1], page, f"Auralize: {name}", NAV)


def main(out="dist"):
    with ProcessPoolExecutor(max_workers=2) as pool:
        cards = list(pool.map(_render, [(i, out) for i in range(len(DISEASES))]))
    groups = "".join(f'<section><h3><a href="{page}">{name}</a></h3><ul>{"".join(c)}</ul></section>'
                     for (name, page, _), c in zip(DISEASES, cards))
    front = (Path(__file__).parent / "front.html").read_text().replace("__SCENES__", groups)
    (Path(out) / "index.html").write_text(front)


if __name__ == "__main__":
    main(*sys.argv[1:])
