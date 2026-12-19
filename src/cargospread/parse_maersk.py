"""Parse Maersk's quarterly fuel charge notices into two tables.

data/processed/maersk_fuel_prices.csv   one row per notice and fuel: review window, effective date, average price
data/processed/maersk_fuel_charges.csv  one row per notice and trade: charge per 20ft and 40ft dry container

Two page layouts exist: label/value cells (2023 to June 2026) and a plain table (September 2026 on).
Run: python -m cargospread.parse_maersk
"""
import html
import json
import re
from datetime import date, datetime

import pandas as pd

from cargospread.fetch import MAERSK_FUEL_NOTICES, maersk_url
from cargospread.paths import PROCESSED, RAW

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

CELL = re.compile(
    r'table__cell__label">\s*(.*?)\s*</div>\s*<div class="table__cell__value\s*">\s*(.*?)\s*</div>', re.S)


def clean(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def number(s):
    """'509,82' -> 509.82, '1157.90' -> 1157.9, '1,157.90' -> 1157.9, '382 USD' -> 382."""
    m = re.search(r"\d[\d.,]*", s)
    if not m:
        return None
    t = m.group(0).rstrip(".,")
    if "," in t and "." in t:
        t = t.replace(",", "")
    elif "," in t:
        head, tail = t.rsplit(",", 1)
        t = head.replace(",", "") + ("." if len(tail) <= 2 else "") + tail
    return float(t)


def effective(s):
    """'01-Oct-25', '01-July-25', '01-April-26', '01-October-26' -> date."""
    d, mon, y = re.split(r"[-\s]+", s.strip())[:3]
    y = int(y)
    y = y + 2000 if y < 100 else y
    return date(y, MONTHS[mon[:3].lower()], int(d))


def day_month(s):
    """'26 May' or '11 | November' -> (day, month)."""
    parts = [p for p in re.split(r"[\s|]+", s.strip()) if p]
    return int(parts[0]), MONTHS[parts[1][:3].lower()]


def window(from_s, to_s, eff):
    """Review windows end before the effective date; years are inferred from it."""
    td, tm = day_month(to_s)
    to = date(eff.year, tm, td)
    if to >= eff:
        to = date(eff.year - 1, tm, td)
    fd, fm = day_month(from_s)
    fr = date(to.year, fm, fd)
    if fr >= to:
        fr = date(to.year - 1, fm, fd)
    return fr, to


def rows_a(s):
    """Label/value layout: yield (position, {label: value}) per table row."""
    for m in re.finditer(r'<tr class="table__tr">(.*?)</tr>', s, re.S):
        cells = {}
        for lab, val in CELL.findall(m.group(1)):
            cells.setdefault(clean(lab), clean(val))
        yield m.start(), cells


def section_marks(s):
    return [(m.start(), clean(m.group(1))) for m in re.finditer(r">\s*(From [A-Z][^<]{2,60}?)\s*<", s)]


DROPPED = []


def parse_notice(slug):
    s = (RAW / "maersk" / (slug.replace("/", "_") + ".html")).read_text(encoding="utf-8")
    s = s[s.find("<body"):]  # the page's meta tags carry a stale sentence from an older notice
    notice_date = datetime.strptime(slug[:10], "%Y/%m/%d").date()
    url = maersk_url(slug)
    head = clean(re.search(r"Maersk has reviewed its (.*?)effective (\d{1,2} \w+ \d{4})", s, re.S).group(0))
    eff_main = datetime.strptime(re.search(r"effective (\d{1,2} \w+ \d{4})", head).group(1), "%d %B %Y").date()
    charge = "FFF" if "Fossil Fuel Fee" in head else "BAF"

    prices, charges = [], []
    marks = section_marks(s)
    for pos, c in rows_a(s):
        avg_key = next((k for k in c if k.startswith("Average")), None)
        if avg_key and "Fuel Type" in c:
            fr_key = next(k for k in c if k.startswith("Review Period From") or k.startswith("From Date"))
            to_key = next(k for k in c if k.startswith("Review Period To") or k.startswith("To Date"))
            eff = effective(c["Effective Date"])
            fr, to = window(c[fr_key], c[to_key], eff)
            if eff > eff_main:
                # the December 2023 page repeats the July 2023 price under the date 01-Jul-24
                DROPPED.append({"notice_url": url, "effective_date": eff, "avg": number(c[avg_key]),
                                "reason": "effective date after the notice's own effective date"})
                continue
            kind = "Latest" if eff == eff_main else "Previous"
            prices.append({
                "notice_date": notice_date, "charge": charge, "row": "previous" if "Previous" in kind else "latest",
                "effective_date": eff, "review_from": fr, "review_to": to,
                "fuel": "LSMGO" if "LSMGO" in c["Fuel Type"] else "VLSFO",
                "avg_usd_per_tonne": number(c[avg_key]), "notice_url": url,
            })
        elif "Trade" in c and "40DRY" in c:
            sec = [name for p, name in marks if p < pos]
            v20, v40 = c.get("20DRY", ""), c["40DRY"]
            cur = (re.search(r"[A-Z]{3}", v40) or re.search(r"[A-Z]{3}", "USD")).group(0)
            charges.append({
                "notice_date": notice_date, "charge": charge, "effective_date": eff_main,
                "section": sec[-1] if sec else "", "trade": c["Trade"], "currency": cur,
                "dry20": number(v20), "dry40": number(v40), "notice_url": url,
            })

    # plain-table layout (September 2026 on)
    for t in re.findall(r"<table>(.*?)</table>", s, re.S):
        for tr in re.findall(r"<tr>(.*?)</tr>", t, re.S):
            tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(tds) >= 4 and tds[0] and re.fullmatch(r"[A-Z]{3}", tds[1] or "") and number(tds[3]) is not None:
                charges.append({
                    "notice_date": notice_date, "charge": charge, "effective_date": eff_main,
                    "section": "", "trade": tds[0], "currency": tds[1],
                    "dry20": number(tds[2]), "dry40": number(tds[3]), "notice_url": url,
                })
    return prices, charges


def main():
    P, C = [], []
    for slug in MAERSK_FUEL_NOTICES:
        p, c = parse_notice(slug)
        if not p or not c:
            raise SystemExit(f"parse failed: {slug} prices={len(p)} charges={len(c)}")
        P += p
        C += c
        print(slug, "fuel rows", len(p), "trades", len(c))
    prices = pd.DataFrame(P).drop_duplicates(["effective_date", "fuel", "avg_usd_per_tonne"])
    prices = prices.sort_values(["effective_date", "fuel", "notice_date"]).drop_duplicates(
        ["effective_date", "fuel"], keep="last")
    charges = pd.DataFrame(C).drop_duplicates()
    prices.to_csv(PROCESSED / "maersk_fuel_prices.csv", index=False)
    pd.DataFrame(DROPPED).to_csv(PROCESSED / "maersk_dropped_rows.csv", index=False)
    charges.to_csv(PROCESSED / "maersk_fuel_charges.csv", index=False)
    meta = json.loads((RAW / "maersk" / "_sources.json").read_text())
    print("prices", len(prices), "charges", len(charges), "sources", len(meta))


if __name__ == "__main__":
    main()
