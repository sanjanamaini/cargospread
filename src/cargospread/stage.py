"""Turn raw downloads into tidy tables in data/processed/ (committed).

brent_daily.csv        EIA Brent spot, daily
wti_futures.csv        EIA WTI futures contracts 1 and 4, daily
biscuit_price_reference.csv  median export price per kg, derived from UN Comtrade (raw rows stay in data/interim/)
route_charges.csv      Maersk fuel charge per container on the two study routes, by quarter
fuel_quarters.csv      Maersk's average fuel price per quarter beside the Brent average over the same review window

Run: python -m cargospread.stage
"""
import json

import pandas as pd

from cargospread.fetch import COMTRADE_PARTNERS
from cargospread.paths import MANUAL, PROCESSED, RAW, ROOT

INTERIM = ROOT / "data" / "interim"

ROUTE_PATTERNS = {  # 2023-2025 BAF trade name | 2026 Fossil Fuel Fee trade name (trades leaving India)
    "gulf": r"^(?:Middle East to Middle East \(F4R|Intra Gulf$)",
    "us": r"^(?:Middle East/Indian Subcont\. to North America|Middle East Asia to North America$)",
    "europe_n": r"^(?:Middle East/Indian Subcont\. to North Europe \(E3W|Middle East Asia to North Europe$)",
    "med": r"^(?:Middle East/Indian Subcont\. to Mediterranean \(E4W|Middle East Asia to Mediterranean$)",
    "fareast": r"^(?:Indian Subcont\. to Far East Asia \(F3E|Indian Sub-Continent to Far East Asia$)",
    "s_africa": r"^(?:Middle East(?:/Indian Subcont\.| South Asia) to South Africa \(S5S|Middle East Asia to South Africa$)",
    "w_africa": r"^(?:Middle East/Indian Subcont\. to West Africa \(W2MW|Middle East Asia to West Africa$)",
    "e_africa": r"^(?:Middle East (?:South )?Asia to East Africa \(Z3ME|Middle East Asia to East Africa$)",
}


def eia(series):
    df = pd.read_excel(RAW / "eia" / f"{series}.xls", sheet_name="Data 1", skiprows=2)
    df.columns = ["date", "usd_per_barrel"]
    df["date"] = pd.to_datetime(df["date"])
    return df.dropna().sort_values("date")


def stage_oil():
    brent = eia("RBRTEd")
    brent.to_csv(PROCESSED / "brent_daily.csv", index=False)
    w1 = eia("RCLC1d").rename(columns={"usd_per_barrel": "wti_c1"})
    w4 = eia("RCLC4d").rename(columns={"usd_per_barrel": "wti_c4"})
    w1.merge(w4, on="date", how="outer").sort_values("date").to_csv(PROCESSED / "wti_futures.csv", index=False)
    print("brent", brent.date.min().date(), brent.date.max().date(), len(brent))
    return brent


def stage_comtrade():
    rows = []
    for f in sorted((RAW / "comtrade").glob("india_*.json")):
        for r in json.loads(f.read_text()).get("data", []):
            rows.append({
                "year": r["period"], "partner_code": str(r["partnerCode"]),
                "partner": COMTRADE_PARTNERS.get(str(r["partnerCode"]), str(r["partnerCode"])),
                "hs": r["cmdCode"], "value_usd": r["primaryValue"], "net_weight_kg": r["netWgt"],
            })
    df = pd.DataFrame(rows).sort_values(["partner", "year"])
    df["usd_per_kg"] = (df.value_usd / df.net_weight_kg).round(3)
    # UN Comtrade's licence restricts republishing its original records: they stay in data/interim/
    # (not committed); only the derived price reference below is committed.
    INTERIM.mkdir(exist_ok=True)
    df.to_csv(INTERIM / "biscuit_exports.csv", index=False)
    ref = df.groupby("partner").usd_per_kg.agg(["median", "min", "max", "count"]).round(3).reset_index()
    ref.columns = ["partner", "median_usd_per_kg", "min_usd_per_kg", "max_usd_per_kg", "years"]
    ref["years_covered"] = f"{df.year.min()}-{df.year.max()}"
    ref["hs"] = "190531"
    ref["source"] = "derived from UN Comtrade (India exports, HS 190531 sweet biscuits)"
    ref.to_csv(PROCESSED / "biscuit_price_reference.csv", index=False)
    print("comtrade rows", len(df))


def stage_routes():
    c = pd.read_csv(PROCESSED / "maersk_fuel_charges.csv")
    c = c[(c.charge == "FFF") | (c.section == "From Middle East/Indian Subcontinent")]  # trades leaving India
    out = []
    for route, pat in ROUTE_PATTERNS.items():
        t = c[c.trade.str.contains(pat, na=False, regex=True)].copy()
        t["route"] = route
        out.append(t)
    df = pd.concat(out)[["route", "effective_date", "charge", "trade", "currency", "dry20", "dry40", "notice_url"]]
    if df.duplicated(["route", "effective_date"]).any():
        raise SystemExit("more than one trade matched a route in one notice")
    df.sort_values(["route", "effective_date"]).to_csv(PROCESSED / "route_charges.csv", index=False)
    print(df.groupby("route").size().to_dict())


def stage_fuel_quarters(brent):
    p = pd.read_csv(PROCESSED / "maersk_fuel_prices.csv", parse_dates=["effective_date", "review_from", "review_to"])
    v = p[p.fuel == "VLSFO"].copy()
    rows = []
    for _, r in v.iterrows():
        w = brent[(brent.date >= r.review_from) & (brent.date <= r.review_to)]
        m = p[(p.fuel == "LSMGO") & (p.effective_date == r.effective_date)]
        rows.append({
            "effective_date": r.effective_date.date(), "charge": r.charge,
            "review_from": r.review_from.date(), "review_to": r.review_to.date(),
            "vlsfo_usd_t": r.avg_usd_per_tonne,
            "lsmgo_usd_t": m.avg_usd_per_tonne.iloc[0] if len(m) else None,
            "brent_window_avg": round(w.usd_per_barrel.mean(), 4), "brent_days": len(w),
            "notice_url": r.notice_url,
        })
    df = pd.DataFrame(rows).sort_values("effective_date")
    df.to_csv(PROCESSED / "fuel_quarters.csv", index=False)
    print("fuel quarters", len(df))


def main():
    brent = stage_oil()
    stage_comtrade()
    stage_routes()
    stage_fuel_quarters(brent)
    for f in ("freight_rates.csv", "surcharges_2026.csv", "route_mapping.csv"):
        assert (MANUAL / f).exists(), f


if __name__ == "__main__":
    main()
