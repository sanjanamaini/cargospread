"""Run the four registered questions and the worked example. Writes results/metrics.json and results/tables/.

Run: python -m cargospread.analysis
"""
import json

import numpy as np
import pandas as pd

from cargospread import company, distance
from cargospread import fuelchain as fc
from cargospread import hedge
from cargospread.model import Ocean, Supplier, economics, lcl_break_even_rate
from cargospread.packing import Carton, fit
from cargospread.paths import CONFIG, MANUAL, PROCESSED, RESULTS, TABLES
from cargospread.stage import ROUTE_PATTERNS

ROUTES = list(ROUTE_PATTERNS)


def rnd(x, k=6):
    if isinstance(x, dict):
        return {a: rnd(b, k) for a, b in x.items()}
    if isinstance(x, list):
        return [rnd(b, k) for b in x]
    if isinstance(x, (float, np.floating)):
        return None if np.isnan(x) else round(float(x), k)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def chain_for(route, q1, q2, regime):
    return {"vlsfo_intercept": q2["intercept"], "vlsfo_slope": q2["slope"], "vlsfo_resid_sd": q2["fit_resid_sd"],
            "charge_intercept": q1[route][regime]["intercept"], "charge_slope": q1[route][regime]["slope"],
            "charge_resid_sd": q1[route][regime]["resid_sd"]}


def q3_fuel_share(q1, rc):
    rates = pd.read_csv(MANUAL / "freight_rates.csv", parse_dates=["period_start"])
    sur = pd.read_csv(MANUAL / "surcharges_2026.csv", parse_dates=["valid_from", "valid_to"])
    g = rc[rc.route == "gulf"].sort_values("effective_date")
    base_2025 = rates[(rates.route == "gulf") & (rates.period == "2025 average")].usd_per_40ft.iloc[0]
    fuel_2025 = g[g.effective_date.dt.year == 2025].dry40.mean()
    q2_2026_vlsfo = pd.read_csv(PROCESSED / "fuel_quarters.csv", parse_dates=["effective_date"]).set_index(
        "effective_date").loc["2026-04-01", "vlsfo_usd_t"]
    f4r = q1["gulf"]["BAF"]
    f4r_formula = f4r["intercept"] + f4r["slope"] * q2_2026_vlsfo

    war_charge = g[g.effective_date == "2026-07-01"].dry40.iloc[0]  # review window 11 February to 10 May 2026

    def in_force(df, day, route, kind):
        m = df[(df.route == route) & (df.kind == kind) & (df.valid_from <= day)
               & (df.valid_to.isna() | (df.valid_to >= day))]
        return float(m.dry40_usd.fillna(0).sum())

    out = []
    for _, r in rates[(rates.route == "gulf") & (rates.period != "2025 average")].iterrows():
        day = r.period_start + pd.Timedelta(days=14)
        charge = g[g.effective_date <= day].dry40.iloc[-1]
        ebs = in_force(sur, day, "gulf", "fuel")
        emergency = in_force(sur, day, "gulf", "non_fuel")
        jump = r.usd_per_40ft - base_2025
        variants = {
            "registered": (charge + ebs) - fuel_2025,
            "f4r_formula_instead_of_intra_gulf": (f4r_formula + ebs) - fuel_2025,
            "long_haul_ebs_400": (charge + 400) - fuel_2025,
            # the charge in force in April to June was set on fuel prices from before the war; the next one is not
            "fuel_at_war_prices": (war_charge + ebs) - fuel_2025,
            "fuel_at_war_prices_and_long_haul_ebs": (war_charge + 400) - fuel_2025,
        }
        share = {k: v / jump for k, v in variants.items()}
        reg = share["registered"]
        out.append({
            "month": r.period, "all_in_rate": r.usd_per_40ft, "rate_2025_avg": base_2025, "jump": jump,
            "fuel_charge_in_force": charge, "ebs_in_force": ebs, "fuel_charge_2025_avg": fuel_2025,
            "fuel_part_of_jump": variants["registered"], "fuel_share": reg,
            "fuel_share_sensitivity": share, "max_fuel_share_any_variant": max(share.values()),
            "non_fuel_emergency_in_force": emergency, "emergency_share_of_jump": emergency / jump,
            "rest_of_jump_market": jump - variants["registered"] - emergency,
            "verdict": "freight-market shock" if reg < 0.25 else ("partly fuel" if reg <= 0.60 else "mainly fuel"),
            "caveat": "Drewry calls its CFRI rates all-in spot rates but does not publish what the all-in figure contains",
        })
    return out


def worked_example(q1, q2, rc):
    cfg = json.loads((CONFIG / "example_supplier.json").read_text())
    c = cfg["carton"]
    carton = Carton(c["length_mm"], c["width_mm"], c["height_mm"], c["gross_kg"], c["upright_only"], c["max_layers"])
    ref = pd.read_csv(PROCESSED / "biscuit_price_reference.csv").set_index("partner")
    rates = pd.read_csv(MANUAL / "freight_rates.csv")
    sur = pd.read_csv(MANUAL / "surcharges_2026.csv")
    g = rc[rc.route == "gulf"].sort_values("effective_date")
    fuel_2025 = float(g[g.effective_date.dt.year == 2025].dry40.mean())
    full = fit(cfg["container"], carton)
    net = cfg["net_kg_per_carton"]["value"]
    fob = ref.loc["United Arab Emirates", "median_usd_per_kg"] * net
    truck, local, ins = cfg["truck_usd_per_container"]["value"], cfg["local_usd_per_container"]["value"], cfg["insurance_pct_of_cif"]["value"]
    r = lambda p: float(rates[(rates.route == "gulf") & (rates.period == p)].usd_per_40ft.iloc[0])
    price_ex_ins = fob + (r("2025 average") + truck + local) / full["max_cartons"]
    price = price_ex_ins / (1 - ins)
    s = Supplier(carton, net, price, cfg["cogs_share_of_fob"]["value"] * fob, cfg["container"], truck, local, ins)
    q2_charge = float(g[g.effective_date == "2026-04-01"].dry40.iloc[0])
    ebs = float(sur[(sur.route == "gulf") & (sur.kind == "fuel")].dry40_usd.iloc[0])
    efi = float(sur[(sur.route == "gulf") & (sur.charge.str.startswith("Emergency Freight"))].dry40_usd.iloc[0])
    scen = [
        Ocean(r("2025 average"), fuel_2025, 0, "2025 average"),
        Ocean(r("April 2026"), q2_charge + ebs, efi, "April 2026"),
        Ocean(r("June 2026"), q2_charge + ebs, efi, "June 2026"),
    ]
    rows = []
    for o in scen:
        for f in (1.0, 0.8, 0.6):
            n = int(round(full["max_cartons"] * f))
            e = economics(s, o, n)
            e["lcl_break_even_rate_per_rt"] = lcl_break_even_rate(s, o, n)
            rows.append(e)
    tab = pd.DataFrame(rows)
    tab.to_csv(TABLES / "worked_example_gulf.csv", index=False)

    min_margin = cfg["min_margin_pct_of_price"]["value"] * price
    brent = pd.read_csv(PROCESSED / "brent_daily.csv", parse_dates=["date"])
    wti = pd.read_csv(PROCESSED / "wti_futures.csv", parse_dates=["date"]).dropna()
    spot = float(brent.usd_per_barrel.iloc[-1])
    curve = float(wti.wti_c4.iloc[-1] / wti.wti_c1.iloc[-1])
    deals = {}
    for route in ("gulf", "us"):
        chain = chain_for(route, q1, q2, "FFF")
        other = r("2025 average") - fuel_2025 + truck + local if route == "gulf" else None
        if route == "us":
            continue  # no dated pre-crisis all-in rate for India to the US in the sources; the page takes the user's rate
        deals[route] = hedge.deal(spot, curve, chain, {
            "price": price, "cogs": s.cogs_per_carton, "min_margin": min_margin, "cartons": full["max_cartons"],
            "other_per_container": other, "insurance": ins * price})
        deals[route]["assumes"] = ("non-fuel ocean cost back at the 2025 average base rate; forward Brent = latest EIA Brent spot "
                                   "x (WTI futures contract 4 / contract 1); illustrative supplier inputs")
        deals[route]["fuel_headroom_multiple"] = deals[route]["supplier_max_price"] / deals[route]["expected_charge_at_forward"]
    lots = {}
    for route in ("gulf", "us"):
        bpc = hedge.barrels_per_container(chain_for(route, q1, q2, "FFF"))
        lots[route] = {"barrels_per_container": bpc,
                       **{k: {"containers_per_quarter_for_one_lot": v["barrels"] / bpc} for k, v in hedge.LOTS.items()}}
    return {
        "inputs": {"fob_per_carton": fob, "price_per_carton_cif": price, "cogs_per_carton": s.cogs_per_carton,
                   "min_margin_per_carton": min_margin, "max_cartons": full["max_cartons"],
                   "naive_volume_ratio": full["naive_volume_ratio"], "binding": full["binding"],
                   "volume_used": full["volume_used"], "fuel_charge_2025_avg": fuel_2025},
        "naive_overstates_by": full["naive_volume_ratio"] / full["max_cartons"] - 1,
        "table": tab.to_dict(orient="records"),
        "deal_today": deals, "spot_brent_date": str(brent.date.iloc[-1].date()), "wti_curve_c4_over_c1": curve,
        "lots": lots,
    }


def main():
    q, df = fc.load()
    rc = pd.read_csv(PROCESSED / "route_charges.csv", parse_dates=["effective_date"])
    q1 = {r: fc.q1_charge_formula(df, r) for r in ROUTES}
    for r in q1:  # residual spread of each regime fit, for the hedge chain
        for regime in ("BAF", "FFF"):
            t = df[(df.route == r) & (df.charge == regime)]
            f = fc.ols(t.vlsfo_usd_t, t.dry40)
            q1[r][regime]["resid_sd"] = float(np.std(f["resid"], ddof=2))
    q2 = fc.q2_crude_proxy(q)
    q4 = {r: {"registered": fc.q4_hedge(df, r), "without_method_change": fc.q4_hedge(df, r, exclude_switch=True)}
          for r in ROUTES}
    q3 = q3_fuel_share(q1, rc)
    ex = worked_example(q1, q2, rc)
    q5_table, q5 = distance.q5()
    q5_table.to_csv(TABLES / "q5_fuel_factor_vs_distance.csv", index=False)
    q6_loo, q6 = distance.q6(q5_table)
    q6_loo.to_csv(TABLES / "q6_leave_one_out.csv", index=False)
    bt7, q7 = company.q7(q2)
    bt7.to_csv(TABLES / "q7_maersk_backtest.csv", index=False)
    attr7 = company.attribution()
    attr7.to_csv(TABLES / "q7_maersk_attribution.csv", index=False)
    q7["sensitivities"] = company.sensitivities()
    check = pd.read_csv(TABLES / "sea_distance_check.csv")
    places = pd.read_csv(PROCESSED / "places.csv")
    metrics = {
        "data": {"fuel_quarters": int(len(q)), "notices_with_route_charges": int(rc.effective_date.nunique()),
                 "first_effective": str(q.effective_date.min().date()), "last_effective": str(q.effective_date.max().date()),
                 "brent_last_date": ex["spot_brent_date"]},
        "q1_charge_formula": q1, "q2_crude_proxy": q2, "q3_fuel_share_gulf": q3, "q4_hedge": q4,
        "q5_fuel_factor_vs_distance": q5,
        "q6_fuel_estimators": q6,
        "q7_maersk_forecast": q7,
        "sea_distance_check": {"n": int(len(check)), "within_5pct": int((~check.over_5pct).sum()),
                               "median_gap_pct": float(check.gap_pct.median()), "rows": check.to_dict(orient="records")},
        "places": {"n": int(len(places)), "wikidata": int((places.source == "Wikidata").sum()),
                   "max_gap_km_vs_unlocode": float(places.gap_km_vs_unlocode.max())},
        "worked_example": {k: v for k, v in ex.items() if k != "table"},
    }
    (RESULTS / "metrics.json").write_text(json.dumps(rnd(metrics), indent=1, default=str, allow_nan=False))
    pd.DataFrame(q2["test_rows"]).to_csv(TABLES / "q2_test_quarters.csv", index=False)
    pd.DataFrame([{k: v for k, v in r.items() if k != "fuel_share_sensitivity"} for r in q3]).to_csv(
        TABLES / "q3_fuel_share_gulf.csv", index=False)
    print(json.dumps(rnd({"q3": [(r["month"], r["jump"], r["fuel_part_of_jump"], r["fuel_share"], r["max_fuel_share_any_variant"], r["emergency_share_of_jump"]) for r in q3],
                          "deal": ex["deal_today"], "lots": ex["lots"], "inputs": ex["inputs"]}), indent=1, default=str, allow_nan=False))


if __name__ == "__main__":
    main()
