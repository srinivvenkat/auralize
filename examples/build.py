"""Render the public-health scenes: python -m examples.build [output directory]"""

import sys
from pathlib import Path

import auralize as au

from . import flu, resurgence, vaccine, virginia


def render(modules, out, page, title):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scenes = [m.build() for m in modules]
    for scene in scenes:
        print(scene.save_audio(out / f"{scene.id}.wav"), f"{scene.sound.seconds:.1f} s")
    print(au.build_page(scenes, out / page, title=title))


if __name__ == "__main__":
    render([vaccine, resurgence, flu, virginia], *(sys.argv[1:] or ["dist"]), "auralize.html", "Auralize: hearing public health")
