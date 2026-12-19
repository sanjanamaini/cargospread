"""Download every public source into data/raw/ (not committed).

Run: python -m cargospread.fetch
Sources: EIA (oil prices), Maersk news notices (fuel charges), UN Comtrade (biscuit exports).
A live page that is gone is read from its Internet Archive copy instead.
"""
import json
import time

import requests

from cargospread.paths import RAW

UA = {"User-Agent": "Mozilla/5.0 (compatible; container-fuel-hedge research script)"}

EIA_SERIES = {
    "RBRTEd": "Europe Brent spot price FOB, USD a barrel, daily",
    "RCLC1d": "WTI futures contract 1, USD a barrel, daily",
    "RCLC4d": "WTI futures contract 4, USD a barrel, daily",
}

# Quarterly fuel charge notices (Bunker Adjustment Factor to 2025, Fossil Fuel Fee from 2026).
MAERSK_FUEL_NOTICES = [
    "2023/03/09/bunker-adjustment-factor",
    "2023/06/02/bunker-adjustment-factor",
    "2023/12/01/bunker-adjustment-factor",
    "2024/03/01/bunker-adjustment-factor",
    "2024/06/01/bunker-adjustment-factor",
    "2024/09/02/bunker-adjustment-factor",
    "2024/12/02/bunker-adjustment-factor",
    "2025/03/01/bunker-adjustment-factor",
    "2025/06/01/bunker-adjustment-factor",
    "2025/09/01/bunker-adjustment-factor",
    "2025/12/01/bunker-adjustment-factor",
    "2026/03/01/fossil-fuel-fee-fff",
    "2026/06/01/fossil-fuel-fee-fff",
    "2026/09/01/fossil-fuel-fee-fff",
    "2026/12/01/fossil-fuel-fee-fff",
]

# 2026 Hormuz and emergency notices, read by hand into data/manual/.
MAERSK_OTHER_NOTICES = [
    "2026/03/02/strait-of-hormuz-emergency-freight-increase",
    "2026/03/10/emergency-bunker-surcharge-ebs-global",
    "2026/03/16/strait-of-hormuz-closure-ecs-surcharge-overview",
    "2026/03/16/hormuz-closure-emergency-freight-operational-update",
    "2026/04/08/iran-us-ceasefire-strait-of-hormuz-update-april",
    "2026/05/25/india-inland-fuel-surcharge-efs-ifs-may",
    "2026/06/18/ecs-adjustment-isc-and-middle-east-into-bahrain-kuwait-qatar",
    "2026/08/12/ecs-increase-india-bangladesh-sri-lanka-nepal-maldives-uae",
]

COMTRADE_PARTNERS = {"784": "United Arab Emirates", "842": "United States"}
COMTRADE_YEARS = [2019, 2020, 2021, 2022, 2023, 2024]
COMTRADE_HS = "190531"  # sweet biscuits


def _get(url, tries=3, **kw):
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (404, 410):
                return r
        except requests.RequestException:
            pass
        time.sleep(5 * (i + 1))
    return None


def fetch_eia():
    out = RAW / "eia"
    out.mkdir(exist_ok=True)
    for s in EIA_SERIES:
        r = _get(f"https://www.eia.gov/dnav/pet/hist_xls/{s}.xls")
        if r is None or r.status_code != 200:
            raise SystemExit(f"EIA download failed: {s}")
        (out / f"{s}.xls").write_bytes(r.content)
        print("eia", s, len(r.content))


def maersk_url(slug):
    return f"https://www.maersk.com/news/articles/{slug}"


def fetch_maersk():
    out = RAW / "maersk"
    out.mkdir(exist_ok=True)
    meta = {}
    for slug in MAERSK_FUEL_NOTICES + MAERSK_OTHER_NOTICES:
        url = maersk_url(slug)
        name = slug.replace("/", "_") + ".html"
        r = _get(url)
        source = url
        if r is None or r.status_code != 200 or "table__tr" not in r.text and slug in MAERSK_FUEL_NOTICES:
            # live page gone or not rendered: use the Internet Archive copy
            r = _get(f"https://web.archive.org/web/2026id_/{url}")
            source = f"https://web.archive.org/web/2026/{url}"
        if r is None or r.status_code != 200:
            print("maersk MISSING", slug)
            continue
        (out / name).write_text(r.text, encoding="utf-8")
        meta[name] = {"url": url, "read_from": source, "fetched": time.strftime("%Y-%m-%d")}
        print("maersk", slug, len(r.text), "archive" if source != url else "live")
        time.sleep(2)
    (out / "_sources.json").write_text(json.dumps(meta, indent=1))


def fetch_comtrade():
    out = RAW / "comtrade"
    out.mkdir(exist_ok=True)
    for p in COMTRADE_PARTNERS:
        for y in COMTRADE_YEARS:
            f = out / f"india_{COMTRADE_HS}_{p}_{y}.json"
            if f.exists():
                continue
            url = (
                "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
                f"?reporterCode=699&period={y}&partnerCode={p}&cmdCode={COMTRADE_HS}&flowCode=X"
            )
            for attempt in range(4):
                r = _get(url, tries=1)
                if r is not None and r.status_code == 200:
                    f.write_text(r.text)
                    print("comtrade", p, y, "ok")
                    break
                time.sleep(15)
            else:
                print("comtrade", p, y, "FAILED")
            time.sleep(7)


if __name__ == "__main__":
    fetch_eia()
    fetch_maersk()
    fetch_comtrade()
