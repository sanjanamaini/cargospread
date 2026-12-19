import json

import numpy as np
import pandas as pd
import pytest

from cargospread import hedge
from cargospread.fuelchain import ols
from cargospread.model import Ocean, Supplier, break_even_fill, economics, lcl_break_even_rate
from cargospread.packing import Carton, fit
from cargospread.parse_maersk import effective, number, window
from cargospread.paths import MANUAL, PROCESSED, RESULTS


def test_number_formats():
    assert number("509,82") == 509.82
    assert number("1157.90") == 1157.9
    assert number("1,157.90") == 1157.9
    assert number("382 USD") == 382
    assert number("USD 3,000") == 3000


def test_review_window_crosses_year():
    eff = effective("01-Apr-24")
    fr, to = window("26 Nov", "25 Feb", eff)
    assert str(fr) == "2023-11-26" and str(to) == "2024-02-25"


def test_exact_fit_single_block():
    # 12032 / 400 = 30 rows, 2350 / 300 = 7 across, 2393 / 250 = 9 high
    r = fit("40DRY", Carton(400, 300, 250, 7.0))
    assert r["by_space"] >= 30 * 7 * 9
    assert r["binding"] == "space"
    assert r["naive_volume_ratio"] > r["max_cartons"]


def test_weight_binds_for_heavy_cartons():
    r = fit("20DRY", Carton(400, 300, 250, 40.0))
    assert r["binding"] == "weight"
    assert r["max_cartons"] == 28200 // 40


def test_upright_never_beats_free_rotation():
    up = fit("40DRY", Carton(610, 380, 290, 5.0, upright_only=True))["by_space"]
    free = fit("40DRY", Carton(610, 380, 290, 5.0, upright_only=False))["by_space"]
    assert free >= up


def test_stack_limit_caps_layers():
    r = fit("40DRY", Carton(400, 300, 250, 7.0, max_layers=6))
    assert r["by_space"] == 30 * 7 * 6


def test_economics_identity():
    s = Supplier(Carton(400, 300, 250, 7.0), 6.0, 13.0, 11.0, truck_usd=250)
    o = Ocean(800, 120, 0, "x")
    e = economics(s, o, 1000)
    assert e["margin_per_carton"] * 1000 == pytest.approx(13.0 * 1000 - 11.0 * 1000 - 800 - 250)
    assert e["base_per_container"] == 680


def test_lcl_break_even_round_trip():
    s = Supplier(Carton(400, 300, 250, 7.0), 6.0, 13.0, 11.0)
    o = Ocean(734, 124, 0)
    n = 1000
    rate = lcl_break_even_rate(s, o, n)
    full = fit("40DRY", s.carton)["max_cartons"]
    assert break_even_fill(s, o, rate) == pytest.approx(n / full, abs=1e-9)


def test_ols_recovers_line():
    x = np.arange(10.0)
    f = ols(x, 3 + 2 * x)
    assert f["slope"] == pytest.approx(2) and f["intercept"] == pytest.approx(3) and f["r2"] == pytest.approx(1)


@pytest.mark.needs_data
def test_bootstrap_is_deterministic_and_positive():
    a = hedge.bootstrap_multipliers(horizon=4, paths=500)
    b = hedge.bootstrap_multipliers(horizon=4, paths=500)
    assert np.array_equal(a, b) and (a > 0).all()


@pytest.mark.needs_data
def test_q3_fuel_part_recomputed_from_sources():
    m = json.loads((RESULTS / "metrics.json").read_text())
    rc = pd.read_csv(PROCESSED / "route_charges.csv", parse_dates=["effective_date"])
    g = rc[rc.route == "gulf"]
    fuel_2025 = g[g.effective_date.dt.year == 2025].dry40.mean()
    q2_2026 = g[g.effective_date == "2026-04-01"].dry40.iloc[0]
    sur = pd.read_csv(MANUAL / "surcharges_2026.csv")
    ebs = sur[(sur.route == "gulf") & (sur.kind == "fuel")].dry40_usd.iloc[0]
    rates = pd.read_csv(MANUAL / "freight_rates.csv").set_index(["route", "period"]).usd_per_40ft
    april = m["q3_fuel_share_gulf"][0]
    assert april["month"] == "April 2026"
    assert april["fuel_part_of_jump"] == pytest.approx(q2_2026 + ebs - fuel_2025, abs=0.01)
    jump = rates[("gulf", "April 2026")] - rates[("gulf", "2025 average")]
    assert april["fuel_share"] == pytest.approx((q2_2026 + ebs - fuel_2025) / jump, abs=1e-4)


@pytest.mark.needs_data
def test_route_charges_one_per_quarter():
    rc = pd.read_csv(PROCESSED / "route_charges.csv")
    assert not rc.duplicated(["route", "effective_date"]).any()
    assert set(rc.route) == {"gulf", "us", "europe_n", "med", "fareast", "s_africa", "w_africa", "e_africa"}
    assert (rc.groupby("route").size() == 15).all()
