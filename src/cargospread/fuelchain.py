"""The chain from crude oil to the fuel charge on one container.

Brent (USD a barrel) -> ship fuel VLSFO (USD a tonne) -> Maersk fuel charge (USD per 40ft container).
Every fit here is a plain least-squares line; the rules for judging them are in PREREGISTRATION.md.
"""
import numpy as np
import pandas as pd

from cargospread.paths import PROCESSED

WAR_CUTOFF = pd.Timestamp("2026-02-25")  # review windows ending after this date are the test set
SEED = 20261218


def ols(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    X = np.column_stack([np.ones_like(x), x])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    fitted = X @ coef
    resid = y - fitted
    ss_tot = ((y - y.mean()) ** 2).sum()
    r2 = 1 - (resid ** 2).sum() / ss_tot if ss_tot > 0 else float("nan")
    return {"intercept": float(coef[0]), "slope": float(coef[1]), "r2": float(r2),
            "resid": resid, "fitted": fitted, "n": len(x)}


def load():
    q = pd.read_csv(PROCESSED / "fuel_quarters.csv", parse_dates=["effective_date", "review_from", "review_to"])
    rc = pd.read_csv(PROCESSED / "route_charges.csv", parse_dates=["effective_date"])
    df = rc.merge(q, on=["effective_date"], how="left", suffixes=("", "_q"))
    return q, df


def q1_charge_formula(df, route):
    """Charge per 40ft against the bunker price, every notice (the registered test), then by regime."""
    t = df[df.route == route].sort_values("effective_date")
    out = {"route": route}
    f = ols(t.vlsfo_usd_t, t.dry40)
    out["all"] = {"n": f["n"], "intercept": f["intercept"], "slope": f["slope"], "r2": f["r2"],
                  "max_abs_error": float(np.abs(f["resid"]).max())}
    out["all"]["formula_holds"] = out["all"]["max_abs_error"] <= 5
    for regime in ("BAF", "FFF"):
        r = t[t.charge == regime]
        g = ols(r.vlsfo_usd_t, r.dry40)
        ratio = (r.dry40 / r.vlsfo_usd_t)
        out[regime] = {"n": g["n"], "intercept": g["intercept"], "slope": g["slope"], "r2": g["r2"],
                       "max_abs_error": float(np.abs(g["resid"]).max()),
                       "ratio_min": float(ratio.min()), "ratio_max": float(ratio.max()),
                       "ratio_median": float(ratio.median())}
    return out


def q2_crude_proxy(q):
    """VLSFO against the Brent average over the same review window; fit before the war, test after."""
    q = q.sort_values("effective_date")
    fit_set = q[q.review_to <= WAR_CUTOFF]
    test_set = q[q.review_to > WAR_CUTOFF]
    f = ols(fit_set.brent_window_avg, fit_set.vlsfo_usd_t)
    pred = f["intercept"] + f["slope"] * test_set.brent_window_avg
    ape = (pred - test_set.vlsfo_usd_t).abs() / test_set.vlsfo_usd_t
    mape = float(ape.mean())
    verdict = "usable" if mape <= 0.10 else ("usable with a wide margin" if mape <= 0.20 else "fails in the crisis")
    rows = []
    for (_, r), p, e in zip(test_set.iterrows(), pred, ape):
        rows.append({"effective_date": str(r.effective_date.date()), "brent_window_avg": r.brent_window_avg,
                     "vlsfo_actual": r.vlsfo_usd_t, "vlsfo_predicted": round(float(p), 2), "abs_pct_error": round(float(e), 4)})
    return {"fit_n": f["n"], "test_n": len(test_set), "intercept": f["intercept"], "slope": f["slope"],
            "fit_r2": f["r2"], "fit_resid_sd": float(np.std(f["resid"], ddof=2)),
            "fit_max_abs_pct_error": float((np.abs(f["resid"]) / fit_set.vlsfo_usd_t).max()),
            "test_mape": mape, "verdict": verdict, "test_rows": rows,
            "fit_window": [str(fit_set.effective_date.min().date()), str(fit_set.effective_date.max().date())]}


def consecutive_changes(df, route):
    t = df[df.route == route].sort_values("effective_date").reset_index(drop=True)
    rows = []
    for i in range(1, len(t)):
        a, b = t.iloc[i - 1], t.iloc[i]
        months = (b.effective_date.year - a.effective_date.year) * 12 + b.effective_date.month - a.effective_date.month
        if months != 3:
            continue
        rows.append({"from": a.effective_date, "to": b.effective_date,
                     "d_charge": b.dry40 - a.dry40, "d_brent": b.brent_window_avg - a.brent_window_avg,
                     "regime_switch": a.charge != b.charge})
    return pd.DataFrame(rows)


def q4_hedge(df, route, exclude_switch=False, resamples=2000):
    ch = consecutive_changes(df, route)
    if exclude_switch:
        ch = ch[~ch.regime_switch]
    f = ols(ch.d_brent, ch.d_charge)
    rng = np.random.default_rng(SEED)
    ratios, effs = [], []
    n = len(ch)
    for _ in range(resamples):
        idx = rng.integers(0, n, n)
        s = ch.iloc[idx]
        if s.d_brent.std() == 0:
            continue
        g = ols(s.d_brent, s.d_charge)
        ratios.append(g["slope"])
        effs.append(g["r2"])
    lo, hi = np.percentile(ratios, [5, 95]), np.percentile(effs, [5, 95])
    eff = f["r2"]
    return {"route": route, "n_changes": n, "exclude_regime_switch": exclude_switch,
            "hedge_ratio_usd_per_container_per_usd_bbl": f["slope"], "ratio_90": [float(lo[0]), float(lo[1])],
            "effectiveness_r2": eff, "effectiveness_90": [float(hi[0]), float(hi[1])],
            "verdict": "removes most of the swing" if eff >= 0.80 else "leaves a large part of the swing",
            "small_sample": n < 12}


def chain_slope(route_q1, q2):
    """USD per 40ft container for each 1 USD a barrel move in Brent, through the pre-war chain."""
    return route_q1["BAF"]["slope"] * q2["slope"]


def predict_charge(brent, route_q1, q2, regime="BAF"):
    vlsfo = q2["intercept"] + q2["slope"] * np.asarray(brent, float)
    r = route_q1[regime]
    return r["intercept"] + r["slope"] * vlsfo
