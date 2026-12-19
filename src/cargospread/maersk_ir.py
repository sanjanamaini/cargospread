"""Maersk's own quarterly figures (investor.maersk.com "Quarterly Figures" spreadsheets).

Writes data/processed/maersk_quarterly.csv (private repo only): one row per quarter, Ocean and group lines.
Where two files overlap, the newer (restated) file wins. Run: python -m cargospread.maersk_ir
"""
import re

import pandas as pd
import requests

from cargospread.paths import PROCESSED, RAW

FILES = [  # (title on the investor site, static file id), oldest first
    ("Maersk Quarterly Figures Q1 2024 to Q4 2025", "d3d55c55-dbbe-4f21-9fdc-e0095858da32", 2024),
    ("Maersk Quarterly Figures Q1 2025 to Q3 2026", "e5f6111d-4e7c-4f90-bc2f-b8789571bf1a", 2025),
]
ROWS = {  # our name: (section header that precedes it, label prefix)
    "group_revenue": ("INCOME STATEMENT", "Revenue"),
    "group_ebitda": ("INCOME STATEMENT", "Profit before depreciation"),
    "group_ebit": ("INCOME STATEMENT", "Profit before financial items"),
    "freight_revenue": ("OCEAN HIGHLIGHTS", "Freight revenue"),
    "other_revenue": ("OCEAN HIGHLIGHTS", "Other revenue"),
    "revenue": ("OCEAN HIGHLIGHTS", "Revenue"),
    "handling_costs": ("OCEAN HIGHLIGHTS", "Container handling costs"),
    "bunker_costs": ("OCEAN HIGHLIGHTS", "Bunker costs"),
    "network_costs": ("OCEAN HIGHLIGHTS", "Network costs"),
    "sga": ("OCEAN HIGHLIGHTS", "Selling, general"),
    "cogs_other": ("OCEAN HIGHLIGHTS", "Cost of goods sold"),
    "total_opex": ("OCEAN HIGHLIGHTS", "Total operating costs"),
    "other_income": ("OCEAN HIGHLIGHTS", "Other income"),
    "ebitda": ("OCEAN HIGHLIGHTS", "Profit before depreciation"),
    "ebit": ("OCEAN HIGHLIGHTS", "Profit/loss before financial items"),
    "volume_kffe": ("OCEAN HIGHLIGHTS", "Loaded volumes"),
    "freight_rate": ("OCEAN HIGHLIGHTS", "Loaded freight rate"),
    "bunker_price": ("OCEAN HIGHLIGHTS", "Bunker price"),
    "bunker_consumption_kt": ("OCEAN HIGHLIGHTS", "Bunker consumption"),
    "capacity_kteu": ("OCEAN HIGHLIGHTS", "Average operated fleet capacity"),
}


def parse(path, first_year):
    df = pd.read_excel(path, sheet_name="Quarterly figures USD", header=None)
    hdr = df.iloc[9, 2:].tolist()
    cols, year = [], first_year
    for h in hdr:  # Q1 Q2 Q3 Q4 Full year Q1 ...
        if isinstance(h, str) and re.fullmatch(r"Q[1-4]", h.strip()):
            cols.append(f"{year}Q{h.strip()[1]}")
        elif isinstance(h, str) and h.strip().lower().startswith("full"):
            cols.append(None)
            year += 1
        else:
            cols.append(None)
    out, section = {}, None
    for _, r in df.iterrows():
        lab = str(r[1]).strip()
        if lab.isupper() and len(lab) > 5:
            section = lab
        for key, (sec, prefix) in ROWS.items():
            if section and section.startswith(sec) and lab.lower().startswith(prefix.lower()) and key not in out:
                out[key] = {c: r[2 + i] for i, c in enumerate(cols) if c}
    t = pd.DataFrame(out)
    t.index.name = "quarter"
    return t.apply(pd.to_numeric, errors="coerce").dropna(how="all")


def main():
    (RAW / "maersk_ir").mkdir(parents=True, exist_ok=True)
    frames = []
    for title, fid, y in FILES:
        f = RAW / "maersk_ir" / f"{fid}.xlsx"
        if not f.exists():
            r = requests.get(f"https://investor.maersk.com/static-files/{fid}", headers={"User-Agent": "Mozilla/5.0"}, timeout=120)
            r.raise_for_status()
            f.write_bytes(r.content)
        t = parse(f, y)
        t["source_file"] = title
        frames.append(t)
        print(title, t.index.min(), t.index.max(), t.shape)
    allq = pd.concat(frames)
    allq = allq[~allq.index.duplicated(keep="last")].sort_index()  # newer file wins
    allq.to_csv(PROCESSED / "maersk_quarterly.csv")
    print(allq[["revenue", "ebitda", "volume_kffe", "freight_rate", "bunker_price", "bunker_consumption_kt"]].to_string())


if __name__ == "__main__":
    main()
