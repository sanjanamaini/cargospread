"""Daily prices from Yahoo Finance, for private research only.

Stored in data/yahoo/ (git-ignored): never committed, never in public results.
Run: python -m cargospread.yahoo
"""
import json
import time

import pandas as pd
import requests

from cargospread.paths import ROOT

YAHOO_DIR = ROOT / "data" / "yahoo"
UA = {"User-Agent": "Mozilla/5.0"}

INSTRUMENTS = {  # ticker: (name, group, currency ticker for USD conversion or None)
    "BZ=F": ("Brent crude futures", "oil", None),
    "CL=F": ("WTI crude futures", "oil", None),
    "INR=X": ("US dollar in rupees", "fx", None),
    "MAERSK-B.CO": ("Maersk B", "shipping", "DKK=X"),
    "HLAG.DE": ("Hapag-Lloyd", "shipping", "EURUSD=X"),
    "ZIM": ("ZIM Integrated Shipping", "shipping", None),
    "1919.HK": ("COSCO Shipping Holdings H", "shipping", "HKD=X"),
    "SCI.NS": ("Shipping Corporation of India", "india_logistics", "INR=X"),
    "CONCOR.NS": ("Container Corporation of India", "india_logistics", "INR=X"),
    "ADANIPORTS.NS": ("Adani Ports and SEZ", "india_logistics", "INR=X"),
    "LTFOODS.NS": ("LT Foods", "india_exporter", "INR=X"),
    "KRBL.NS": ("KRBL", "india_exporter", "INR=X"),
    "BRITANNIA.NS": ("Britannia Industries", "india_exporter", "INR=X"),
    "GOKEX.NS": ("Gokaldas Exports", "india_exporter", "INR=X"),
}
FX = ["DKK=X", "EURUSD=X", "HKD=X"]


def chart(ticker, rng="10y"):
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
                     params={"range": rng, "interval": "1d"}, headers=UA, timeout=60)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    # Date each bar in the exchange's own time zone: currency bars are stamped at London midnight, which is the
    # day before in UTC during summer time and used to turn Mondays into Sundays.
    stamps = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(res["meta"]["exchangeTimezoneName"])
    s = pd.Series(res["indicators"]["quote"][0]["close"], index=stamps.tz_localize(None).normalize(), name=ticker, dtype=float)
    return s[~s.index.duplicated(keep="last")].dropna(), res["meta"].get("currency")


def main():
    YAHOO_DIR.mkdir(parents=True, exist_ok=True)
    closes, meta = {}, {}
    for t in list(INSTRUMENTS) + FX:
        s, cur = chart(t)
        closes[t] = s
        meta[t] = {"currency": cur, **({"name": INSTRUMENTS[t][0], "group": INSTRUMENTS[t][1], "fx": INSTRUMENTS[t][2]}
                                      if t in INSTRUMENTS else {"name": t, "group": "fx_conversion", "fx": None})}
        time.sleep(0.8)
    df = pd.DataFrame(closes).sort_index()
    df.to_csv(YAHOO_DIR / "prices.csv")
    (YAHOO_DIR / "meta.json").write_text(json.dumps({"fetched": time.strftime("%Y-%m-%d"), "fetched_at": time.time(),
                                                     "source": "Yahoo Finance chart API",
                                                     "use": "own research only, never published", "tickers": meta}, indent=1))
    print("yahoo:", df.shape, df.index.min().date(), df.index.max().date())


if __name__ == "__main__":
    main()
