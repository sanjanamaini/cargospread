import json
import re

import pandas as pd

from cargospread.paths import PROCESSED, RESULTS


def test_route_ids_unique_and_well_formed():
    r = pd.read_csv(PROCESSED / "sea_routes.csv")
    assert r.route_id.is_unique
    assert r.route_id.str.fullmatch(r"[a-z]{3}_[a-z]{3}_[a-d]").all()
    assert (r.groupby(["from", "to"]).variant.min() == "a").all()


def test_variants_follow_the_rules():
    r = pd.read_csv(PROCESSED / "sea_routes.csv")
    a = r[r.variant == "a"].set_index(["from", "to"]).sea_nm
    for row in r[r.description.str.startswith("through the Panama")].itertuples():
        assert row.sea_nm <= 2 * a[(row._2, row.to)] + 0.1
    lb = r[r.description.str.startswith("2026 landbridge")]
    assert set(lb.to) == {"AEJEA"} and (lb.road_km > 0).all()
    assert "nsa_nyc_a" in set(r.route_id) and "nsa_nyc_b" in set(r.route_id)


def test_road_distances_sane():
    d = pd.read_csv(PROCESSED / "road_distances.csv").dropna(subset=["road_km"])
    assert (d.road_km >= d.straight_km).all() and (d.ratio <= 1.8).all()


def test_q6_adopts_by_the_rule():
    q6 = json.loads((RESULTS / "metrics.json").read_text())["q6_fuel_estimators"]
    best = min(q6["mean_ape"], key=q6["mean_ape"].get)
    expect = best if q6["mean_ape"]["M0_line"] - q6["mean_ape"][best] >= 0.05 else "M0_line"
    assert q6["adopted"] == expect
