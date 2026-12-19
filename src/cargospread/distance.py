"""Q5: does Maersk's fuel charge track sea distance? (rules in PREREGISTRATION.md, addendum)

Fuel factor of a trade = 40ft charge / ship-fuel price of the notice (tonnes of fuel per 40ft container).
Distance = sea distance from Nhava Sheva to the trade's representative port, fixed in the rules.
"""
import numpy as np
import pandas as pd

from cargospread.fuelchain import ols
from cargospread.paths import PROCESSED

NOTICE_EFFECTIVE = "2025-10-01"
TRADES = [  # (trade code, pattern in the notice, representative destination)
    ("F4R", r"^Middle East to Middle East \(F4R", "AEJEA"),
    ("F3E", r"^Indian Subcont\. to Far East Asia \(F3E", "CNSHG"),
    ("E3W", r"^Middle East/Indian Subcont\. to North Europe \(E3W", "NLRTM"),
    ("E4W", r"^Middle East/Indian Subcont\. to Mediterranean \(E4W", "ITGOA"),
    ("M3W", r"^Middle East/Indian Subcont\. to North America \(M3W", "USNYC"),
    ("S5S", r"^Middle East/Indian Subcont\. to South Africa \(S5S", "ZADUR"),
    ("W2MW", r"^Middle East/Indian Subcont\. to West Africa \(W2MW", "NGAPP"),
    ("Z3ME", r"to East Africa \(Z3ME", "KEMBA"),
    ("X5ML", r"to East Coast South America \(X5ML", "BRSSZ"),
    ("B1S-WCSA", r"to West Coast South America \(B1S", "PECLL"),
    ("B1S-CAM", r"to Caribbean/Central America \(B1S", "COCTG"),
    ("O4S", r"^Middle East & Indian Subcontinent to Oceania \(O4S", "AUSYD"),
]
ORIGIN = "INNSA"


def sea(routing="suez"):
    d = pd.read_csv(PROCESSED / "sea_distances.csv")
    return d[d.routing == routing].set_index(["from", "to"]).sea_nm


def q5():
    c = pd.read_csv(PROCESSED / "maersk_fuel_charges.csv")
    c = c[(c.effective_date == NOTICE_EFFECTIVE) & (c.charge == "BAF")
          & (c.section == "From Middle East/Indian Subcontinent")]  # trades leaving India and the Gulf
    fuel = pd.read_csv(PROCESSED / "fuel_quarters.csv").set_index("effective_date").loc[NOTICE_EFFECTIVE, "vlsfo_usd_t"]
    suez, africa = sea("suez"), sea("around_africa")
    rows = []
    for code, pat, dest in TRADES:
        m = c[c.trade.str.contains(pat, regex=True, na=False)]
        if len(m) != 1:
            raise SystemExit(f"{code}: {len(m)} matching trades")
        r = m.iloc[0]
        rows.append({"trade": code, "maersk_trade": r.trade, "destination": dest, "charge_40": r.dry40,
                     "factor_t_per_40ft": r.dry40 / fuel, "sea_nm_suez": suez.loc[(ORIGIN, dest)],
                     "sea_nm_around_africa": africa.get((ORIGIN, dest), np.nan)})
    t = pd.DataFrame(rows)
    t["t_per_40ft_per_1000nm"] = t.factor_t_per_40ft / t.sea_nm_suez * 1000
    f = ols(t.sea_nm_suez, t.factor_t_per_40ft)
    g = ols(t.sea_nm_around_africa, t.factor_t_per_40ft)
    r2 = f["r2"]
    verdict = ("tracks distance" if r2 >= 0.70 else "partly tracks distance" if r2 >= 0.40
               else "priced by trade, not by distance")
    return t, {"notice_effective": NOTICE_EFFECTIVE, "vlsfo_usd_t": float(fuel), "n": f["n"],
               "intercept_t": f["intercept"], "slope_t_per_1000nm": f["slope"] * 1000, "r2": r2, "verdict": verdict,
               "around_africa": {"slope_t_per_1000nm": g["slope"] * 1000, "r2": g["r2"]},
               "median_t_per_40ft_per_1000nm": float(t.t_per_40ft_per_1000nm.median()),
               "range_t_per_40ft_per_1000nm": [float(t.t_per_40ft_per_1000nm.min()), float(t.t_per_40ft_per_1000nm.max())]}


def estimate_fuel_charge(sea_nm, vlsfo_usd_t, fit):
    """Fuel charge per 40ft for a port pair Maersk does not list, with the estimator Q6 adopted:
    (intercept + tonnes per 1,000 nm x distance) x fuel price."""
    return (fit["intercept_t"] + fit["per_1000nm_t"] * sea_nm / 1000) * vlsfo_usd_t


# ---------- Q6: which estimator predicts an unlisted route best (leave one trade out) ----------
def _fit_predict(name, d_train, f_train, d_new):
    d_train, f_train = np.asarray(d_train, float), np.asarray(f_train, float)
    if name == "M0_line":
        g = ols(d_train, f_train)
        return g["intercept"] + g["slope"] * d_new
    if name == "M1_per_mile_through_zero":
        k = (d_train * f_train).sum() / (d_train ** 2).sum()
        return k * d_new
    if name == "M2_median_per_mile":
        return np.median(f_train / d_train) * d_new
    if name == "M3_power_curve":
        g = ols(np.log(d_train), np.log(f_train))
        return float(np.exp(g["intercept"]) * d_new ** g["slope"])
    if name == "M4_nearest_trade":
        j = int(np.argmin(np.abs(d_train - d_new)))
        return f_train[j] / d_train[j] * d_new
    raise ValueError(name)


ESTIMATORS = ["M0_line", "M1_per_mile_through_zero", "M2_median_per_mile", "M3_power_curve", "M4_nearest_trade"]


def q6(t):
    d, f = t.sea_nm_suez.to_numpy(), t.factor_t_per_40ft.to_numpy()
    rows = []
    for name in ESTIMATORS:
        for i in range(len(t)):
            keep = np.arange(len(t)) != i
            pred = _fit_predict(name, d[keep], f[keep], d[i])
            rows.append({"estimator": name, "trade": t.trade.iloc[i], "actual": f[i], "predicted": float(pred),
                         "ape": abs(pred - f[i]) / f[i]})
    loo = pd.DataFrame(rows)
    summary = loo.groupby("estimator").ape.agg(["mean", "median"]).reindex(ESTIMATORS)
    gulf = loo[loo.trade == "F4R"].set_index("estimator").ape.reindex(ESTIMATORS)
    best = summary["mean"].idxmin()
    adopt = best if summary.loc["M0_line", "mean"] - summary.loc[best, "mean"] >= 0.05 else "M0_line"
    full = {}  # the adopted estimator refitted on all 12 trades, for the page
    if adopt == "M0_line":
        g = ols(d, f); full = {"intercept_t": g["intercept"], "per_1000nm_t": g["slope"] * 1000}
    elif adopt == "M1_per_mile_through_zero":
        full = {"intercept_t": 0.0, "per_1000nm_t": float((d * f).sum() / (d ** 2).sum() * 1000)}
    elif adopt == "M2_median_per_mile":
        full = {"intercept_t": 0.0, "per_1000nm_t": float(np.median(f / d) * 1000)}
    elif adopt == "M3_power_curve":
        g = ols(np.log(d), np.log(f)); full = {"power_a": float(np.exp(g["intercept"])), "power_b": g["slope"]}
    elif adopt == "M4_nearest_trade":
        full = {"trades": t[["trade", "sea_nm_suez", "factor_t_per_40ft"]].to_dict(orient="records")}
    return loo, {"mean_ape": summary["mean"].to_dict(), "median_ape": summary["median"].to_dict(),
                 "gulf_ape": gulf.to_dict(), "best": best, "adopted": adopt, "adopted_mean_ape": float(summary.loc[adopt, "mean"]),
                 "adopted_fit": full, "n": int(len(t))}
