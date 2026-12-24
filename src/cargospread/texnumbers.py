"""Write report/numbers.tex: every number the walkthrough guide quotes, formatted from the results files.

In LaTeX, \\V{key} prints a number and an unknown key stops the build. Run: python -m cargospread.texnumbers
"""
import json

import pandas as pd

from cargospread.paths import PROCESSED, RESULTS, ROOT, TABLES


def usd(x, d=0):
    return ("-" if x < 0 else "") + rf"\${abs(x):,.{d}f}"


def pct(x, d=0):
    return rf"{x * 100:.{d}f}\%"


def main():
    m = json.loads((RESULTS / "metrics.json").read_text())
    apr, jun = m["q3_fuel_share_gulf"]
    q1, q2, q4, q5, q6, q7 = (m[k] for k in ["q1_charge_formula", "q2_crude_proxy", "q4_hedge", "q5_fuel_factor_vs_distance",
                                             "q6_fuel_estimators", "q7_maersk_forecast"])
    ex, chk, s7 = m["worked_example"], m["sea_distance_check"], q7["sensitivities"]
    v = {}
    for k, r in (("apr", apr), ("jun", jun)):
        s = r["fuel_share_sensitivity"]
        v |= {f"{k}.rate": usd(r["all_in_rate"]), f"{k}.jump": usd(r["jump"]), f"{k}.share": pct(r["fuel_share"], 1),
              f"{k}.emerg.share": pct(r["emergency_share_of_jump"]), f"{k}.war": pct(s["fuel_at_war_prices"], 1),
              f"{k}.worst": pct(r["max_fuel_share_any_variant"], 1), f"{k}.ebs400": pct(s["long_haul_ebs_400"], 1)}
    v |= {"rate25": usd(apr["rate_2025_avg"]), "fuel25": usd(apr["fuel_charge_2025_avg"], 2), "fuelpart": usd(apr["fuel_part_of_jump"], 2),
          "charge26": usd(apr["fuel_charge_in_force"]), "ebs": usd(apr["ebs_in_force"]), "emerg": usd(apr["non_fuel_emergency_in_force"]),
          "rest": usd(apr["rest_of_jump_market"])}
    i, t = ex["inputs"], pd.read_csv(TABLES / "worked_example_gulf.csv")
    row = lambda sc, f: t[(t.scenario == sc) & (t.fill.round(2) == f)].iloc[0]
    v |= {"cartons": f"{i['max_cartons']:,}", "naive": f"{i['naive_volume_ratio']:,}", "naive.pct": pct(ex["naive_overstates_by"]),
          "price": usd(i["price_per_carton_cif"], 2), "cogs": usd(i["cogs_per_carton"], 2)}
    for k, sc in (("n", "2025 average"), ("a", "April 2026")):
        for f in (1.0, 0.6):
            r = row(sc, f)
            key = f"{k}{int(f * 100)}"
            v |= {f"{key}.margin": usd(r.margin_per_carton, 2), f"{key}.freight": usd(r.freight_per_carton, 2),
                  f"{key}.cartons": f"{int(r.cartons_loaded):,}", f"{key}.pct": pct(r.margin_pct_of_price, 1)}
    w = max(q2["test_rows"], key=lambda r: r["abs_pct_error"])
    f = q2["test_rows"][0]
    v |= {"q2.a": f"{q2['intercept']:.2f}", "q2.b": f"{q2['slope']:.2f}", "q2.r2": f"{q2['fit_r2']:.2f}", "q2.n": q2["fit_n"], "q2.t": q2["test_n"],
          "q2.err": pct(q2["test_mape"], 1), "q2.worst": pct(w["abs_pct_error"], 1), "q2.ex.brent": usd(f["brent_window_avg"], 2),
          "q2.ex.pred": usd(f["vlsfo_predicted"]), "q2.ex.act": usd(f["vlsfo_actual"]), "q2.ex.err": pct(f["abs_pct_error"], 1)}
    v |= {"q1.us.lo": f"{q1['us']['BAF']['ratio_min']:.3f}", "q1.us.hi": f"{q1['us']['BAF']['ratio_max']:.3f}",
          "q1.us.err": usd(q1["us"]["all"]["max_abs_error"]), "q1.g.slope": f"{q1['gulf']['FFF']['slope']:.4f}"}
    for r, x in q4.items():
        v[f"q4.{r}"] = pct(x["registered"]["effectiveness_r2"], 1 if r == "us" else 0)
        v[f"q4.{r}.wo"] = pct(x["without_method_change"]["effectiveness_r2"])
    wo = [x["without_method_change"]["effectiveness_r2"] for x in q4.values()]
    g = q4["gulf"]["registered"]
    v |= {"q4.lo": pct(g["effectiveness_90"][0]), "q4.hi": pct(g["effectiveness_90"][1]), "q4.n": g["n_changes"], "q4.min": pct(min(wo)), "q4.max": pct(max(wo)),
          "q4.pass": sum(x["registered"]["effectiveness_r2"] >= 0.8 for x in q4.values()), "q4.routes": len(q4)}
    lot, d = ex["lots"], ex["deal_today"]["gulf"]
    v |= {"bbl.g": f"{lot['gulf']['barrels_per_container']:.2f}", "bbl.us": f"{lot['us']['barrels_per_container']:.2f}",
          "lot.g": f"{lot['gulf']['ICE Brent futures']['containers_per_quarter_for_one_lot']:.0f}",
          "lot.us": f"{lot['us']['ICE Brent futures']['containers_per_quarter_for_one_lot']:.0f}",
          "deal.exp": usd(d["expected_charge_at_forward"], 2), "deal.sd": usd(d["residual_sd_per_container"], 2), "deal.min": usd(d["trader_min_price"], 2)}
    sea = pd.read_csv(PROCESSED / "sea_routes.csv").set_index("route_id")
    for r in ("nsa_nyc_a", "nsa_nyc_b", "nsa_nyc_c", "nsa_jea_a", "nsa_jea_b"):
        v[f"nm.{r[4:].replace('_', '')}"] = f"{int(sea.loc[r].sea_nm + 0.5):,}"
    lib = len(sea)
    fuel = pd.read_csv(PROCESSED / "fuel_quarters.csv").iloc[-1].vlsfo_usd_t
    g_nm, k = sea.loc["nsa_jea_a"].sea_nm / 1000, q6["adopted_fit"]["per_1000nm_t"]
    old = q5["intercept_t"] + q5["slope_t_per_1000nm"] * g_nm
    rc = pd.read_csv(PROCESSED / "route_charges.csv")
    actual = rc[rc.route == "gulf"].sort_values("effective_date").iloc[-1].dry40
    v |= {"lib": lib, "road": f"{sea.loc['nsa_jea_b'].road_km:.0f}", "chk.ok": chk["within_5pct"], "chk.n": chk["n"], "chk.gap": pct(chk["median_gap_pct"] / 100, 1),
          "q5.r2": pct(q5["r2"]), "q5.a": f"{q5['intercept_t']:.2f}", "q5.b": f"{q5['slope_t_per_1000nm']:.3f}", "q5.n": q5["n"],
          "q5.lo": f"{q5['range_t_per_40ft_per_1000nm'][0]:.2f}", "q5.hi": f"{q5['range_t_per_40ft_per_1000nm'][1]:.2f}",
          "q6.k": f"{k:.3f}", "q6.new": pct(q6["mean_ape"]["M2_median_per_mile"]), "q6.old": pct(q6["mean_ape"]["M0_line"]),
          "q6.g.new": pct(q6["gulf_ape"]["M2_median_per_mile"]), "q6.g.old": pct(q6["gulf_ape"]["M0_line"]),
          "g.old": usd(old * fuel), "g.new": usd(k * g_nm * fuel), "g.act": usd(actual), "fuel.now": usd(fuel, 2),
          "g.old.t": f"{old:.2f}", "g.new.t": f"{k * g_nm:.3f}", "g.nm": f"{g_nm:.3f}"}
    a = pd.read_csv(TABLES / "q7_maersk_attribution.csv").set_index("quarter")
    c = s7["implied_fuel_fee_coverage_range"]
    v |= {"q7.m": usd(q7["mae_usd_m"]["unit_economics"]), "q7.naive": usd(q7["mae_usd_m"]["naive_last_quarter"]),
          "q7.year": usd(q7["mae_usd_m"]["same_quarter_last_year"]), "q7.n": q7["n_common"],
          "q7.rate": f"{s7['model_usd_bn']['freight_rate']:.2f}", "q7.rate.g": s7["guidance_usd_bn"]["freight_rate"],
          "q7.vol": f"{s7['model_usd_bn']['volume']:.2f}", "q7.vol.g": s7["guidance_usd_bn"]["volume"],
          "q7.fuel": f"{s7['model_usd_bn']['bunker_price_gross']:.2f}", "q7.fuel.g": s7["guidance_usd_bn"]["bunker_price"],
          "q7.cov.lo": pct(c[0]), "q7.cov.hi": pct(c[1]), "q7.q2.change": usd(a.loc["2026Q2", "change"]), "q7.q2.rate": usd(a.loc["2026Q2", "freight_rate"]),
          "q7.q2.fuel": usd(a.loc["2026Q2", "bunker_price"]), "q7.q3.change": usd(a.loc["2026Q3", "change"]), "q7.q3.rate": usd(a.loc["2026Q3", "freight_rate"])}
    out = ["% generated from results/ by python -m cargospread.texnumbers; do not edit", r"\makeatletter",
           r"\newcommand{\V}[1]{\ifcsname v@#1\endcsname\csname v@#1\endcsname\else\PackageError{numbers}{No number #1}{Check texnumbers.py}\fi}", r"\makeatother"]
    out += [rf"\expandafter\def\csname v@{k}\endcsname{{{x}}}" for k, x in v.items()]
    (ROOT / "report").mkdir(exist_ok=True)
    (ROOT / "report" / "numbers.tex").write_text("\n".join(out) + "\n")
    print(len(v), "numbers")


if __name__ == "__main__":
    main()
