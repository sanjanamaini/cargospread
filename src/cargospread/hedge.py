"""The two sides of one deal: the supplier buys a fixed fuel charge, the trader sells it and covers with futures.

Oil scenarios: block bootstrap of Brent quarterly log changes, 2010-01-01 to 2025-12-31
(blocks of 4 quarters, 10,000 paths, seed 20261218), as fixed in PREREGISTRATION.md.

Trader's lowest fair fixed price  = expected charge at the forward oil price
                                   + 1.65 x the spread of what futures cannot cover (the chain's fit error).
Supplier's highest fixed price     = the charge that leaves exactly the margin it would accept per carton.
The supplier wants a hedge when its 5th-percentile unhedged margin falls below that margin.
"""
import numpy as np
import pandas as pd

from cargospread.paths import PROCESSED

SEED = 20261218
CALIBRATION = ("2010-01-01", "2025-12-31")
BLOCK = 4
PATHS = 10_000

LOTS = {
    "ICE Brent futures": {"barrels": 1000, "source": "https://www.ice.com/products/219/Brent-Crude-Futures"},
    "MCX crude oil": {"barrels": 100, "source": "broker guides (Zerodha Varsity, AlgoTest); confirm on mcxindia.com"},
    "MCX crude oil mini": {"barrels": 10, "source": "broker guides (Zerodha Varsity, AlgoTest); confirm on mcxindia.com"},
}


def quarterly_brent():
    b = pd.read_csv(PROCESSED / "brent_daily.csv", parse_dates=["date"])
    b = b[(b.date >= CALIBRATION[0]) & (b.date <= CALIBRATION[1])]
    q = b.set_index("date").usd_per_barrel.resample("QS").mean()
    return np.log(q).diff().dropna()


def bootstrap_multipliers(horizon=4, paths=PATHS, seed=SEED):
    """Brent level relative to today, for each of the next `horizon` quarters: array (paths, horizon)."""
    d = quarterly_brent().to_numpy()
    rng = np.random.default_rng(seed)
    out = np.empty((paths, horizon))
    for i in range(paths):
        steps = []
        while len(steps) < horizon:
            s = rng.integers(0, len(d) - BLOCK + 1)
            steps.extend(d[s:s + BLOCK])
        out[i] = np.exp(np.cumsum(steps[:horizon]))
    return out


def charge_from_brent(brent, chain):
    """chain: dict with vlsfo (intercept, slope) and charge (intercept, slope)."""
    vlsfo = chain["vlsfo_intercept"] + chain["vlsfo_slope"] * np.asarray(brent, float)
    return chain["charge_intercept"] + chain["charge_slope"] * vlsfo


def residual_sd(chain):
    """Spread of the fuel charge that crude futures cannot cover, USD per container."""
    return float(np.hypot(chain["charge_slope"] * chain["vlsfo_resid_sd"], chain["charge_resid_sd"]))


def barrels_per_container(chain):
    return chain["charge_slope"] * chain["vlsfo_slope"]


def trader_min_price(forward_brent, chain, z=1.65):
    return float(charge_from_brent(forward_brent, chain) + z * residual_sd(chain))


def supplier_max_price(price, cogs, min_margin, cartons, other_per_container, insurance=0.0):
    """Fixed fuel charge at which the locked margin per carton equals the margin the supplier accepts."""
    return (price - cogs - insurance - min_margin) * cartons - other_per_container


def deal(spot_brent, curve_ratio, chain, supplier, quarter=1, seed=SEED):
    """supplier: dict(price, cogs, min_margin, cartons, other_per_container, insurance)."""
    mult = bootstrap_multipliers(horizon=max(quarter, 1), seed=seed)[:, quarter - 1]
    rng = np.random.default_rng(seed + 1)
    sim_charge = charge_from_brent(spot_brent * mult, chain) + rng.normal(0, residual_sd(chain), len(mult))
    per_carton_other = supplier["other_per_container"] / supplier["cartons"]
    margin = (supplier["price"] - supplier["cogs"] - supplier["insurance"]
              - per_carton_other - sim_charge / supplier["cartons"])
    forward = spot_brent * curve_ratio
    f_min = trader_min_price(forward, chain)
    f_max = supplier_max_price(supplier["price"], supplier["cogs"], supplier["min_margin"],
                               supplier["cartons"], supplier["other_per_container"], supplier["insurance"])
    q05 = float(np.percentile(margin, 5))
    return {
        "spot_brent": spot_brent, "forward_brent": forward, "quarter_ahead": quarter,
        "expected_charge_at_forward": float(charge_from_brent(forward, chain)),
        "charge_p05": float(np.percentile(sim_charge, 5)), "charge_p50": float(np.percentile(sim_charge, 50)),
        "charge_p95": float(np.percentile(sim_charge, 95)),
        "trader_min_price": f_min, "supplier_max_price": float(f_max),
        "deal_zone_exists": bool(f_min <= f_max),
        "margin_p05_unhedged": q05, "margin_p50_unhedged": float(np.percentile(margin, 50)),
        "supplier_wants_hedge": bool(q05 < supplier["min_margin"]),
        "residual_sd_per_container": residual_sd(chain),
        "barrels_per_container": barrels_per_container(chain),
    }
