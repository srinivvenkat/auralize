"""Render every example: python -m examples.build [output directory]"""

import sys
from pathlib import Path

import auralize as au

from . import anscombe, barley, quakes, seattle


def main(out="dist"):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scenes = [m.build() for m in (anscombe, seattle, quakes, barley)]
    for scene in scenes:
        print(scene.save_audio(out / f"{scene.id}.wav"), f"{scene.sound.seconds:.1f} s")
    print(au.build_page(scenes, out / "auralize.html", title="Auralize: hearing data"))


if __name__ == "__main__":
    main(*sys.argv[1:])
