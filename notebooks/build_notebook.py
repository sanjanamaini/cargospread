"""Build notebooks/walkthrough.ipynb: the study in order, every key number recomputed and checked against
results/metrics.json. `make notebook` builds and executes it."""
from pathlib import Path

import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s))
code = lambda s: cells.append(nbf.v4.new_code_cell(s))

md("""# Container fuel hedge: walkthrough

What oil does to an Indian exporter's cost per carton, and what a fixed fuel price is worth to the exporter and to the trader who sells it. Every number below is recomputed from `data/processed/` and checked against `results/metrics.json`. Rules for each test: `PREREGISTRATION.md`.""")
code("""from IPython.display import display
import json, sys
from pathlib import Path
ROOT = Path.cwd().parent
sys.path.insert(0, str(ROOT / "src"))
import numpy as np, pandas as pd
from cargospread import fuelchain as fc, hedge
from cargospread.packing import Carton, fit
M = json.loads((ROOT / "results" / "metrics.json").read_text())
close = lambda a, b, tol=1e-4: abs(a - b) <= tol * max(1, abs(b))""")

md("""## 1. The data: Maersk's quarterly fuel charge

Each notice gives the ship-fuel price (VLSFO) Maersk used, the review window behind it, and the charge per container. Beside it: the Brent average over the same window, from EIA.""")
code("""q, df = fc.load()
q[["effective_date", "review_from", "review_to", "vlsfo_usd_t", "lsmgo_usd_t", "brent_window_avg"]]""")
code("""rc = pd.read_csv(ROOT / "data/processed/route_charges.csv")
rc.pivot(index="effective_date", columns="route", values="dry40")""")

md("""## 2. Q1: is the charge a formula of the ship-fuel price?

Registered test: one line per route across every notice; the formula holds if the largest error is at most 5 USD per container.""")
code("""for r in ("gulf", "us"):
    o = fc.q1_charge_formula(df, r)
    print(r, "all notices: max error", round(o["all"]["max_abs_error"], 1), "holds:", o["all"]["formula_holds"],
          "| 2023-25 ratio", round(o["BAF"]["ratio_min"], 3), "to", round(o["BAF"]["ratio_max"], 3))
    assert close(o["all"]["max_abs_error"], M["q1_charge_formula"][r]["all"]["max_abs_error"])""")

md("""## 3. Q2: can crude oil stand in for ship fuel?

Fit on the 13 quarters whose review window ended before 25 February 2026, test on the war quarters. Bar: mean absolute error of at most 10% means usable.""")
code("""q2 = fc.q2_crude_proxy(q)
print("fit n", q2["fit_n"], "R2", round(q2["fit_r2"], 3), "slope", round(q2["slope"], 2), "USD a tonne per USD a barrel")
print("test n", q2["test_n"], "mean error", round(q2["test_mape"] * 100, 1), "% ->", q2["verdict"])
assert close(q2["test_mape"], M["q2_crude_proxy"]["test_mape"]) and q2["verdict"] == M["q2_crude_proxy"]["verdict"]
pd.DataFrame(q2["test_rows"])""")

md("""## 4. Q3: how much of the 2026 Gulf jump was fuel?

Fuel part = fuel charge in force + Emergency Bunker Surcharge - the 2025 average fuel charge. Total jump = Drewry all-in rate - the 2025 average of 734 USD.""")
code("""g = rc[rc.route == "gulf"]
fuel_2025 = g[g.effective_date.str.startswith("2025")].dry40.mean()
q2_2026 = g[g.effective_date == "2026-04-01"].dry40.iloc[0]
fuel_part = q2_2026 + 200 - fuel_2025
for month, rate in (("April 2026", 6216), ("June 2026", 5609)):
    share = fuel_part / (rate - 734)
    print(month, "jump", rate - 734, "fuel part", round(fuel_part, 2), "share", round(share * 100, 1), "%")
a = M["q3_fuel_share_gulf"][0]
assert close(fuel_part, a["fuel_part_of_jump"]) and close(fuel_part / (6216 - 734), a["fuel_share"]) and a["verdict"] == "freight-market shock"
print("Hormuz emergency increase share of the April jump:", round(a["emergency_share_of_jump"] * 100, 1), "%")""")

md("""## 5. Q4: how well does an oil hedge follow the charge?

R squared of quarter-to-quarter changes in the charge on changes in the Brent window average; bootstrap 90% interval.""")
code("""for r in ("gulf", "us"):
    o = fc.q4_hedge(df, r)
    print(r, "n", o["n_changes"], "ratio", round(o["hedge_ratio_usd_per_container_per_usd_bbl"], 2),
          "effectiveness", round(o["effectiveness_r2"], 3), "90%", [round(x, 2) for x in o["effectiveness_90"]], "->", o["verdict"])
    assert close(o["effectiveness_r2"], M["q4_hedge"][r]["registered"]["effectiveness_r2"])""")

md("""## 6. The engine: cartons, fill and the deal

A 40 x 30 x 25 cm biscuit carton of 7 kg in a 40ft container, then the worked example from `config/example_supplier.json` (illustrative inputs).""")
code("""f = fit("40DRY", Carton(400, 300, 250, 7.0))
print(f)
assert f["max_cartons"] == M["worked_example"]["inputs"]["max_cartons"]
t = pd.read_csv(ROOT / "results/tables/worked_example_gulf.csv")
t[["scenario", "fill", "ocean_per_container", "fuel_per_container", "emergency_per_container", "freight_per_carton", "margin_per_carton"]].round(3)""")
code("""lots = M["worked_example"]["lots"]
for r in ("gulf", "us"):
    print(r, round(lots[r]["barrels_per_container"], 2), "barrels per 40ft a quarter;",
          round(lots[r]["ICE Brent futures"]["containers_per_quarter_for_one_lot"]), "containers fill one ICE Brent contract")
M["worked_example"]["deal_today"]""")

md("""## 7. Distances and Q5

Places from Wikidata (checked against UN/LOCODE), sea distances over Eurostat's sea-lane network, checked against NGA Pub. 151. Q5: does Maersk's fuel charge follow distance?""")
code("""places = pd.read_csv(ROOT / "data/processed/places.csv")
print(len(places), "places; largest gap to UN/LOCODE", places.gap_km_vs_unlocode.max(), "km")
sea = pd.read_csv(ROOT / "data/processed/sea_distances.csv").set_index(["from", "to", "routing"]).sea_nm
for a, b in (("INNSA", "AEJEA"), ("INNSA", "AEKLF"), ("INNSA", "NLRTM"), ("INNSA", "USNYC")):
    print(a, "->", b, sea[(a, b, "suez")], "nm via Suez;", sea[(a, b, "around_africa")], "nm around Africa")
pd.read_csv(ROOT / "results/tables/sea_distance_check.csv")""")
code("""from cargospread.distance import q5
t5, s5 = q5()
print("n", s5["n"], "R2", round(s5["r2"], 3), "->", s5["verdict"], "| around Africa R2", round(s5["around_africa"]["r2"], 3))
assert close(s5["r2"], M["q5_fuel_factor_vs_distance"]["r2"]) and s5["verdict"] == M["q5_fuel_factor_vs_distance"]["verdict"]
t5[["trade", "destination", "charge_40", "factor_t_per_40ft", "sea_nm_suez", "t_per_40ft_per_1000nm"]].round(3)""")

code("""from cargospread.distance import q6
loo6, s6 = q6(t5)
print({k: round(v, 3) for k, v in s6["mean_ape"].items()}, "-> adopted", s6["adopted"])
assert s6["adopted"] == M["q6_fuel_estimators"]["adopted"]
routes = pd.read_csv(ROOT / "data/processed/sea_routes.csv")
print(len(routes), "labelled routes")
routes[routes.route_id.str.startswith(("nsa_nyc", "nsa_jea"))]""")
code("""road = pd.read_csv(ROOT / "data/processed/road_distances.csv")
print(len(road), "road pairs; road / straight line between", road.ratio.min(), "and", road.ratio.max())
road[road["from"].isin(["INPNQ", "INTKD", "AEKLF"]) & road["to"].isin(["INNSA", "INMUN", "AEJEA"])]""")
code("""pd.DataFrame({r: {"Q4 effectiveness": v["registered"]["effectiveness_r2"], "without the method change": v["without_method_change"]["effectiveness_r2"]}
              for r, v in M["q4_hedge"].items()}).T.round(3)""")

md("""## 8. Q7: Maersk Ocean EBITDA from unit economics""")
code("""from cargospread import company
bt7, s7 = company.q7(M["q2_crude_proxy"])
print(s7["mae_usd_m"], "->", s7["verdict"])
assert s7["beats_baselines"] == M["q7_maersk_forecast"]["beats_baselines"]
display(company.attribution().round(0))
company.sensitivities()""")

md("""## 9. Figures""")
code("""from IPython.display import Image
for name in ("01_where_the_jump_came_from.png", "02_margin_by_fill.png", "03_crude_vs_ship_fuel.png"):
    display(Image(filename=str(ROOT / "results/figures" / name), width=820))""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "cargospread", "display_name": "cargospread (.venv)", "language": "python"}
Path(__file__).with_name("walkthrough.ipynb").write_text(nbf.writes(nb))
print("wrote notebooks/walkthrough.ipynb")
