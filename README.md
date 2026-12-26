# auralize

Data-driven soundscapes of epidemics, mobility and public health, from Altair charts, for presentations. **Listen: [the public health scenes](https://srinivvenkat.github.io/auralize/) and [the teaching demos](https://srinivvenkat.github.io/auralize/demos.html).** See [DESIGN.md](DESIGN.md) for the design and its justification.

```sh
pip install -e ".[dev]"
python -m examples.build     # writes dist/auralize.html and one WAV per scene
python -m demos.build        # writes dist/demos.html (Anscombe, barley)
python -m examples.prepare_data  # refreshes the data, including weekly measles updates
python -m pytest             # decodes the data back out of the audio
```

GitHub Pages serves the copies at the top of this repository. To update them after a build:

```sh
cp dist/auralize.html index.html && cp dist/demos.html demos.html
```

`dist/auralize.html` is self-contained and works offline. Space plays, arrow keys change scene, L hides the chart, W explains the mapping, F goes full screen.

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
| `examples/` | Measles vaccine, measles resurgence, flu seasons, Virginia mobility |
| `demos/` | Anscombe's quartet and barley yields |

Data sources and their limits are listed in [DESIGN.md](DESIGN.md).
