"""Render the teaching demos: python -m demos.build [output directory]"""

import sys

from examples.build import render

from . import anscombe, barley

if __name__ == "__main__":
    render([anscombe, barley], *(sys.argv[1:] or ["dist"]), "demos.html", "Auralize: demos")
