"""The positions desk: market monitor, risk and stress replays from Yahoo prices (local only, never committed).

Writes web/desk.json (git-ignored). Windows and method are fixed in PREREGISTRATION.md (round 3).
Run: python -m cargospread.desk
"""
import json

import numpy as np
import pandas as pd

from cargospread.paths import ROOT, WEB
from cargospread.yahoo import INSTRUMENTS, YAHOO_DIR

STRESS = {
    "covid": ("Covid crash", "2020-02-20", "2020-04-21"),
    "ukraine": ("Ukraine war", "2022-02-23", "2022-06-08"),
    "redsea": ("Red Sea diversions", "2023-12-15", "2024-07-11"),
    "hormuz": ("Hormuz closure", "2026-02-25", "2026-04-30"),
}
VAR_DAYS = 500


def usd_series():
    """Each instrument on its own trading days, in US dollars (the rupee row stays rupees per dollar)."""
    p = pd.read_csv(YAHOO_DIR / "prices.csv", index_col=0, parse_dates=True).sort_index()
    out = {}
    for t, (_, _, fx) in INSTRUMENTS.items():
        s = p[t].dropna()
        if fx and t != "INR=X":
            rate = p[fx].ffill().reindex(s.index)
            s = s * rate if fx == "EURUSD=X" else s / rate
        out[t] = s.dropna()
    return out


def usd_prices():
    """All instruments on one calendar: weekdays on which at least half of them traded.

    A market that was shut keeps its last price for up to five days, so its move lands on the day it reopens."""
    df = pd.DataFrame(usd_series()).sort_index()
    listed = df.notna().cummax()
    traded = df.notna().sum(axis=1) >= listed.sum(axis=1) / 2
    return df.ffill(limit=5)[(df.index.dayofweek < 5) & traded]


def main():
    meta = json.loads((YAHOO_DIR / "meta.json").read_text())
    px = usd_prices()
    own_days = usd_series()
    rets = px.pct_change(fill_method=None)
    last = px.ffill().iloc[-1]
    end = px.index[-1]

    def chg(days):
        ref = px[px.index <= end - pd.Timedelta(days=days)].ffill().iloc[-1]
        return (last / ref - 1)

    ytd_ref = px[px.index < pd.Timestamp(end.year, 1, 1)].ffill().iloc[-1]
    monitor = []
    raw_last = pd.read_csv(YAHOO_DIR / "prices.csv", index_col=0, parse_dates=True).ffill().iloc[-1]
    spark = px[px.index >= end - pd.Timedelta(days=365)].resample("W-FRI").last()
    for t, (name, group, _) in INSTRUMENTS.items():
        r1 = rets[t].dropna()
        own = own_days[t]  # the 1-day change uses the instrument's own last two closes
        monitor.append({"ticker": t, "name": name, "group": group, "currency": meta["tickers"][t]["currency"],
                        "last_local": float(raw_last[t]), "last_usd": float(last[t]),
                        "d1": float(own.iloc[-1] / own.iloc[-2] - 1), "last_date": str(own.index[-1].date()), "m1": float(chg(30)[t]), "ytd": float((last / ytd_ref - 1)[t]),
                        "y1": float(chg(365)[t]), "vol_1y": float(r1[r1.index >= end - pd.Timedelta(days=365)].std() * np.sqrt(252)),
                        "spark": [round(float(v), 4) for v in spark[t].ffill().values]})
    window = rets.iloc[-VAR_DAYS:].fillna(0.0)
    stress = {}
    for key, (label, a, b) in STRESS.items():
        seg = px[(px.index >= a) & (px.index <= b)].ffill()
        moves = (seg.iloc[-1] / seg.iloc[0] - 1)
        stress[key] = {"label": label, "from": a, "to": b, "moves": {t: (None if pd.isna(v) else round(float(v), 5)) for t, v in moves.items()}}
    corr = rets[rets.index >= end - pd.Timedelta(days=730)].corr()
    desk = {"source": "Yahoo Finance (own research only, never published)", "fetched": meta["fetched"], "as_of": str(end.date()),
            "instruments": [{"ticker": t, "name": n, "group": g} for t, (n, g, _) in INSTRUMENTS.items()],
            "monitor": monitor, "returns_dates": [str(d.date()) for d in window.index],
            "returns": {t: [round(float(v), 6) for v in window[t].values] for t in INSTRUMENTS},
            "stress": stress, "corr": {"tickers": list(INSTRUMENTS), "matrix": [[round(float(corr.loc[a, b]), 3) for b in INSTRUMENTS] for a in INSTRUMENTS]}}
    (WEB / "desk.json").write_text(json.dumps(desk, separators=(",", ":"), allow_nan=False))
    print("web/desk.json", round((WEB / "desk.json").stat().st_size / 1024), "KB; as of", end.date(),
          {k: round(v["moves"]["BZ=F"] or 0, 3) for k, v in stress.items()})


if __name__ == "__main__":
    main()
