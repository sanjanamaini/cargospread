"""Write web/data.json (everything the tool page needs) and web/parity_cases.json (Python answers the
JavaScript engine must reproduce). Run after cargospread.analysis: python -m cargospread.export_web
"""
import json
import shutil

import numpy as np
import pandas as pd

from cargospread import hedge
from cargospread.analysis import chain_for, rnd
from cargospread.model import Ocean, Supplier, economics, lcl_break_even_rate
from cargospread.packing import Carton, containers, fit
from cargospread.paths import CONFIG, FIGURES, MANUAL, PROCESSED, RESULTS, TABLES, WEB

WEB_PATHS = 2000  # bootstrap paths shipped to the browser (the study itself uses 10,000)


def sea_matrix():
    d = pd.read_csv(PROCESSED / "sea_distances.csv")
    out = {}
    for routing, g in d.groupby("routing"):
        out[routing] = {a: {r.to: (None if pd.isna(r.sea_nm) else float(r.sea_nm)) for r in h.itertuples()}
                        for a, h in g.groupby("from")}
    return out


STUDY_ROUTES = {"AEJEA", "USNYC", "NLRTM", "ITGOA", "CNSHG", "ZADUR", "NGAPP", "KEMBA"}


def public_bundle(data, mult):
    """Results-only bundle for the public site (her rule 2026-12-19: tool, code and results public; data private).
    Allowlist: config, fitted results, findings and the study's own route results. Dropped: every raw or processed
    series, the full route library, road and place matrices, surcharge and rate tables, and anything from Yahoo."""
    keep = ["generated", "containers", "routes", "example", "lots", "q5", "q6", "sea_check", "wti_curve_ratio",
            "brent_spot", "latest_vlsfo", "q2_chain", "biscuit_price"]
    pub = {k: data[k] for k in keep}
    pub["findings"] = data["findings"]
    pub["mode"] = "public"
    # bootstrap: 199 percentiles per quarter ahead instead of the simulated paths
    qs = np.linspace(0.5, 99.5, 199)
    pub["multipliers"] = np.percentile(mult, qs, axis=0).round(5).tolist()
    lib = [r for r in data["route_library"] if r["from"] == "INNSA" and r["to"] in STUDY_ROUTES]
    pub["route_library"] = lib
    used = {"INNSA"} | STUDY_ROUTES | {"AEKLF"}
    pub["places"] = [{"code": p["code"], "name": p["name"], "kind": p["kind"], "role": p["role"]} for p in data["places"] if p["code"] in used]
    pub["road"] = [r for r in data["road"] if r["from"] == "AEKLF" and r["to"] == "AEJEA"]
    fa = data["fa"]["maersk"]
    pub["fa"] = {"maersk": {"q7": fa["q7"], "backtest": fa["backtest"], "attribution": fa["attribution"],
                            "latest": fa["quarters"][-1]}}
    return pub


def main():
    m = json.loads((RESULTS / "metrics.json").read_text())
    q1, q2 = m["q1_charge_formula"], m["q2_crude_proxy"]
    rc = pd.read_csv(PROCESSED / "route_charges.csv")
    fq = pd.read_csv(PROCESSED / "fuel_quarters.csv")
    rates = pd.read_csv(MANUAL / "freight_rates.csv")
    sur = pd.read_csv(MANUAL / "surcharges_2026.csv").fillna("")
    brent = pd.read_csv(PROCESSED / "brent_daily.csv", parse_dates=["date"])
    wti = pd.read_csv(PROCESSED / "wti_futures.csv", parse_dates=["date"]).dropna()
    ex = m["worked_example"]
    cfg = json.loads((CONFIG / "example_supplier.json").read_text())

    ROUTE_INFO = {
        "gulf": ("India to UAE (JNPT to Jebel Ali)", 200), "us": ("India to US East Coast (JNPT to New York)", 400),
        "europe_n": ("India to North Europe (JNPT to Rotterdam)", 400), "med": ("India to Mediterranean (JNPT to Genoa)", 400),
        "fareast": ("India to Far East (JNPT to Shanghai)", 400), "s_africa": ("India to South Africa (JNPT to Durban)", 400),
        "w_africa": ("India to West Africa (JNPT to Lagos)", 400), "e_africa": ("India to East Africa (JNPT to Mombasa)", 400),
    }
    chains = {r: chain_for(r, q1, q2, "FFF") for r in ROUTE_INFO}
    latest = {r: rc[rc.route == r].sort_values("effective_date").iloc[-1] for r in ROUTE_INFO}
    mult = hedge.bootstrap_multipliers(horizon=4, paths=WEB_PATHS)

    weekly = brent.set_index("date").usd_per_barrel.resample("W-FRI").mean().dropna()
    weekly = weekly[weekly.index >= "2023-01-01"]

    gulf_rows = {r["month"]: r for r in m["q3_fuel_share_gulf"]}
    q3_charge = lambda r: float(rc[(rc.route == r) & (rc.effective_date == "2026-07-01")].dry40.iloc[0])
    presets = {r: [] for r in ROUTE_INFO}
    presets["gulf"] = [
        {"id": "2025", "label": "2025 average", "all_in": float(rates[(rates.route == "gulf") & (rates.period == "2025 average")].usd_per_40ft.iloc[0]),
         "fuel": ex["inputs"]["fuel_charge_2025_avg"], "emergency": 0.0},
        {"id": "apr26", "label": "April 2026 (Hormuz)", "all_in": gulf_rows["April 2026"]["all_in_rate"],
         "fuel": gulf_rows["April 2026"]["fuel_charge_in_force"] + gulf_rows["April 2026"]["ebs_in_force"],
         "emergency": gulf_rows["April 2026"]["non_fuel_emergency_in_force"]},
        {"id": "jun26", "label": "June 2026 (Hormuz)", "all_in": gulf_rows["June 2026"]["all_in_rate"],
         "fuel": gulf_rows["June 2026"]["fuel_charge_in_force"] + gulf_rows["June 2026"]["ebs_in_force"],
         "emergency": gulf_rows["June 2026"]["non_fuel_emergency_in_force"]},
    ]
    presets["us"] = [{"id": "jul26", "label": "July 2026 (first half)", "all_in": float(rates[rates.route == "us"].usd_per_40ft.iloc[0]),
                      "fuel": q3_charge("us") + 400.0, "emergency": 0.0}]
    presets["med"] = [{"id": "jul26", "label": "July 2026 (first half)", "all_in": float(rates[rates.route == "med"].usd_per_40ft.iloc[0]),
                       "fuel": q3_charge("med") + 400.0, "emergency": 0.0}]

    data = {
        "generated": pd.Timestamp.today().strftime("%Y-%m-%d"),
        "containers": containers(),
        "routes": {r: {"name": ROUTE_INFO[r][0], "maersk_trade_2026": latest[r].trade,
                       "latest_charge": {"effective": latest[r].effective_date, "dry20": latest[r].dry20, "dry40": latest[r].dry40},
                       "ebs40": ROUTE_INFO[r][1], "chain": chains[r], "presets": presets[r]} for r in ROUTE_INFO},
        "charges_history": rc[["route", "effective_date", "charge", "dry20", "dry40"]].to_dict(orient="records"),
        "fuel_quarters": fq[["effective_date", "review_from", "review_to", "vlsfo_usd_t", "lsmgo_usd_t", "brent_window_avg"]].to_dict(orient="records"),
        "brent_weekly": [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in weekly.items()],
        "brent_spot": {"date": brent.date.iloc[-1].strftime("%Y-%m-%d"), "usd": float(brent.usd_per_barrel.iloc[-1])},
        "wti_curve_ratio": float(wti.wti_c4.iloc[-1] / wti.wti_c1.iloc[-1]),
        "multipliers": np.round(mult, 5).tolist(),
        "lots": hedge.LOTS,
        "surcharges_2026": sur.to_dict(orient="records"),
        "freight_rates": rates.drop(columns=["quote"]).to_dict(orient="records"),
        "example": {"carton": cfg["carton"], "net_kg": cfg["net_kg_per_carton"]["value"], "inputs": ex["inputs"],
                    "truck": cfg["truck_usd_per_container"]["value"], "local": cfg["local_usd_per_container"]["value"],
                    "insurance_pct": cfg["insurance_pct_of_cif"]["value"],
                    "min_margin_pct": cfg["min_margin_pct_of_price"]["value"],
                    "containers_per_quarter": cfg["containers_per_quarter"]["value"]},
        "findings": {"q1": q1, "q2": {k: v for k, v in q2.items()}, "q3": m["q3_fuel_share_gulf"], "q4": m["q4_hedge"],
                     "lots": ex["lots"], "naive_overstates_by": ex["naive_overstates_by"]},
        "biscuit_price": pd.read_csv(PROCESSED / "biscuit_price_reference.csv").to_dict(orient="records"),
        "places": pd.read_csv(PROCESSED / "places.csv")[["code", "name", "kind", "role", "lat", "lon", "source"]].to_dict(orient="records"),
        "sea": sea_matrix(),
        "q5": m["q5_fuel_factor_vs_distance"],
        "q6": m["q6_fuel_estimators"],
        "fa": {"maersk": {"q7": m["q7_maersk_forecast"],
                          "backtest": pd.read_csv(TABLES / "q7_maersk_backtest.csv").to_dict(orient="records"),
                          "attribution": pd.read_csv(TABLES / "q7_maersk_attribution.csv").to_dict(orient="records"),
                          "quarters": pd.read_csv(PROCESSED / "maersk_quarterly.csv").drop(columns="source_file").to_dict(orient="records")}},
        "route_library": pd.read_csv(PROCESSED / "sea_routes.csv")[["route_id", "from", "to", "variant", "description", "sea_nm", "road_km"]]
                         .to_dict(orient="records"),
        "road": pd.read_csv(PROCESSED / "road_distances.csv")[["from", "to", "road_km", "straight_km"]].to_dict(orient="records"),
        "sea_check": m["sea_distance_check"],
        "latest_vlsfo": {"effective": str(fq.effective_date.iloc[-1]), "usd_t": float(fq.vlsfo_usd_t.iloc[-1])},
        "q2_chain": {"intercept": q2["intercept"], "slope": q2["slope"]},
    }
    (WEB / "data.json").write_text(json.dumps(rnd(data, 5), separators=(",", ":"), default=str, allow_nan=False))
    pub = public_bundle(data, mult)
    (WEB / "data.public.json").write_text(json.dumps(rnd(pub, 5), separators=(",", ":"), default=str, allow_nan=False))

    # parity cases: deterministic outputs the JavaScript engine must match
    cases = []
    for dims, kg, up, layers, box in [((400, 300, 250), 7.0, True, None, "40DRY"), ((400, 300, 250), 7.0, True, 6, "20DRY"),
                                       ((610, 380, 290), 5.0, False, None, "40HDRY"), ((400, 300, 250), 40.0, True, None, "20DRY"),
                                       ((455, 355, 228), 9.5, True, 8, "40DRY")]:
        c = Carton(*dims, kg, up, layers)
        f = fit(box, c)
        s = Supplier(c, 6.0, 13.0, 10.9, box, 250, 40, 0.002)
        o = Ocean(5609, 297, 3000)
        n = max(1, int(f["max_cartons"] * 0.7))
        e = economics(s, o, n)
        cases.append({"carton": {"length_mm": dims[0], "width_mm": dims[1], "height_mm": dims[2], "gross_kg": kg,
                                 "upright_only": up, "max_layers": layers}, "container": box,
                      "fit": {k: f[k] for k in ("max_cartons", "by_space", "by_weight", "binding", "naive_volume_ratio")},
                      "economics_input": {"price": 13.0, "cogs": 10.9, "truck": 250, "local": 40, "insurance_pct": 0.002,
                                          "all_in": 5609, "fuel": 297, "emergency": 3000, "cartons_loaded": n},
                      "margin_per_carton": e["margin_per_carton"], "lcl_break_even": lcl_break_even_rate(s, o, n)})
    for r in ("gulf", "us"):
        ch = chains[r]
        cases.append({"chain_route": r, "brent": [60, 85, 110],
                      "charge": [float(hedge.charge_from_brent(b, ch)) for b in (60, 85, 110)],
                      "trader_min_at_85": hedge.trader_min_price(85.0, ch),
                      "barrels_per_container": hedge.barrels_per_container(ch),
                      "supplier_max": hedge.supplier_max_price(13.0, 10.9, 0.65, 1890, 860.0, 0.026)})
    from cargospread.distance import estimate_fuel_charge
    fit6 = m["q6_fuel_estimators"]["adopted_fit"]
    cases.append({"q5_estimate": [{"nm": nm, "vlsfo": 600.0, "usd": estimate_fuel_charge(nm, 600.0, fit6)} for nm in (1194.1, 6398.7, 8188.1)]})
    (WEB / "parity_cases.json").write_text(json.dumps(rnd(cases, 8), indent=1))
    fig_dir = WEB / "fig"
    fig_dir.mkdir(exist_ok=True)
    for name in ("01_where_the_jump_came_from.png", "02_margin_by_fill.png", "03_crude_vs_ship_fuel.png", "04_fuel_vs_distance.png"):
        shutil.copyfile(FIGURES / name, fig_dir / name)
    print("web/data.json", round((WEB / "data.json").stat().st_size / 1024), "KB;", len(cases), "parity cases")


if __name__ == "__main__":
    main()
