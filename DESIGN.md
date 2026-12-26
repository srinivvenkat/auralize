# Auralize: design

Auralize turns an Altair chart into a short stereo soundscape that a speaker can play in a talk. The subject is epidemiology, mobility and public health. This document sets out the design and the reason for each choice. Thirteen worked scenes implement it, grouped by disease, and two classic datasets remain as teaching demos.

**On the name.** We *auralize* data as we would *visualize* it, a use of the word that goes back to early 1990s papers on listening to computer programs [10, 11]. In acoustics the word means rendering a modelled sound field audible [12]. The technique here is **sonification**, and that is the term to use in a paper.

## The design in brief

1. **A soundscape has three roles.** The *bed* is what the scene is about, the *figure* is the observations, and the *landmarks* are the axes.
2. **The chart decides the default mapping.** Position along x becomes time and pan, y becomes pitch, colour becomes voice, size becomes loudness, and small multiples become phrases.
3. **Every sound that varies either carries data or is declared as decoration.** Nothing varies just to be interesting.
4. **Channels are kept independent.** Pitch, pan and brightness are corrected so that they do not change loudness.
5. **The audio is rendered in Python and tested.** The slide plays that recording, and its clock moves the chart. One scene, the flu wave, is rendered again in the page when the listener moves.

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
| **Time** | The variable the audience scans, usually x | Sound is ordered in time, so this is its strongest axis | 7 to 12 s for a phrase, about a minute at most for a scene |
| **Pitch** | The main quantity | The most used channel across 179 publications [6], and rated the most intuitive by blind and low-vision participants [7] | Linear in semitones, 2 to 3 octaves, higher value is higher |
| **Loudness** | A second quantity that means *amount* or *force* | Natural for magnitude, but rooms, seats and speakers distort it | Linear in dB. 10 dB per step is heard as roughly twice as loud |
| **Density** | Counts, above all counts of people | A count is mapped to a count, so there is no scale to learn. Repeated tapping was more accurate than pitch for quantities [7] | One tap is always the same number of cases, within a scene |
| **Rhythm** | Cycles and event times | A weekly or yearly cycle is already a beat, and the ear notices when a beat breaks | Never quantised or evened out |
| **Timbre: voice** | Categories | Second most intuitive for categories, among the weakest for quantities [7] | At most three voices |
| **Timbre: brightness** | A quantity, as backup | Reads as warm/cold or near/far | Never the only carrier of a key message |
| **Pan** | Left-right position | Matches the chart and the map | Never the only carrier, because off-centre seats lose it |

**Polarity.** Higher pitch for a higher value is the default. It should be reconsidered for each variable: listeners mostly agreed for temperature, but split almost evenly for size [8].

**Interaction between channels.** Pitch and loudness bias each other, and changing both can distort the data people hear [9]. Each note is therefore levelled with a standard frequency weighting before its data-driven loudness is applied. In tests, moving pitch, pan and brightness across their ranges changes the measured level by less than 0.5 dB. This is an approximation of hearing, not a full model of it.

**Redundancy.** The brief advises one cue per magnitude, to avoid doubling a signal by accident. I agree about accidents, but I double on purpose where one cue may fail in a room. Pan always repeats something the chart or another channel also shows.

## Choices that apply to every scene

- **No snapping to a musical scale.** Snapping to a pentatonic scale can move a note by 1.5 semitones, which is half a unit of y in Anscombe's quartet. It would sound sweeter and be wrong. Pleasantness comes from the voices, the room and the bed.
- **No compressor or limiter.** Either would rewrite the loudness channel. Each scene gets a single gain.
- **No sirens, coughs or heartbeats.** These are people's illnesses. A plain dry tap per case is enough, and it leaves the feeling to the listener.
- **Reverb is decoration.** It creates the sense of a room and is the same for every value.
- **The chart always has room.** On a small screen the page scrolls and the chart follows the moving line, so controls never squeeze it out.
- **The chart appears as it sounds.** The audience's eye and ear get the same item at the same moment, and nobody reads ahead.
- **Ask, listen, then tell.** Each scene opens with a question and a cue for what to listen for. The takeaway appears only at the end.
- **A sound key replaces the legend.** Buttons play reference values. Layers can be muted, so a speaker can build the scene up one layer at a time.

## The scenes

### Measles: the vaccine: density over 75 years
*What did the measles vaccine sound like?*

The chart is the well-known Project Tycho heat map: reported measles by state and year, 1928 to 2002. One tap is 25 reported cases per 100,000 people in a state, at half a second per year, with western states on the left and eastern on the right. A bell marks 1963.

**Nothing is rescaled between eras**, and that is the whole design. The roar before the vaccine and the near-silence after it come from one rule. A log scale would suit a chart, but it would fill the quiet years with sound.

Taps are counted on each state's running total, so small years carry over instead of being rounded away. State-years with under 10 weeks of reports are left blank, because scaling them to a full year invents outbreaks.

### Measles: the return, one tap per person
*What does losing measles elimination sound like?*

This picks up where the first scene falls silent. Every confirmed case since January 2025 is one tap, placed by longitude, at 0.4 s per week. Circles grow on the map as cases are reported. The sound starts near the centre in Texas, moves left to Utah and right to South Carolina, then settles over Pennsylvania and Wisconsin and thickens. A low gong marks 17 November 2026, when elimination status was lost.

The measles scenes use different units: 25 per 100,000, one person, and ten students. **They must not be compared by loudness.** The page states the unit each time.

### Measles: 95%, as two guitar strings
*How far is each state from enough measles vaccination?*

Srini's idea: show a small difference as two guitar strings slightly out of tune. Two tones that differ by d hertz swell and fade together d times a second. A gap that is hard to judge as two notes becomes a wobble that can be counted.

One string stands for 95% and never changes. The other is tuned **one hertz lower for every point short of 95%**, so a point is a wobble a second. The scale is even in hertz, not in semitones, because beats count hertz. The strings sit near 330 Hz so that a phone speaker carries the fundamental, and the higher harmonics fade first, because their beats run at two, three and four times the rate.

Four states come first, each with the 95% string alone and then both: Connecticut (in tune), Texas (1.8 points short), Utah (7.8) and Idaho (19.8). Then 48 states and DC play from the highest coverage to the lowest, so the wobble starts still and quickens. Alphabetical or west-to-east order would scramble that. Both strings always come from the same place, west on the left, because beating needs them in the same ear.

- **What the ear gets.** Up to about seven a second the wobbles can nearly be counted. Then they become a flutter, and around 20 a buzz. At Idaho the strings are still only a semitone apart, so they never split into two separate notes.
- **What it leaves out.** States above 95% are all exactly in tune, so how far above is on the chart only. Beating alone cannot tell above from below, and "on target" is the message. In the full list each state has under a second, so a gap below one point is only a slight fade.
- **Loudness.** A pair in tune is about 2 to 3 dB louder on average than a beating pair. That is the beating itself, not a separate signal.

### Measles: two counties, one average
*Can two counties with the same average carry different risk?*

Two of the large US measles outbreaks of 2025 and 2026 centred on Gaines County, Texas, and Spartanburg County, South Carolina. In a table they look alike: 85.1% and 88.8% of students vaccinated. The scene follows a preprint by Chen, Hupert and Bento, which argues that the average hides where unvaccinated students are.

Each county opens on a held string tone whose pitch is its average. The two tones are less than a semitone apart. The tone then steps back, and the map plays from west to east with one tap for every ten unvaccinated students. Left is west, a higher tap is further north. **Both counties use the same miles and the same seconds per mile**, so how closely the taps fall is the number of unvaccinated students per mile. Gaines gives 53 separate taps. Spartanburg gives 642, which merge into a crowd.

Three choices keep the comparison honest.

- **The same smoothing for both.** Texas reports by district and South Carolina by school. Played at their exact positions, Seminole's 452 students would fall as one burst while Spartanburg's were spread over 91 places, and the listener would hear the reporting system. So taps are scattered around every place by the distance the preprint uses, about four miles, and kept inside the county. The scatter itself is not data.
- **The contrast is mostly numbers.** Spartanburg has 12 times as many unvaccinated students. Its peak density is only about 6 times higher, so relative to its total it is no more clustered than Gaines. The takeaway therefore says "how many unvaccinated children are near each other", and does not credit clustering alone.
- **No claim about outcomes.** The preprint links density to how the outbreaks ended. Two counties cannot show that, so the scene leaves it out.

Schools are marked but not named on the page.

### Flu: ten seasons against a baseline
*Flu comes every winter. Does it come the same way?*

This uses the structure of the Anscombe demo, which worked best on a first listen. The drone is the median season, identical each time. The notes are the actual season, one per week, for all ten complete seasons since 2016. An early season climbs before the drone does, and 2020-21 stays on the floor while the drone rises without it. Ten seasons in a minute means 0.15 s a week, so each season is a gesture of five seconds rather than a tune to follow note by note. The same structure would fit a forecast against what happened.

### Flu: clinic visits against hospital admissions
*Did a bad winter at the clinic mean a bad winter in the hospital?*

ILINet is on the left on strings, NHSN admissions on the right on a clarinet, for the four seasons since 2022-23. Both are unbroken tones, for the same reason as in the Ebola pace scene. They have different units, so **each has its own pitch scale, and the chart keeps them in separate rows**. The comparison to listen for is within a side, from winter to winter: visits peak between 6.8% and 8.3% every year, while admissions peak anywhere from 6.4 to 16.5 per 100,000.

### Flu: the wave across the states
*Which way does flu cross the country?*

The listener stands in one state and hears the others around them.

| Sound | Data |
|---|---|
| Glass note | The moment a state passes half of its own peak that winter, interpolated between weekly reports |
| Soft taps | One per 2 admissions per 100,000 people |
| Left and right | The east-west part of the direction from the listener to the state |
| Higher pitch | Further north, because two speakers cannot put a sound in front or behind |
| Loudness | Nearer states are louder. A sound loses 6 dB by 800 km |
| Low gong | The listener's own state |

This is the one scene where loudness and pan depend on the listener and not only on the data. The page says so, and overall loudness is levelled so that every state hears an equally loud piece.

I expected a wave that travels the same way each year. **The data say otherwise.** In 2022-23 it runs from the Deep South to New England, in 2024-25 from west to east, and in 2025-26 most states take off within a week of each other. That became the question of the scene.

**Location is asked for only when someone presses the button.** The browser's position is compared with state outlines stored in the page, and nothing is sent. There is no lookup by internet address, which would send data to a third party. Anyone who declines can pick a state.

### Ebola: West Africa, 2014 to 2015
*One epidemic or three?*

One tap is ten reported people. Sierra Leone, Guinea and Liberia sit left to right, as they do from west to east, and each has its own band of tap pitch, so three epidemics can be told apart when they overlap.

### Ebola: DRC, 2026
*Where is Ebola moving?*

One tap is one person. Ituri is high and Nord-Kivu is low, as they are north and south on the map, so the shift of the epidemic between them is a shift in pitch. **This epidemic is still going on.** The scene states its last date and does not predict.

### Ebola: the pace of three epidemics
*How fast did they grow?*

West Africa 2014, Kivu and Ituri 2018, and the DRC in 2026 start together at their first confirmed case. Each is one unbroken tone on its own instrument: strings on the left, clarinet in the centre, flute on the right. Pitch is the logarithm of the running total, to match the chart, so the speed of the climb is the speed of growth. A drone holds 10,000 people, and a glass note marks each crossing. As an instrument closes in on the drone the two tones beat, then merge. The 2026 flute stops where its data stop.

The first version gave each epidemic one note a week, in turn. Srini found the alternating points hard to compare. **A comparison of slopes needs lines, in sound as on a chart.** Notes suit single values, and sustained tones suit trajectories. Each tone keeps a constant loudness. The strings' and flute's vibrato, and the flute's breath, are the same at every value and only identify the instrument.

### COVID-19: India, cases in one ear and deaths in the other
*How sudden was India's Delta wave?*

One high tap in the left ear is 10,000 reported cases. One low tap in the right ear is 100 reported deaths. **Nothing is rescaled**, so the near-silence of February 2021 and the roar twelve weeks later come from one rule, and the contrast between them is the suddenness. The two units are chosen so that both ears are equally busy at one reported death per 100 reported cases, which makes the balance between ears mean something.

There is no reverb, because an echo would leak into the other ear. This is the one scene that needs headphones to work fully. The taps follow seven-day averages, since the raw series follows the working week more than the epidemic.

### COVID-19: variants replacing each other in the US
*What does one variant replacing another sound like?*

Each group is an instrument on a held note, and its loudness is its share of infections. Shares add up to one, and each instrument's power follows its share, so the total stays equally loud. **What changes is who is playing.** Early lineages are strings, Alpha a clarinet and Delta a flute. All of Omicron is brass, so a family arrives and its members then replace each other, each a step higher than the last. The step shows order of arrival and nothing else, and the notes are chosen to sit well together, because here pitch is a label and not a measurement.

The seven groups Srini agreed to are kept, with one addition from the data. **XFG** led US infections for over a year from August 2025, and as part of JN.1 it would have been inaudible. Beta, Gamma, Epsilon, Iota, Mu and BA.3.2 never led in the US and share a quiet low tone.

### COVID-19: Virginia stays home, a level that returns and a rhythm that does not
*What happened to the weekend in Virginia?*

One note per day from January 2020 to April 2021, with pitch as the share of phones that stayed home all day. Weekdays are wooden, weekends are glass. The held tone is an ordinary weekday in early 2020, and soft taps are COVID-19 cases.

Two things change, and the sound keeps them apart. **The level nearly comes back:** by the last 30 days, 87% of the April 2020 rise in weekday staying home is undone, and the notes settle towards the held tone. **The weekend does not:** in January 2020 the share is 5 points higher at weekends, which gives the week a beat. In the last 30 days the gap is 1 point.

The rise in staying home starts in mid-March, before the order of 30 March. The scene lets people hear that order of events and does not claim a cause.

A day lasts 0.13 s, so a week is just under a second and the weekly beat is felt as a pulse.

### The demos
Anscombe's quartet and barley yields live in `demos/`. They introduce the method to an audience that knows neither the data nor sonification. Barley now plays at about half its first speed, so that each rise or fall can be heard.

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
| Vaccine taps against reported rates, in four eras | Within one tap per state |
| Resurgence taps against confirmed cases, every week | Exact |
| Wobble rate in the finished mix for Texas, Utah and Idaho | 1.77, 7.82 and 19.77 a second, against gaps of 1.8, 7.8 and 19.8 points. Connecticut rings clean |
| The two string layers as decoded and added by the page | The same as the Python mix (correlation 0.9998), so compression does not disturb the beating |
| State coverage weighted by kindergartners | 92.4%, the same as CDC's national figure |
| Cluster data against the preprint: students, unvaccinated students, coverage | The same: 3,560 and 57,280 students, 531 and 6,425 unvaccinated, 85.1% and 88.8% |
| Peak density with our school positions, by the preprint's method | 4.1 per square mile in Gaines, 22 to 24 in Spartanburg. The preprint gives 4.1 and 23 |
| County tones and taps | Coverage read back within 1 point. One tap per ten students, all inside the county |
| Flu percentages decoded from the finished mix | 296 of 330 weeks within about 1 percentage point, median error 0.05. At the slower pace of the first version it was 130 of 132 |
| Wave as rendered by the page against Python | The same to within rounding, for the default listener |
| Wave at other listeners | Directions tested for Virginia and Maine. No clipping at Maine, Alaska, Virginia or DC |
| Continuous tones for Ebola pace and flu severity, read back at every week | Median error under 0.04 of a semitone. At the sharpest flu peaks up to 0.9, where the tone rounds the corner. Loudness steady within 0.3 dB |
| India taps against reported cases and deaths | Exact to one tap, and nothing in the wrong ear |
| Variant loudness against share, for shares above 5% | Within 2 dB |
| Ebola taps against reported cases, each place | Exact, or within one tap of ten people |
| Virginia daily values decoded from the finished mix | 459 of 472 days within about 1 percentage point, median error 0.03 |
| The numbers in the flu, Ebola and Virginia takeaways, and the vaccine-era fall | Computed from the data in the tests |
| Every revealed mark matches its data, in all scenes | Pass |
| Clipping | None |

These show that the data is *in* the sound. They do not show that people hear it. Srini listened to the measles, Virginia and first flu scenes and liked them. Srini also liked the continuous tones for Ebola and the variants scene. **No one has listened to the two-counties or guitar-string scenes yet.**

**The test that matters next:** play each scene to 5 to 8 people with the chart hidden (press L). For flu, ask them to match each season to one of four curves. Guessing gets one in four right. If most people do not clearly beat that, the mapping is wrong, whatever the measurements say.

## Limits of the data

- **Vaccine.** Reported cases, not infections. Reporting was far from complete before the vaccine, so the early roar is an undercount.
- **Resurgence.** Dated by report, not by rash onset, and later than onset by an unknown amount. Weekly batches make the rhythm inside a week meaningless. Its total is higher than CDC's 2025 and 2026 counts together (11,499 as of 17 December 2026). About 8% of cases have no exact county and sit at the centre of their state.
- **Kindergarten coverage.** Kansas and Montana have no figure for 2025-26. Hawaii, Delaware and South Carolina surveyed 12%, 13% and 26% of kindergartners. Iowa, Florida, Georgia, Mississippi, New Hampshire and New Jersey count only children with every required vaccine, so CDC marks their values as "at least". CDC's file also holds "MMR (PAC)" rows, a different measure with higher values, which are not used.
- **Two counties.** The vaccination measures differ: all required vaccines in South Carolina, measles vaccine in kindergarten and 7th grade in Texas, carried to other grades by the authors. Private and home-schooled children in Gaines are not counted. Two of 93 Spartanburg schools have no federal location, with 3 unvaccinated students between them. The Dorman freshman campus is placed at its high school. The data come from a preprint, not yet peer reviewed.
- **Flu.** Share of tests positive, which depends on who gets tested. The typical season is the median of the same ten seasons shown.
- **ILINet and NHSN.** Flu-like illness includes COVID-19, RSV and other viruses, and NHSN counts laboratory-confirmed flu, so they would differ even with perfect reporting. NHSN reporting was voluntary from May to October 2024 and covered well under half of hospitals, just before the 2024-25 season starts. Seven missing state-weeks are filled in from their neighbours.
- **The wave.** Weekly reports limit how finely arrivals can be ordered. In 2025-26 most states are within one week, so their order inside that week means little.
- **India.** Reported cases and deaths, both undercounts. WHO estimated 4.7 million excess deaths in 2020 and 2021 against 481,000 reported, which India's government disputes. States added older deaths in batches, Bihar's in June 2021 being the largest.
- **Variants.** CDC re-publishes each week many times and folds old variants into "Other", so each week uses the release that names the most. Weighted estimates end in May 2025, and later points are raw four-week shares from few samples. The return of JN.1's other branches in November 2026 rests on such a sample. A share says nothing about how many people were infected.
- **West Africa.** Confirmed, probable and suspected cases by report date. Reports came in batches: Liberia's 1,393 cases in one week of late October 2014 are a backlog. Early weeks come from OCHA, later ones from WHO.
- **DRC 2026.** Provisional counts by report date, and one downward correction is spread back over earlier days. The first two weeks have no split by province and are filled in evenly.
- **Pace of epidemics.** Confirmed cases only. Testing was much scarcer in 2014, so part of the difference is testing. The 2018 series stops after a year, in August 2019. That epidemic ended in 2020 with more cases than are heard here.
- **Virginia.** SafeGraph phones are a sample of people, not all of them. The signal ends on 16 April 2021, so the scene cannot show a full return. The level also drifts between years: January weekdays were at 35% in 2019 and 23% in 2020. Read the return in level with care. The weekend gap is safer, because it compares days within the same week, and it was 3 to 7 points in every month of 2019.

## Next steps, in order

1. Listen on real speakers and adjust.
2. Run the matching test above.
3. Forecasts: hub quantiles as a drone that widens with uncertainty, with the observed season as notes.
4. Export video, so that chart and sound drop into PowerPoint or Keynote together.
5. Weekly Project Tycho data, which would let the yearly epidemics before 1963 be heard as a rhythm.

## Sources

1. Zong et al. (2024). [Umwelt: Accessible Structured Editing of Multi-Modal Data Representations](https://arxiv.org/abs/2403.00106).
2. Kim, Kim and Hullman (2024). [Erie: A Declarative Grammar for Data Sonification](https://arxiv.org/abs/2402.00156).
3. Trayford and Harrison (2023). [Introducing STRAUSS](https://arxiv.org/abs/2311.16847).
4. Schafer (1977), summarised in [Soundscape](https://en.wikipedia.org/wiki/Soundscape). Secondary source.
5. [Sonification of reference markers for auditory graphs](https://peerj.com/articles/cs-51) (2016). The study used reference tones, not clicks, with 60 sighted participants.
6. Dubus and Bresin (2013). [A Systematic Review of Mapping Strategies for the Sonification of Physical Quantities](https://pmc.ncbi.nlm.nih.gov/articles/PMC3866150/). It also finds that few mappings are ever properly evaluated.
7. Wang, Jung and Kim (2022). [Seeing Through Sounds](https://pages.cs.wisc.edu/~yeaseulkim/assets/papers/2022_auditory_mapping.pdf). 20 participants. Repeated tapping was more accurate than pitch for quantities. It was tested at small counts, not as a dense texture.
8. Walker et al. [Universal Design of Auditory Graphs](https://wirelessrerc.gatech.edu/sites/default/files/publications/walker_et_al_-_a_comparison_of_sonification_mappings.pdf). Sighted listeners: temperature 11 to 6 for higher pitch, size 9 to 10.
9. Neuhoff, Kramer and Wayand (2000). [Sonification and the interaction of perceptual dimensions](https://repository.gatech.edu/entities/publication/b42c37f0-ff76-47b9-833e-24b977198d26). I read the abstract only.

10. Albright, Jackson and Francioni (1991). [Auralization of Parallel Programs](https://doi.org/10.1145/126729.1056083). It calls auralization "the sonic equivalent of visualization".
11. DiGiano and Baecker (1992). [Program Auralization](https://graphicsinterface.org/wp-content/uploads/gi1992-6.pdf).
12. Kleiner, Dalenbäck and Svensson (1993). [Auralization: An Overview](https://aes.org/publications/elibrary-page/?id=6976). I read the abstract only.

Statements without a number are design judgement or general audio practice.

**Data:** [Project Tycho](https://www.tycho.pitt.edu/) measles by state and year, from the copy in the dslabs R package. [JHU Measles Tracking Team Data](https://github.com/CSSEGISandData/measles_data), CC BY 4.0. [CDC measles counts and elimination status](https://www.cdc.gov/measles/data-research/index.html). [CDC kindergarten vaccination coverage](https://data.cdc.gov/d/ijqb-a7ye), 2025-26. Unvaccinated students from [Chen, Hupert and Bento](https://github.com/SiyuChenOxf/USmeasles_outbreak), MIT licence, with their [preprint](https://doi.org/10.64898/2026.02.25.26347103), placed with [NCES school locations](https://nces.ed.gov/programs/edge/Geographic/SchoolLocations). CDC flu laboratory data, ILINet, SafeGraph mobility and JHU COVID-19 cases, from the [Delphi Epidata API](https://api.delphi.cmu.edu/). [NHSN hospital admissions](https://data.cdc.gov/d/ua7e-t2fy) from CDC. West Africa from [WHO](https://data.humdata.org/dataset/0d089fa0-3567-4b01-9c03-39d340ff34e3) and [OCHA](https://data.humdata.org/dataset/f326cf9d-8e37-437d-9b85-5ea3d36e3d39). DRC 2026 and the West Africa comparison from the [ONE Campaign](https://github.com/ONEcampaign/ebola-2026-outbreak), MIT licence, compiled from INSP reports. Kivu 2018 from [UNICEF](https://data.humdata.org/dataset/a3fe7795-dbe3-410f-942c-ef407c040868), CC BY, of which only weekly totals are kept. India from [JHU CSSE](https://github.com/CSSEGISandData/COVID-19), CC BY 4.0, with the WHO estimate as reported in the [BMJ](https://www.bmj.com/content/377/bmj.o1144) and [The Quint](https://www.thequint.com/coronavirus/india-most-pandemic-related-deaths-47-million-who). [CDC variant proportions](https://data.cdc.gov/d/jr58-6ysp), grouped by [Pango](https://github.com/cov-lineages/pango-designation) ancestry. State outlines from [vega-datasets](https://github.com/vega/vega-datasets).
