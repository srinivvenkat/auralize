# auralize

Data-driven soundscapes from Altair charts, for presentations. See [DESIGN.md](DESIGN.md) for the design and its justification.

```sh
pip install -e ".[dev]"
python -m examples.build     # writes dist/auralize.html and one WAV per scene
python -m pytest             # decodes the data back out of the audio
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
| `examples/` | Anscombe, Seattle weather, earthquakes, barley |

Earthquake data is from the USGS via [vega-datasets](https://github.com/vega/vega-datasets), as is the world map. The other datasets load from the `vega_datasets` package.
