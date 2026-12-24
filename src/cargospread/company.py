"""Q7: Maersk Ocean EBITDA from its unit economics (rules in PREREGISTRATION.md, round 3 addendum).

All money in USD million; volume in thousand FFE; freight rate in USD per FFE; bunker price in USD per tonne;
consumption in thousand tonnes.
"""
import numpy as np
import pandas as pd

from cargospread.paths import MANUAL, PROCESSED

OPEX = ["handling_costs", "bunker_costs", "network_costs", "sga", "cogs_other"]


def load():
    q = pd.read_csv(PROCESSED / "maersk_quarterly.csv", index_col="quarter")
    b = pd.read_csv(PROCESSED / "brent_daily.csv", parse_dates=["date"]).set_index("date").usd_per_barrel
    per = pd.PeriodIndex(b.index, freq="Q")
    qb = pd.DataFrame({"avg": b.groupby(per).mean(), "last": b.groupby(per).last()})
    qb.index = qb.index.astype(str)
    return q, qb


def ship_fuel(brent, q2):
    return q2["intercept"] + q2["slope"] * brent


def forecast(q, qb, t_prev, q2):
    p = q.loc[t_prev]
    k = p.freight_revenue / (p.volume_kffe * p.freight_rate / 1000)
    vol, rate = p.volume_kffe, p.freight_rate
    freight_rev = vol * rate / 1000 * k
    other_rev = p.other_revenue
    revenue = freight_rev + other_rev
    bunker_price = p.bunker_price * ship_fuel(qb.loc[t_prev, "last"], q2) / ship_fuel(qb.loc[t_prev, "avg"], q2)
    costs = {
        "handling_costs": p.handling_costs / p.volume_kffe * vol,
        "bunker_costs": bunker_price * p.bunker_consumption_kt / 1000,
        "network_costs": p.network_costs,
        "sga": p.sga,
        "cogs_other": p.cogs_other / p.revenue * revenue,
    }
    return {"revenue": revenue, "ebitda": revenue - sum(costs.values()), "bunker_price": bunker_price, **costs}


def q7(q2):
    q, qb = load()
    qs = list(q.index)
    rows = []
    for i, t in enumerate(qs):
        if i == 0:
            continue
        f = forecast(q, qb, qs[i - 1], q2)
        rows.append({"quarter": t, "actual": q.loc[t, "ebitda"], "unit_economics": f["ebitda"],
                     "naive_last_quarter": q.loc[qs[i - 1], "ebitda"],
                     "same_quarter_last_year": q.loc[qs[i - 4], "ebitda"] if i >= 4 else np.nan,
                     "bunker_price_forecast": f["bunker_price"], "bunker_price_actual": q.loc[t, "bunker_price"]})
    bt = pd.DataFrame(rows)
    common = bt.dropna()
    mae = {m: float((common[m] - common.actual).abs().mean()) for m in ["unit_economics", "naive_last_quarter", "same_quarter_last_year"]}
    mae_long = {m: float((bt[m] - bt.actual).abs().mean()) for m in ["unit_economics", "naive_last_quarter"]}
    beats = mae["unit_economics"] <= 0.9 * min(mae["naive_last_quarter"], mae["same_quarter_last_year"])
    return bt, {"n_common": int(len(common)), "common_quarters": [common.quarter.iloc[0], common.quarter.iloc[-1]],
                "mae_usd_m": mae, "n_long": int(len(bt)), "mae_long_usd_m": mae_long,
                "beats_baselines": bool(beats), "small_sample": len(common) < 12,
                "verdict": "beats both baselines" if beats else "does not beat both baselines by 10%"}


def attribution():
    """Each quarter's change in Ocean EBITDA, split into drivers (USD million)."""
    q, _ = load()
    qs, rows = list(q.index), []
    for i in range(1, len(qs)):
        a, b = q.loc[qs[i - 1]], q.loc[qs[i]]
        k = a.freight_revenue / (a.volume_kffe * a.freight_rate / 1000)
        rate_eff = a.volume_kffe * (b.freight_rate - a.freight_rate) / 1000 * k
        vol_eff = (b.volume_kffe - a.volume_kffe) * b.freight_rate / 1000 * k
        price_eff = -(b.bunker_price - a.bunker_price) * a.bunker_consumption_kt / 1000
        cons_eff = -(b.bunker_consumption_kt - a.bunker_consumption_kt) * b.bunker_price / 1000
        total = b.ebitda - a.ebitda
        rows.append({"quarter": qs[i], "change": total, "freight_rate": rate_eff, "volume": vol_eff,
                     "bunker_price": price_eff, "bunker_consumption": cons_eff,
                     "other": total - rate_eff - vol_eff - price_eff - cons_eff})
    return pd.DataFrame(rows)


def sensitivities():
    """Model EBIT change for one remaining quarter (Q4 2026) beside Maersk's full-year guidance."""
    q, _ = load()
    last = q.iloc[-1]
    k = last.freight_revenue / (last.volume_kffe * last.freight_rate / 1000)
    handling_per_ffe = last.handling_costs / last.volume_kffe * 1000  # USD per FFE
    g = pd.read_csv(MANUAL / "maersk_guidance_2026q3.csv").set_index("factor")
    model = {
        "freight_rate": last.volume_kffe * 100 / 1000 * k / 1000,                       # USD bn per +100 USD/FFE
        "volume": 100 * (last.freight_rate * k - handling_per_ffe) / 1e6,                # USD bn per +100,000 FFE
        "bunker_price_gross": last.bunker_consumption_kt * 100 / 1000 / 1000,           # USD bn per +100 USD/t, no FFF
    }
    net = g.loc["bunker_price", "effect_on_full_year_2026_ebit_usd_bn"]
    implied_fff_coverage = 1 - net / model["bunker_price_gross"]
    # Maersk rounds the guidance to 0.1bn, so the true figure lies between 0.05bn and 0.15bn
    coverage_range = [1 - (net + 0.05) / model["bunker_price_gross"], 1 - (net - 0.05) / model["bunker_price_gross"]]
    return {"basis_quarter": q.index[-1], "model_usd_bn": model,
            "guidance_usd_bn": g.effect_on_full_year_2026_ebit_usd_bn.to_dict(),
            "implied_fuel_fee_coverage": float(implied_fff_coverage),
            "implied_fuel_fee_coverage_range": [float(x) for x in coverage_range],
            "guidance_source": g.source_url.iloc[0]}
