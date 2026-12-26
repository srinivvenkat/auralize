# Auralize

![Ten flu seasons drawn as curves made of dots](cover/auralize-cover.png)

Immersive sonification for public health data.

Data-driven soundscapes of epidemics, mobility and public health, from Altair charts, for presentations. **Listen: [measles, flu, COVID-19 and Ebola](https://srinivvenkat.github.io/auralize/), and [the teaching demos](https://srinivvenkat.github.io/auralize/demos.html).** See [DESIGN.md](DESIGN.md) for the design and its justification.

```sh
pip install -e ".[dev,examples]"
python -m examples.build     # writes one page per disease, a front page, and one WAV per scene to dist/
python -m demos.build        # writes dist/demos.html (Anscombe, barley)
python -m examples.art       # draws the logo and cover from the flu data
python -m examples.prepare_data  # refreshes the data, including weekly measles updates
python -m pytest             # decodes the data back out of the audio
```

GitHub Pages serves the copies at the top of this repository. To update them after a build:

```sh
cp dist/*.html .
```

Each disease page is self-contained and works offline. Link to a scene with its name, such as `flu.html#wave`. Space plays, arrow keys change scene, L hides the chart, W explains the mapping, F goes full screen.

```python
import altair as alt
import auralize as au

chart = alt.Chart(df).mark_point().encode(x="x", y="y", column="group:N")
sound, onsets = au.from_chart(chart)
sound.save("groups.wav")
```

| Path | Contents |
|---|---|
| `auralize/scales.py` | Data units to semitones, decibels and pan |
| `auralize/synth.py` | Voices, textures, loudness levelling, reverb |
| `auralize/soundscape.py` | Layers and rendering |
| `auralize/chart.py` | Default soundscape from an Altair chart |
| `auralize/page.py`, `player.html` | The presentation page |
| `examples/` | The scenes for measles, flu, COVID-19 and Ebola, and the front page |
| `demos/` | Anscombe's quartet and barley yields |

Data sources and their limits are listed in [DESIGN.md](DESIGN.md).

## License

[MIT](LICENSE) for the code, the designs and the cover art. The datasets in `examples/data/`, and the copies of them inside the built pages, keep the terms of their sources, which are [listed here](examples/data/README.md). One of them, WHO's West Africa Ebola data, is not for commercial use.
