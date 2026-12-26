# Auralize: design

Auralize turns an Altair chart into a short stereo soundscape that a speaker can play in a talk. This document sets out the design and the reason for each choice. Four worked examples implement it.

## The design in brief

1. **A soundscape has three roles.** The *bed* is what the scene is about, the *figure* is the observations, and the *landmarks* are the axes.
2. **The chart decides the default mapping.** Position along x becomes time and pan, y becomes pitch, colour becomes voice, size becomes loudness, and small multiples become phrases.
3. **Every sound that varies either carries data or is declared as decoration.** Nothing varies just to be interesting.
4. **Channels are kept independent.** Pitch, pan and brightness are corrected so that they do not change loudness.
5. **The audio is rendered once, in Python, and tested.** The slide plays that recording, and its clock moves the chart.

## What we learned from the first version

The ChatGPT prototype had good instincts: Anscombe's quartet, one stable set of rules, and highlighting in time with the notes. These are the problems the restart fixes.

| First version | Consequence | Now |
|---|---|---|
| Notes play in file order (x = 10, 8, 13, 9…) | The shapes cannot be heard. A straight line sounds like a random tune | Notes play in x order, so a line rises and a curve arches |
| x is not mapped to anything | Dataset IV (ten points at x = 8, one at 19) sounds like eleven evenly spaced notes | x is time and pan: a cluster, a long silence, one far note |
| Each dataset has its own waveform | The biggest audible difference between datasets is not in the data | One voice throughout |
| The outlier is made louder by a special case in the code | The sound asserts a conclusion instead of showing it | The outlier stands out through its position |
| The highlight and the notes use different clocks | They drift up to 0.25 s apart in each phrase | One audio clock drives both |
| Pausing leaves old notes scheduled | Pressing play again layers a second copy over the first | Pausing stops the audio, and play resumes from the same place |
| Dataset III is labelled "trend with variation" | It is a near-perfect line with one outlier. The landscape brief repeats the error | Described correctly |

## Where it sits among existing tools

The landscape brief is right that sonification is established and that presentation is the opening. Highcharts Sonification Studio, TwoTone, DataSonifyer, Chart2Music and Umwelt all exist. Umwelt [1] is aimed mainly at blind and low-vision authors and analysts.

The brief leaves out the closest relative: **Erie** [2], a declarative grammar for sonification from 2024 with channels for pitch, pan, loudness, timbre and more. Its authors describe it as a low-level toolkit, played through the browser's audio, with no standard way to capture the sound to a file. **STRAUSS** [3], which the brief does list, is a Python sonification package.

Auralize should not compete on breadth of grammar. It differs in three ways:

- It starts from an Altair chart you already have.
- It composes layered scenes instead of single tone sequences.
- It outputs something you can put in a talk, with tests showing that the data survived.

## Structure: bed, figure, landmark

Schafer's soundscape vocabulary separates *keynote* sounds that sit in the background, *signals* that are listened to, and *soundmarks* that identify a place [4]. I use it as a design analogy:

| Role | Job | Visual equivalent | Level |
|---|---|---|---|
| Bed | Context you sense | Area fill, reference line | About 9 to 15 dB below the figure |
| Figure | Observations you follow | Marks | Reference level |
| Landmark | Position in time | Axis ticks, gridlines | About 12 to 15 dB below the figure |

This is what separates a soundscape from a string of beeps. It also limits load: the audience follows one figure at a time. Landmarks matter because adding reference tones to a pitch display reduced estimation error in a controlled study, from 2.77 to 1.77 points on a 30-point scale [5].

## Which channel for which data

| Channel | Use it for | Why | Limits set here |
|---|---|---|---|
| **Time** | The variable the audience scans, usually x | Sound is ordered in time, so this is its strongest axis | 7 to 12 s for a phrase, under 50 s for a scene |
| **Pitch** | The main quantity | The most used channel across 179 publications [6], and rated the most intuitive by blind and low-vision participants [7] | Linear in semitones, 2 to 3 octaves, higher value is higher |
| **Loudness** | A second quantity that means *amount* or *force* | Natural for magnitude, but rooms, seats and speakers distort it | Linear in dB. 10 dB per step is heard as roughly twice as loud |
| **Rhythm and density** | Counts and event times | Many events fuse into a texture, which gives an overview | Never quantised to a beat |
| **Timbre: voice** | Categories | Second most intuitive for categories, among the weakest for quantities [7] | At most three voices |
| **Timbre: brightness** | A quantity, as backup | Reads as warm/cold or near/far | Never the only carrier of a key message |
| **Pan** | Left-right position | Matches the chart and the map | Never the only carrier, because off-centre seats lose it |

**Polarity.** Higher pitch for a higher value is the default. It should be reconsidered for each variable: listeners mostly agreed for temperature, but split almost evenly for size [8]. That is why larger earthquakes are *lower*, as large things tend to sound, with loudness carrying the main message.

**Interaction between channels.** Pitch and loudness bias each other, and changing both can distort the data people hear [9]. Each note is therefore levelled with a standard frequency weighting before its data-driven loudness is applied. In tests, moving pitch and pan across their ranges changes the measured level by less than 0.5 dB. This is an approximation of hearing, not a full model of it.

**Redundancy.** The brief advises one cue per magnitude, to avoid doubling a signal by accident. I agree about accidents, but I double on purpose where one cue may fail in a room. Pan always repeats something else, and magnitude is loudness, pitch and length together.

## Choices that apply to every scene

- **No snapping to a musical scale.** Snapping to a pentatonic scale can move a note by 1.5 semitones, which is half a unit of y in Anscombe's quartet. It would sound sweeter and be wrong. Pleasantness comes from the voices, the room and the bed.
- **No compressor or limiter.** Either would rewrite the loudness channel. Each scene gets a single gain.
- **Familiar sounds where the subject has one.** Rain sounds like rain, so there is no code to learn.
- **Reverb and the stereo spread of raindrops are decoration.** They create immersion and carry no data. They are the same for every value.
- **The chart appears as it sounds.** The audience's eye and ear get the same item at the same moment, and nobody reads ahead.
- **Ask, listen, then tell.** Each scene opens with a question and a listening cue. The takeaway appears only at the end.
- **A sound key replaces the legend.** Buttons play reference values. Layers can be muted, so a speaker can build the scene up one layer at a time.

## The four scenes

Each one is built to exercise different channels.

### 1. Anscombe's quartet: pitch against a reference
*Four datasets share one summary. Do they share a shape?*

The drone glides along the fitted regression line, and it is the same drone four times because the four fits agree. The points are notes. A note on the line melts into the drone, and a note off the line stands clear. **You hear the summary and the residuals at once**, which is the point of the quartet.

Points sharing an x are strummed 30 ms apart, so dataset IV is a cluster, then silence, then one far note.

### 2. Seattle weather: texture and timbre
*When does it actually rain in Seattle?*

Rain is one drop per millimetre, scattered within its day, at 10 s per year. That is a unit chart in sound. Temperature is a drone that gets higher and brighter with warmth, and wind is wind. A bell marks each new year. Temperature and wind use a 14-day mean, on the chart as well as in the sound, because a day lasts only 27 ms.

### 3. A week of earthquakes: rhythm, loudness and pan
*What does a week of earthquakes sound like?*

A day lasts 6 s and nothing is moved, so the rhythm is the data. Each unit of magnitude adds 10 dB. The physical difference is about 32 times the energy, or 15 dB, which would bury the small events in a real room. Depth muffles the sound, and longitude is pan on a Pacific-centred map.

The Hualien sequence has its own voice, matching its colour. It bursts two days before the magnitude 6.4 and again after it. The set is limited to M4.5 and above because small earthquakes are only recorded where instruments are dense. 17 people died in this earthquake, so the scene avoids musical flourishes and the credit says so.

### 4. Barley yields: contour and voice
*Six sites, ten varieties, two harvests. Which site is the odd one out?*

Each variety is a pair of notes: 1931 plucked on the left, 1932 glass on the right. Falling or rising is easier to judge than two separate levels. Five sites fall in 48 of 50 pairs, and Morris rises in all 10. The held tone is the site's 1931 average. Sites are ordered by change, so Morris comes last.

**Compared with the brief's list.** Anscombe stays. Seattle covers trend plus season, which was the job of Mauna Loa CO₂. Barley covers grouped comparison, which was the job of Palmer Penguins. Earthquakes were added because nothing on the list tested rhythm or real spatial position. Gapminder is the best next scene, and the hardest: dozens of countries moving at once needs a rule for choosing whom to follow.

## Why render in Python

| Option | Verdict |
|---|---|
| Synthesise in the browser, as the first version did | Allows live interaction, but the sound differs by device and is hard to test or put into PowerPoint |
| Build on Erie | Strong grammar, but browser-played tones, and no simple route to a file |
| **Render in Python, play the recording** | Same sound everywhere, works offline, gives a WAV for any slide tool, and can be measured. **Chosen** |

The cost is that mappings cannot be changed live during a talk. Rendering layers separately recovers the part speakers need most, which is muting and building up.

```python
sound, onsets = au.from_chart(chart)      # defaults from the chart's own encodings
sound.drone("trend", at, au.scale(fit, (0, 10), ("A2", "A5")))
sound.save("trend.wav")
```

`from_chart` refuses charts it cannot translate faithfully, such as those that aggregate inside Vega or have more than three colours.

## What has been checked, and what has not

| Check | Result |
|---|---|
| Anscombe x and y decoded from isolated notes | Within 0.05 units |
| y decoded from the finished mix, datasets I to III | Median error 0.007 units, worst 0.13 |
| One magnitude step at 5, 50 and 600 km depth, both voices | 10 dB, within 0.5 dB |
| Raindrops against millimetres, each year | Within 2% |
| Every revealed mark has an onset, in all four scenes | Pass |
| Clipping | None |

These show that the data is *in* the sound. They do not show that people hear it, or that it is pleasant. **No one has listened to these pieces yet: they were tuned by measurement, not by ear.** Expect to adjust voices and levels after a first listen.

**The test that matters next:** play each scene to 5 to 8 people with the chart hidden (press L). For Anscombe, ask them to match each phrase to one of four scatterplots. Guessing gets one in four right. If most people do not clearly beat that, the mapping is wrong, whatever the measurements say.

## Next steps, in order

1. Listen on real speakers and adjust.
2. Run the matching test above.
3. Add Gapminder.
4. Export video, so that chart and sound drop into PowerPoint or Keynote together.
5. Add styles (clear, warm, bright), as the brief suggests, with one rule: **a style may only change channels the scene is not using for data.** A "bright" style would corrupt Seattle, where brightness is temperature.

## Sources

1. Zong et al. (2024). [Umwelt: Accessible Structured Editing of Multi-Modal Data Representations](https://arxiv.org/abs/2403.00106).
2. Kim, Kim and Hullman (2024). [Erie: A Declarative Grammar for Data Sonification](https://arxiv.org/abs/2402.00156).
3. Trayford and Harrison (2023). [Introducing STRAUSS](https://arxiv.org/abs/2311.16847).
4. Schafer (1977), summarised in [Soundscape](https://en.wikipedia.org/wiki/Soundscape). Secondary source.
5. [Sonification of reference markers for auditory graphs](https://peerj.com/articles/cs-51) (2016). The study used reference tones, not clicks, with 60 sighted participants.
6. Dubus and Bresin (2013). [A Systematic Review of Mapping Strategies for the Sonification of Physical Quantities](https://pmc.ncbi.nlm.nih.gov/articles/PMC3866150/). It also finds that few mappings are ever properly evaluated.
7. Wang, Jung and Kim (2022). [Seeing Through Sounds](https://pages.cs.wisc.edu/~yeaseulkim/assets/papers/2022_auditory_mapping.pdf). 20 participants. Repeated tapping was *more accurate* than pitch, which supports using counts for rain.
8. Walker et al. [Universal Design of Auditory Graphs](https://wirelessrerc.gatech.edu/sites/default/files/publications/walker_et_al_-_a_comparison_of_sonification_mappings.pdf). Sighted listeners: temperature 11 to 6 for higher pitch, size 9 to 10.
9. Neuhoff, Kramer and Wayand (2000). [Sonification and the interaction of perceptual dimensions](https://repository.gatech.edu/entities/publication/b42c37f0-ff76-47b9-833e-24b977198d26). I read the abstract only.

Statements without a number are design judgement or general audio practice. Earthquake facts come from the USGS catalogue in vega-datasets and [this summary](https://en.wikipedia.org/wiki/2018_Hualien_earthquake).
