"""Refresh the public-health data behind the scenes: python -m examples.prepare_data

Everything is read from public sources and reduced to the small files in
examples/data, so the scenes build offline.
"""

import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

DATA = Path(__file__).parent / "data"
TYCHO = "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/dslabs/us_contagious_diseases.csv"
JHU = "https://raw.githubusercontent.com/CSSEGISandData/measles_data/main/measles_county_all_updates.csv"
ATLAS = "https://raw.githubusercontent.com/vega/vega-datasets/main/data/us-10m.json"
MIN_WEEKS = 10  # scaling a few reported weeks up to a year invents outbreaks
DELPHI = "https://api.delphi.cmu.edu/epidata"
FIPS = {
    1: "Alabama", 2: "Alaska", 4: "Arizona", 5: "Arkansas", 6: "California", 8: "Colorado", 9: "Connecticut",
    10: "Delaware", 11: "District Of Columbia", 12: "Florida", 13: "Georgia", 15: "Hawaii", 16: "Idaho",
    17: "Illinois", 18: "Indiana", 19: "Iowa", 20: "Kansas", 21: "Kentucky", 22: "Louisiana", 23: "Maine",
    24: "Maryland", 25: "Massachusetts", 26: "Michigan", 27: "Minnesota", 28: "Mississippi", 29: "Missouri",
    30: "Montana", 31: "Nebraska", 32: "Nevada", 33: "New Hampshire", 34: "New Jersey", 35: "New Mexico",
    36: "New York", 37: "North Carolina", 38: "North Dakota", 39: "Ohio", 40: "Oklahoma", 41: "Oregon",
    42: "Pennsylvania", 44: "Rhode Island", 45: "South Carolina", 46: "South Dakota", 47: "Tennessee",
    48: "Texas", 49: "Utah", 50: "Vermont", 51: "Virginia", 53: "Washington", 54: "West Virginia",
    55: "Wisconsin", 56: "Wyoming",
}


def read_json(url):
    with urlopen(url) as response:
        return json.load(response)


def arcs_of(geometry):
    def flat(x):
        return [x] if isinstance(x, int) else [i for y in x for i in flat(y)]

    return flat(geometry.get("arcs", []))


def atlas():
    """County and state centres, and a copy of the atlas holding state outlines only."""
    topo = read_json(ATLAS)
    scale, shift = np.array(topo["transform"]["scale"]), np.array(topo["transform"]["translate"])
    points = [np.cumsum(arc, axis=0) * scale + shift for arc in topo["arcs"]]

    def centre(geometry):
        xy = np.concatenate([points[i if i >= 0 else ~i] for i in arcs_of(geometry)])
        return (xy.min(axis=0) + xy.max(axis=0)) / 2

    counties = {g["id"]: centre(g) for g in topo["objects"]["counties"]["geometries"] if g.get("arcs")}
    states = {name: np.mean([c for f, c in counties.items() if f // 1000 == fips], axis=0)
              for fips, name in FIPS.items()}

    shapes = topo["objects"]["states"]
    used = sorted({i if i >= 0 else ~i for g in shapes["geometries"] for i in arcs_of(g)})
    index = {old: new for new, old in enumerate(used)}

    def renumber(x):
        if isinstance(x, int):
            return index[x] if x >= 0 else ~index[~x]
        return [renumber(y) for y in x]

    for g in shapes["geometries"]:
        g["arcs"] = renumber(g.get("arcs", []))
    outline = {"type": "Topology", "transform": topo["transform"], "objects": {"states": shapes},
               "arcs": [topo["arcs"][i] for i in used]}
    return counties, states, outline


def tycho(states):
    """Reported cases per 100,000, scaled up for weeks a state did not report."""
    df = pd.read_csv(TYCHO).query("disease == 'Measles'")
    df = df[(df.weeks_reporting >= MIN_WEEKS) & df.population.notna()].copy()
    df["rate"] = (df["count"] / df.population * 1e5 * 52 / df.weeks_reporting).round(3)
    df["longitude"] = df.state.map(lambda s: round(states[s][0], 2))
    return df[["state", "year", "weeks_reporting", "count", "rate", "longitude"]]


def jhu(counties, states):
    df = pd.read_csv(JHU).query("outcome_type == 'case_lab-confirmed'").copy()
    state = df.location_name.str.rsplit(", ", n=1).str[1].str.title()
    exact = [counties.get(f) for f in df.location_id]
    # Health districts and unknown counties sit at the centre of their state.
    at = np.array([states[s] if xy is None else xy for xy, s in zip(exact, state)])
    df["longitude"], df["latitude"] = at.round(2).T
    df["located"] = [xy is not None for xy in exact]
    return df.rename(columns={"location_name": "place", "value": "cases"})[
        ["date", "place", "longitude", "latitude", "located", "cases"]].sort_values(["date", "place"])


def flu():
    rows = read_json(f"{DELPHI}/fluview_clinical/?regions=nat&epiweeks=201640-203052")["epidata"]
    return pd.DataFrame(rows)[["epiweek", "percent_positive"]].sort_values("epiweek").round(3)


def virginia():
    """From January 2020 to the last day SafeGraph shared this signal."""
    def signal(source, name):
        url = (f"{DELPHI}/covidcast/?data_source={source}&signals={name}&time_type=day&geo_type=state"
               "&time_values=20200101-20210416&geo_value=va")
        return pd.DataFrame(read_json(url)["epidata"]).set_index("time_value")["value"]

    df = pd.DataFrame({"home": signal("safegraph", "completely_home_prop").round(4),
                       "cases": signal("jhu-csse", "confirmed_incidence_num")})
    df.index = pd.to_datetime(df.index.astype(str))
    df["cases"] = df.cases.fillna(0).astype(int)
    return df.rename_axis("date").reset_index()


def main():
    counties, states, outline = atlas()
    (DATA / "us-states.json").write_text(json.dumps(outline, separators=(",", ":")))
    for name, df in {
        "measles_tycho_1928-2002.csv": tycho(states),
        "measles_jhu_county.csv": jhu(counties, states),
        "flu_percent_positive.csv": flu(),
        "virginia_mobility_covid.csv": virginia(),
    }.items():
        df.to_csv(DATA / name, index=False, lineterminator="\n")
        print(name, len(df))


if __name__ == "__main__":
    main()
