import json

import pandas as pd

from cargospread.paths import PROCESSED, RESULTS, TABLES


def test_sea_never_shorter_than_great_circle():
    d = pd.read_csv(PROCESSED / "sea_distances.csv").dropna()
    assert (d.sea_nm >= d.great_circle_nm * 0.999).all()


def test_around_africa_never_shorter_than_suez():
    d = pd.read_csv(PROCESSED / "sea_distances.csv").pivot_table(index=["from", "to"], columns="routing", values="sea_nm").dropna()
    assert (d.around_africa >= d.suez - 0.1).all()


def test_only_red_sea_ports_lose_the_route_around_africa():
    d = pd.read_csv(PROCESSED / "sea_distances.csv")
    gone = d[d.sea_nm.isna()]
    assert set(gone.routing) == {"around_africa"}
    assert all("SAJED" in (a, b) for a, b in zip(gone["from"], gone["to"]))


def test_places_agree_with_unlocode():
    p = pd.read_csv(PROCESSED / "places.csv")
    assert p.gap_km_vs_unlocode.dropna().max() <= 25
    assert not p.wikidata_label.fillna("").str.contains("airport", case=False).any()


def test_distance_check_recorded():
    m = json.loads((RESULTS / "metrics.json").read_text())
    c = pd.read_csv(TABLES / "sea_distance_check.csv")
    assert m["sea_distance_check"]["within_5pct"] == int((~c.over_5pct).sum())
    assert m["q5_fuel_factor_vs_distance"]["n"] == 12
