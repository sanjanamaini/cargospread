"""Figures for the README and the site page, drawn from results/ and data/processed/ only.

Palette (validated with the dataviz checks, light surface #FFFFFF): teal #0B9A85, warm #D4502A;
greys are context only, never a category.
Run: python -m cargospread.figures
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from cargospread import fuelchain as fc  # noqa: E402
from cargospread.paths import CONFIG, FIGURES, PROCESSED, RESULTS, TABLES  # noqa: E402

TEAL, WARM = "#0B9A85", "#D4502A"
INK, MUTED, RULE, CONTEXT, FAINT = "#1A1D21", "#555D69", "#DAD6CD", "#9AA1A9", "#E4E1DA"

plt.rcParams.update({
    "font.family": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 10.5, "axes.edgecolor": RULE, "axes.labelcolor": MUTED, "xtick.color": MUTED,
    "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#EEECE7", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.dpi": 100, "savefig.dpi": 200, "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF",
})


def money(v, d=2):
    return f"-${abs(v):,.{d}f}" if v < 0 else f"${v:,.{d}f}"


def quarter_label(effective_date):
    y, mth = int(effective_date[:4]), int(effective_date[5:7])
    return f"Q{(mth - 1) // 3 + 1} {y} charge"


def title(fig, main, sub):
    fig.text(0.02, 0.97, main, fontsize=13.5, fontweight="semibold", va="top", color=INK)
    fig.text(0.02, 0.905, sub, fontsize=10, va="top", color=MUTED)


def source(fig, text):
    fig.text(0.02, 0.02, text, fontsize=8.2, color=MUTED, va="bottom")


def fig_jump(m):
    rows = m["q3_fuel_share_gulf"]
    fig, ax = plt.subplots(figsize=(9.2, 4.0))
    fig.subplots_adjust(left=0.13, right=0.97, top=0.74, bottom=0.2)
    for i, r in enumerate(rows):
        y = len(rows) - 1 - i
        parts = [("2025 level", r["rate_2025_avg"], FAINT), ("fuel", r["fuel_part_of_jump"], TEAL),
                 ("Hormuz emergency increase", r["non_fuel_emergency_in_force"], WARM),
                 ("rest of the rise", r["rest_of_jump_market"], CONTEXT)]
        x = 0
        for name, w, col in parts:
            ax.barh(y, w - 6 if w > 12 else w, left=x, height=0.52, color=col, edgecolor="none")
            x += w
        ax.text(x + 60, y, f"${r['all_in_rate']:,.0f}", va="center", fontsize=10, color=INK)
        if i == 0:
            ax.annotate(f"fuel +${r['fuel_part_of_jump']:,.0f}\n({r['fuel_share']:.0%} of the rise)",
                        xy=(r["rate_2025_avg"] + r["fuel_part_of_jump"] / 2, y + 0.27),
                        xytext=(r["rate_2025_avg"] + 120, y + 0.72), fontsize=9.5, color=TEAL,
                        arrowprops=dict(arrowstyle="-", color=TEAL, lw=1))
            ax.text(r["rate_2025_avg"] + r["fuel_part_of_jump"] + r["non_fuel_emergency_in_force"] / 2, y,
                    f"Hormuz emergency\nincrease +${r['non_fuel_emergency_in_force']:,.0f}", ha="center",
                    va="center", fontsize=9, color="#FFFFFF")
            ax.text(x - r["rest_of_jump_market"] / 2, y, f"rest of the rise\n+${r['rest_of_jump_market']:,.0f}",
                    ha="center", va="center", fontsize=9, color=INK)
            ax.text(r["rate_2025_avg"] / 2, y, f"2025\n${r['rate_2025_avg']:,.0f}", ha="center", va="center",
                    fontsize=9, color=INK)
    ax.set_yticks(range(len(rows)), [r["month"] for r in rows][::-1])
    ax.set_xlim(0, max(r["all_in_rate"] for r in rows) * 1.12)
    ax.set_ylim(-0.6, len(rows) - 0.1)
    ax.xaxis.set_major_formatter(lambda v, _: f"${v:,.0f}")
    ax.set_xlabel("all-in spot rate, JNPT to Jebel Ali, USD per 40ft container")
    ax.grid(axis="y", visible=False)
    a = rows[0]
    title(fig, f"Fuel explains {a['fuel_share']:.0%} of the April 2026 jump in India to UAE container cost",
          "The Hormuz emergency increase alone is " + f"{a['emergency_share_of_jump']:.0%}" +
          " of it. An oil hedge covers only the teal sliver.")
    source(fig, "Sources: Drewry rates via Hellenic Shipping News; Maersk fuel charge and 2026 surcharge notices. "
                "Made by results/metrics.json (q3_fuel_share_gulf).")
    fig.savefig(FIGURES / "01_where_the_jump_came_from.png")
    plt.close(fig)


def fig_fill(m):
    t = pd.read_csv(TABLES / "worked_example_gulf.csv")
    ex = m["worked_example"]["inputs"]
    cfg = json.loads((CONFIG / "example_supplier.json").read_text())
    fills = np.linspace(0.4, 1.0, 61)
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    fig.subplots_adjust(left=0.1, right=0.83, top=0.76, bottom=0.17)
    for scen, col in (("2025 average", TEAL), ("April 2026", WARM)):
        r = t[(t.scenario == scen)].iloc[0]
        per_container = r.freight_per_carton * r.cartons_loaded  # ocean + truck + local charges
        insurance = cfg["insurance_pct_of_cif"]["value"] * ex["price_per_carton_cif"]
        margin = ex["price_per_carton_cif"] - ex["cogs_per_carton"] - insurance - per_container / (fills * ex["max_cartons"])
        ax.plot(fills * 100, margin, color=col, lw=2)
        ax.text(101.5, margin[-1], f"{scen}\n{money(margin[-1])} full", color=col, va="center", fontsize=9.5)
        k = np.argmin(np.abs(fills - 0.6))
        ax.plot([60], [margin[k]], "o", ms=7, color=col, mec="#FFFFFF", mew=2)
        up = scen.startswith("2025")
        ax.text(61, margin[k] + (0.28 if up else -0.55), f"{money(margin[k])} at 60% full",
                color=col, ha="left", fontsize=9)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xlim(40, 100)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.yaxis.set_major_formatter(lambda v, _: money(v))
    ax.set_xlabel("how full the 40ft container is (cartons loaded / 1,890 that fit)")
    ax.set_ylabel("margin per carton, USD")
    title(fig, "A part-full container multiplies the damage",
          "Made-up biscuit exporter, price agreed on 2025 terms. Freight is charged per box, so each empty slot is paid for.")
    source(fig, "Illustrative supplier inputs (config/example_supplier.json); rates and surcharges as in figure 1. "
                "Made by results/tables/worked_example_gulf.csv.")
    fig.savefig(FIGURES / "02_margin_by_fill.png")
    plt.close(fig)


def fig_crude(m):
    q = pd.read_csv(PROCESSED / "fuel_quarters.csv", parse_dates=["review_to", "effective_date"])
    q2 = m["q2_crude_proxy"]
    fit_set = q[q.review_to <= fc.WAR_CUTOFF]
    test = q[q.review_to > fc.WAR_CUTOFF]
    fig, ax = plt.subplots(figsize=(9.2, 4.8))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.78, bottom=0.15)
    xs = np.linspace(60, 116, 50)
    ax.plot(xs, q2["intercept"] + q2["slope"] * xs, color=CONTEXT, lw=1.5, zorder=1)
    ax.scatter(fit_set.brent_window_avg, fit_set.vlsfo_usd_t, s=55, color=TEAL, edgecolor="#FFFFFF", lw=2,
               zorder=3, label=f"before the war ({len(fit_set)} quarters, line fitted here)")
    ax.scatter(test.brent_window_avg, test.vlsfo_usd_t, s=70, color=WARM, edgecolor="#FFFFFF", lw=2, zorder=3,
               marker="D", label=f"during the war ({len(test)} quarters, test)")
    for row in q2["test_rows"]:
        ax.annotate(f"{quarter_label(row['effective_date'])}: off by {row['abs_pct_error']:.0%}",
                    (row["brent_window_avg"], row["vlsfo_actual"]), xytext=(-9, 7) if row["brent_window_avg"] < 100 else (9, -14),
                    ha="right" if row["brent_window_avg"] < 100 else "left",
                    textcoords="offset points", fontsize=9, color=WARM)
    ax.set_xlabel("Brent, average over Maersk's review window, USD a barrel")
    ax.set_ylabel("ship fuel VLSFO, USD a tonne")
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    ax.set_xlim(58, 126)  # room for the last label
    title(fig, f"Crude oil tracked ship fuel within {q2['test_mape']:.0%} on average through the war",
          f"Fit on {q2['fit_n']} pre-war quarters (R squared {q2['fit_r2']:.2f}); worst war quarter missed by "
          f"{max(r['abs_pct_error'] for r in q2['test_rows']):.0%}, when ship fuel stayed scarce as crude dipped.")
    source(fig, "Sources: EIA Brent spot (RBRTE); Maersk quarterly fuel charge notices 2023-2026. "
                "Made by results/metrics.json (q2_crude_proxy).")
    fig.savefig(FIGURES / "03_crude_vs_ship_fuel.png")
    plt.close(fig)


def fig_distance(m):
    t = pd.read_csv(TABLES / "q5_fuel_factor_vs_distance.csv")
    q5 = m["q5_fuel_factor_vs_distance"]
    names = {"F4R": "Gulf", "F3E": "Far East", "E3W": "North Europe", "E4W": "Mediterranean", "M3W": "US East Coast",
             "S5S": "South Africa", "W2MW": "West Africa", "Z3ME": "East Africa", "X5ML": "Brazil",
             "B1S-WCSA": "Peru", "B1S-CAM": "Caribbean", "O4S": "Australia"}
    fig, ax = plt.subplots(figsize=(9.2, 4.8))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.78, bottom=0.15)
    xs = np.linspace(0, 11500, 50)
    ax.plot(xs, q5["intercept_t"] + q5["slope_t_per_1000nm"] * xs / 1000, color=CONTEXT, lw=1.5, zorder=1)
    ax.scatter(t.sea_nm_suez, t.factor_t_per_40ft, s=55, color=TEAL, edgecolor="#FFFFFF", lw=2, zorder=3)
    for r in t.itertuples():
        hi = r.trade in ("Z3ME", "W2MW", "E3W")
        off = {"E4W": (-8, -14), "F3E": (6, 6), "X5ML": (6, -14), "M3W": (6, 6)}.get(r.trade, (6, 4))
        ax.annotate(names[r.trade], (r.sea_nm_suez, r.factor_t_per_40ft), xytext=off, textcoords="offset points",
                    fontsize=9, color=WARM if hi else MUTED, ha="right" if off[0] < 0 else "left")
    ax.set_xlim(0, 11800)
    ax.set_ylim(0, 2.2)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    ax.set_xlabel("sea distance from Nhava Sheva via Suez, nautical miles")
    ax.set_ylabel("fuel charged, tonnes per 40ft")
    title(fig, f"Maersk's fuel charge only partly follows distance (R squared {q5['r2']:.2f})",
          f"12 trades leaving India, notice effective {q5['notice_effective']}. Per 1,000 miles, East Africa pays "
          f"{q5['range_t_per_40ft_per_1000nm'][1]:.2f} tonnes, North Europe {q5['range_t_per_40ft_per_1000nm'][0]:.2f}.")
    source(fig, "Sources: Maersk BAF notice (2025-09-01); Eurostat MARNET sea lanes; Wikidata port coordinates. "
                "Made by results/tables/q5_fuel_factor_vs_distance.csv.")
    fig.savefig(FIGURES / "04_fuel_vs_distance.png")
    plt.close(fig)


def main():
    m = json.loads((RESULTS / "metrics.json").read_text())
    fig_jump(m)
    fig_fill(m)
    fig_crude(m)
    fig_distance(m)
    print(sorted(p.name for p in FIGURES.glob("*.png")))


if __name__ == "__main__":
    main()
