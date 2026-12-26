"""Logo and cover art, both drawn from data: python -m examples.art

One dot is a share of flu tests positive, stacked into an epidemic curve. The
logo is the 2024-25 season, sounding at its peak. The cover is ten seasons in a
row, with the silent winter of 2020-21 in the middle. Lettering is Inter Bold,
stored as outlines so that the SVG files look the same everywhere.
"""

from pathlib import Path

import vl_convert as vlc
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

from . import flu
from .theme import AQUA, BLUE, ORANGE, SURFACE, TEXT

OUT = Path(__file__).parent.parent / "cover"
INTER = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
BIN = 3  # weeks per column of dots


def svg(width, height, body, radius=0):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">'
            f'<rect width="{width}" height="{height}" rx="{radius}" fill="{SURFACE}"/>{body}</svg>')


def dot(x, y, r, color):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{color}"/>'


def word(text, x, y, size):
    font = TTFont(INTER)
    glyphs, names, scale, out = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm, []
    for letter in text:
        pen = SVGPathPen(glyphs)
        glyph = glyphs[names[ord(letter)]]
        glyph.draw(pen)
        out.append(f'<path transform="translate({x:.1f} {y}) scale({scale:.4f} {-scale:.4f})" d="{pen.getCommands()}"/>')
        x += glyph.width * scale
    return f'<g fill="{TEXT}">{"".join(out)}</g>'


def columns(df, season):
    weekly = df[df.season == season].percent_positive.to_numpy()
    return weekly.reshape(-1, BIN).mean(axis=1)


def mark(df, size, base):
    """The logo: seven columns of dots, with the top one ringing."""
    values = columns(df, 2024)[2:9]
    tall, pitch = values.argmax(), size / 8.2
    left, body = size / 2 - 3 * pitch, []
    for i, v in enumerate(values):
        n = max(1, int(5 * v / values.max()))
        body += [dot(left + i * pitch, base - k * pitch, pitch * 0.38, ORANGE if i == tall and k == n - 1 else TEXT) for k in range(n)]
    x, y = left + tall * pitch, base - 4 * pitch
    for r in (0.95, 1.55):
        w = r * pitch * 0.77
        body.append(f'<path d="M{x - w:.1f} {y - w:.1f}A{r * pitch * 1.089:.1f} {r * pitch * 1.089:.1f} 0 0 1 {x + w:.1f} {y - w:.1f}" '
                    f'fill="none" stroke="{ORANGE}" stroke-width="{pitch * 0.2:.1f}" stroke-linecap="round"/>')
    return "".join(body)


def cover(df, name):
    pitch, base, body = 18.6, 830 if name else 940, []
    for i, season in enumerate(flu.SHOWN):
        color = ORANGE if season == 2025 else AQUA if season in (2020, 2021) else BLUE
        for k, value in enumerate(columns(df, season)):
            x = 177 + (i * (flu.WEEKS // BIN + 0.1) + k) * pitch
            body += [dot(x, base - j * pitch, 7.2, color) for j in range(max(1, round(value * 1.15)))]
    if name:
        body.append(word("Auralize", 160, 1180, 300))
    return svg(2400, 1350, "".join(body))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    df = flu.load()
    art = {"logo": svg(512, 512, mark(df, 480, 412), 112), "auralize-cover": cover(df, True), "auralize-cover-plain": cover(df, False),
           "auralize-cover-square": svg(1350, 1350, mark(df, 1200, 1070))}
    for name, picture in art.items():
        (OUT / f"{name}.svg").write_text(picture)
        (OUT / f"{name}.png").write_bytes(vlc.svg_to_png(picture, scale=2 if name == "logo" else 1))
        print(OUT / f"{name}.png")
