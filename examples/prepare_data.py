"""Refresh the public-health data behind the scenes: python -m examples.prepare_data

Everything is read from public sources and reduced to the small files in
examples/data, so the scenes build offline.
"""

import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd

DATA = Path(__file__).parent / "data"
TYCHO = "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/dslabs/us_contagious_diseases.csv"
JHU = "https://raw.githubusercontent.com/CSSEGISandData/measles_data/main/measles_county_all_updates.csv"
ATLAS = "https://raw.githubusercontent.com/vega/vega-datasets/main/data/us-10m.json"
MIN_WEEKS = 10  # scaling a few reported weeks up to a year invents outbreaks
DELPHI = "https://api.delphi.cmu.edu/epidata"
NHSN = "https://data.cdc.gov/resource/ua7e-t2fy.csv"
CDC_VARIANTS = "https://data.cdc.gov/resource/jr58-6ysp.csv"
PANGO = "https://raw.githubusercontent.com/cov-lineages/pango-designation/master/pango_designation/alias_key.json"
JHU_COVID = "https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/csse_covid_19_data/csse_covid_19_time_series"
ONE = "https://raw.githubusercontent.com/ONEcampaign/ebola-2026-outbreak/main/data"
HDX = "https://data.humdata.org/dataset"
WHO_2014 = f"{HDX}/0d089fa0-3567-4b01-9c03-39d340ff34e3/resource/c59b5722-ca4b-41ca-a446-472d6d824d01/download/ebola_data_db_format.csv"
UNICEF_2019 = f"{HDX}/a3fe7795-dbe3-410f-942c-ef407c040868/resource/deaa1018-df33-4b92-8afc-c67f0b2c0fea/download/annual-dashboard-unicef-eoc.xlsx"
OCHA_2014 = f"{HDX}/f326cf9d-8e37-437d-9b85-5ea3d36e3d39/resource/9b68ab69-e0b3-4ff5-b2d8-90bf446acd52/download/data-ebola-public.xlsx"
CODES = dict(zip(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA "
    "RI SC SD TN TX UT VT VA WA WV WI WY".split(),
    [1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34,
     35, 36, 37, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56]))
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


def flu_admissions():
    """Weekly flu admissions per 100,000 reported to NHSN, for each state and the US."""
    query = urlencode({"$select": "weekendingdate,jurisdiction,totalconfflunewadmper100k as rate", "$limit": 100000,
                       "$where": "weekendingdate >= '2022-09-01'"})
    df = pd.read_csv(f"{NHSN}?{query}", parse_dates=["weekendingdate"])
    df = df[df.jurisdiction.isin([*CODES, "USA"]) & df.rate.notna()]
    names = {code: FIPS[fips] for code, fips in CODES.items()} | {"USA": "United States"}
    out = pd.DataFrame({"week_ending": df.weekendingdate.dt.date, "state": df.jurisdiction.map(names), "rate": df.rate})
    return out.sort_values(["week_ending", "state"])


def ilinet():
    rows = read_json(f"{DELPHI}/fluview/?regions=nat&epiweeks=202240-203052")["epidata"]
    return pd.DataFrame(rows)[["epiweek", "wili"]].sort_values("epiweek").round(3)


def state_places(states, outline):
    """Centre, outline and map position of each state, so a page can place a listener without a lookup service."""
    scale, shift = np.array(outline["transform"]["scale"]), np.array(outline["transform"]["translate"])
    points = [np.cumsum(arc, axis=0) * scale + shift for arc in outline["arcs"]]

    def ring(indices):
        parts = [points[i] if i >= 0 else points[~i][::-1] for i in indices]
        xy = np.concatenate([p[:-1] for p in parts])
        keep = np.r_[True, np.abs(np.diff(xy.round(2), axis=0)).sum(axis=1) > 0]
        return xy[keep].round(2).tolist()

    out = []
    for shape, g in enumerate(outline["objects"]["states"]["geometries"]):
        if g["id"] not in FIPS:
            continue
        polygons = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        rings = [ring(polygon[0]) for polygon in polygons]
        out.append({"name": FIPS[g["id"]], "shape": shape, "lon": round(float(states[FIPS[g["id"]]][0]), 2),
                    "lat": round(float(states[FIPS[g["id"]]][1]), 2), "rings": [r for r in rings if len(r) > 3]})
    return sorted(out, key=lambda s: s["name"])


def never_falling(cumulative):
    """Reclassified cases make running totals dip. Lower the earlier values so that new cases are never negative."""
    return cumulative[::-1].cummin()[::-1]


def west_africa():
    """Cumulative confirmed, probable and suspected cases: OCHA before WHO's own series starts, WHO after."""
    late = pd.read_csv(WHO_2014, parse_dates=["Date"])
    late = late[late.Indicator == "Cumulative number of confirmed, probable and suspected Ebola cases"]
    late = late.pivot_table(index="Date", columns="Country", values="value").ffill()
    late["Guinea"] += late["Guinea 2"].fillna(0)  # cases after each was first declared free of Ebola
    late["Liberia"] += late["Liberia 2"].fillna(0)
    early = pd.read_excel(OCHA_2014, sheet_name=1)
    # March 2014 has no "National" rows: the totals sit under a list of the Guinean districts affected.
    total = (early.Localite == "National") | ((early.Date < "2014-04-01") & (early.Country == "Guinea"))
    early = early[total & (early.Category == "Cases")]
    early = early.assign(Value=pd.to_numeric(early.Value, errors="coerce")).pivot_table(
        index="Date", columns="Country", values="Value", aggfunc="max")
    countries = ["Guinea", "Sierra Leone", "Liberia"]
    df = pd.concat([early.loc[early.index < late.index.min(), countries], late[countries]])
    days = pd.date_range("2014-03-23", df.index.max())
    df = df.reindex(df.index.union(days)).interpolate(method="time", limit_area="inside").ffill().fillna(0).loc[days]
    weekly = df.apply(never_falling).resample("W").last().round().astype(int)
    return weekly.rename_axis("week_ending").reset_index()


def drc_2026():
    """Cumulative confirmed cases by province, day by day."""
    df = pd.read_csv(f"{ONE}/processed/drc_2026_sitrep_by_province.csv", parse_dates=["date"])
    df = df[df.indicator == "Cumulative confirmed cases"].drop_duplicates(["date", "province"], keep="last")
    df = df.pivot(index="date", columns="province", values="value").ffill().fillna(0)
    df.loc[pd.Timestamp("2026-05-14")] = 0  # the first cases were confirmed on 15 May
    df = df.sort_index().resample("D").interpolate().apply(never_falling).round().astype(int)
    df["Other provinces"] = df.drop(columns=["Ituri", "Nord-Kivu"]).sum(axis=1)
    return df[["Ituri", "Nord-Kivu", "Other provinces"]].reset_index()


def ebola_pace():
    """Cumulative confirmed cases by weeks since each epidemic's first confirmed case.

    UNICEF's file for Kivu lists cases one by one, up to 5 August 2019. Only the weekly totals are kept.
    """
    df = pd.read_csv(f"{ONE}/output/outbreak_comparison_weekly.csv")
    df.columns = ["week", "west_africa", "drc_2026"]
    kivu = pd.read_excel(UNICEF_2019, sheet_name="MasterLine")
    day = pd.to_datetime(kivu.date_report[kivu.statut == "confirmed"])
    weeks = (day - day.min()).dt.days / 7
    df["kivu_2018"] = [(weeks <= w).sum() if w <= weeks.max() else np.nan for w in df.week]
    return df.astype("Int64")


def india():
    """Reported COVID-19 cases and deaths a day in India, from JHU's running totals."""
    out = {}
    for name in ("confirmed", "deaths"):
        df = pd.read_csv(f"{JHU_COVID}/time_series_covid19_{name}_global.csv")
        total = df[(df["Country/Region"] == "India") & df["Province/State"].isna()].iloc[0, 4:].astype(int)
        total.index = pd.to_datetime(total.index, format="%m/%d/%y")
        out[name] = never_falling(total).diff().fillna(0).astype(int)
    df = pd.DataFrame(out).rename(columns={"confirmed": "cases"}).rename_axis("date")
    return df.loc["2020-02-01":].reset_index()


def variant_group(name, alias):
    """Sort a Pango lineage into the groups heard in the variants scene, by ancestry and not by its short name."""

    def full(lineage):
        head, *rest = lineage.split(".")
        long = alias.get(head)
        return full(".".join([long, *rest])) if isinstance(long, str) and long else lineage

    line = full(name)
    head = line.split(".")[0]

    def within(*ancestors):
        return any(line == a or line.startswith(a + ".") for a in ancestors)

    if head == "XBB":
        return "XBB"
    if head == "XFG":
        return "XFG"
    if head.startswith("X"):  # other recombinants go with a parent of the youngest group
        parents = {variant_group(p.rstrip("*"), alias) for p in alias[head]}
        return next(g for g in ("JN.1", "XBB", "BA.5", "BA.1 and BA.2", "Others") if g in parents)
    for group, ancestors in (("Alpha", ["B.1.1.7"]), ("Delta", ["B.1.617.2"]), ("JN.1", ["B.1.1.529.2.86"]),
                             ("BA.5", ["B.1.1.529.4", "B.1.1.529.5"]), ("Others", ["B.1.1.529.3"]), ("BA.1 and BA.2", ["B.1.1.529"]),
                             ("Others", ["B.1.351", "P", "B.1.1.28", "B.1.427", "B.1.429", "B.1.526", "B.1.525", "B.1.621", "B.1.617", "R", "A"])):
        if within(*ancestors):
            return group
    return "Early lineages"


def variants():
    """Share of US infections by variant group.

    CDC re-publishes each week many times and folds old variants into "Other" as it
    goes. For each week this takes the release that leaves the least unnamed, and
    prefers CDC's weighted estimates, which stop in May 2025, to its raw shares.
    """
    pages = []
    while not pages or len(pages[-1]) == 100000:
        query = urlencode({"$where": "usa_or_hhsregion='USA' AND modeltype != 'smoothed'", "$order": ":id",
                           "$limit": 100000, "$offset": 100000 * len(pages)})
        pages.append(pd.read_csv(f"{CDC_VARIANTS}?{query}", keep_default_na=False, na_values=[""], low_memory=False))
    df = pd.concat(pages).dropna(subset=["variant", "share"]).drop_duplicates()
    df["week_ending"] = df.week_ending.str[:10]
    release = ["week_ending", "modeltype", "time_interval", "creation_date"]
    unnamed = df[df.variant == "Other"].groupby(release).share.sum()
    total = df.groupby(release).share.sum()
    best = unnamed[(total - 1).abs().reindex(unnamed.index) < 0.02].reset_index()
    best = best.sort_values(["modeltype", "share"], ascending=[False, True]).drop_duplicates("week_ending")
    df = df.merge(best[release], on=release)
    alias = read_json(PANGO)
    # Until Delta arrived, what CDC left unnamed was mostly the early lineages. After that it is a mix.
    df["group"] = [("Early lineages" if week < "2021-07-01" else "Others") if v in ("Other", "NA") else variant_group(v, alias)
                   for v, week in zip(df.variant, df.week_ending)]
    wide = df.pivot_table(index="week_ending", columns="group", values="share", aggfunc="sum").fillna(0)
    return wide.div(wide.sum(axis=1), axis=0).round(4).reset_index()


CLUSTERS = "https://raw.githubusercontent.com/SiyuChenOxf/USmeasles_outbreak/main"
NCES = "https://nces.ed.gov/opengis/rest/services/K12_School_Locations"
# Districts, students, unvaccinated students and positions as written in script_Figure2_updated.R of the same repository.
GAINES = [("Seminole ISD", 2932, 452, -102.6451, 32.7187), ("Seagraves ISD", 479, 20, -102.5647, 32.9413), ("Loop ISD", 149, 59, -102.4054, 32.9028)]
# School names in the state report that the federal files write differently. The freshman campus is placed at its high school.
FEDERAL_NAMES = {"Dorman Freshman Campus": "Dorman High", "Montessori Academy - Spartanburg": "Montessori Academy",
                 "SC School for the Blind Elem/Middle": "SC School for the Blind High", "SC School for the Deaf Elem/Middle": "SC School for the Deaf High"}


def plain(name):
    words = re.sub(r"[^a-z ]", "", name.lower().replace("-", " ").replace("&", " and ")).split()
    return " ".join(w for w in words if w not in ("school", "schools", "elementary", "the", "of", "at"))


def measles_clusters():
    """Unvaccinated students by school in Spartanburg County and by district in Gaines County, with positions."""
    where = {}
    for survey in ("PRIVATESCH_1718", "PRIVATESCH_1920", "PRIVATESCH_2122", "PRIVATESCH_2324", "PUBLICSCH_2425"):  # newest wins
        query = urlencode({"where": "STATE='SC' AND NMCNTY LIKE 'Spartanburg%'", "outFields": "NAME,LAT,LON", "returnGeometry": "false", "f": "json"})
        for school in read_json(f"{NCES}/EDGE_GEOCODE_{survey}/MapServer/0/query?{query}")["features"]:
            where[plain(school["attributes"]["NAME"])] = (school["attributes"]["LON"], school["attributes"]["LAT"])
    df = pd.read_excel(f"{CLUSTERS}/SC_Spartanburg_Detailed_Calculations.xlsx", sheet_name="SC_1_All_Schools")
    df = df[pd.to_numeric(df["#"], errors="coerce").notna()]
    rows = [("Gaines", *g) for g in GAINES]
    for name, students, unvaccinated in zip(df["School Name"], df.Students, df.Unvaccinated):
        lon, lat = where.get(plain(FEDERAL_NAMES.get(name, name)), (None, None))
        rows.append(("Spartanburg", name, int(students), int(unvaccinated), lon, lat))
    return pd.DataFrame(rows, columns=["county", "place", "students", "unvaccinated", "longitude", "latitude"])


def measles_kindergarten():
    """Share of kindergartners with two MMR doses in 2025-26. CDC's "MMR (PAC)" rows, coverage that could be reached, are left out."""
    query = urlencode({"$where": "vaccine='MMR' and year_season='2025-26'", "$limit": 100})
    df = pd.DataFrame(read_json(f"https://data.cdc.gov/resource/ijqb-a7ye.json?{query}"))
    names = {**{name: fips for fips, name in FIPS.items()}, "District of Columbia": 11, "United States": 0}
    df = df[df.geography.isin(names)]
    out = pd.DataFrame({"state": df.geography, "fips": df.geography.map(names), "coverage": pd.to_numeric(df.coverage_estimate, errors="coerce"),
                        "kindergartners": pd.to_numeric(df.population_sample_size), "percent_surveyed": pd.to_numeric(df.percent_surveyed)})
    return out.sort_values("fips")


def county_outlines(codes):
    """The outer ring of each county, in degrees."""
    topo = read_json(ATLAS)
    scale, shift = np.array(topo["transform"]["scale"]), np.array(topo["transform"]["translate"])
    out = {}
    for g in topo["objects"]["counties"]["geometries"]:
        if g["id"] in codes:
            arcs = [np.cumsum(topo["arcs"][i if i >= 0 else ~i], axis=0) * scale + shift for i in arcs_of(g)]
            out[codes[g["id"]]] = np.concatenate([a if i >= 0 else a[::-1] for i, a in zip(arcs_of(g), arcs)]).round(4).tolist()
    return out


def main():
    counties, states, outline = atlas()
    (DATA / "us-places.json").write_text(json.dumps(state_places(states, outline), separators=(",", ":")))
    (DATA / "us-states.json").write_text(json.dumps(outline, separators=(",", ":")))
    (DATA / "measles-counties.json").write_text(json.dumps(county_outlines({48165: "Gaines", 45083: "Spartanburg"}), separators=(",", ":")))
    for name, df in {
        "measles_tycho_1928-2002.csv": tycho(states),
        "measles_jhu_county.csv": jhu(counties, states),
        "measles_kindergarten.csv": measles_kindergarten(),
        "measles_clusters.csv": measles_clusters(),
        "flu_percent_positive.csv": flu(),
        "flu_admissions.csv": flu_admissions(),
        "flu_ilinet.csv": ilinet(),
        "virginia_mobility_covid.csv": virginia(),
        "covid_india.csv": india(),
        "covid_variants_us.csv": variants(),
        "ebola_west_africa.csv": west_africa(),
        "ebola_drc_2026.csv": drc_2026(),
        "ebola_pace.csv": ebola_pace(),
    }.items():
        df.to_csv(DATA / name, index=False, lineterminator="\n")
        print(name, len(df))


if __name__ == "__main__":
    main()
