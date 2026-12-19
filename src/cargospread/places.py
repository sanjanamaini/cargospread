"""Verified places: coordinates from Wikidata (CC0), matched by UN/LOCODE, cross-checked with the UN/LOCODE list.

Run: python -m cargospread.places   (writes data/processed/places.csv)
"""
import io
import math
import re
import pandas as pd
import requests

from cargospread.paths import PROCESSED, RAW

UA = {"User-Agent": "container-fuel-hedge research script", "Accept": "text/csv"}

# kind: port (sea network) or inland (road only). role: why it is on the list.
PLACES = [
    ("INNSA", "Nhava Sheva (JNPT)", "port", "India export port"),
    ("INMUN", "Mundra", "port", "India export port"),
    ("INMAA", "Chennai", "port", "India export port"),
    ("INVTZ", "Visakhapatnam", "port", "India export port"),
    ("INCCU", "Kolkata", "port", "India export port"),
    ("INCOK", "Kochi", "port", "India export port"),
    ("AEJEA", "Jebel Ali", "port", "Gulf destination (inside Hormuz)"),
    ("AEKLF", "Khor Fakkan", "port", "UAE port outside Hormuz (2026 landbridge)"),
    ("SAJED", "Jeddah", "port", "Red Sea destination"),
    ("LKCMB", "Colombo", "port", "transshipment hub"),
    ("SGSIN", "Singapore", "port", "transshipment hub"),
    ("CNSHG", "Shanghai", "port", "Far East destination"),
    ("NLRTM", "Rotterdam", "port", "North Europe destination"),
    ("ITGOA", "Genoa", "port", "Mediterranean destination"),
    ("USNYC", "New York and New Jersey", "port", "US East Coast destination"),
    ("USSAV", "Savannah", "port", "US East Coast destination"),
    ("ZADUR", "Durban", "port", "South Africa (Q5)"),
    ("NGAPP", "Lagos (Apapa)", "port", "West Africa (Q5)"),
    ("KEMBA", "Mombasa", "port", "East Africa (Q5)"),
    ("BRSSZ", "Santos", "port", "East Coast South America (Q5)"),
    ("PECLL", "Callao", "port", "West Coast South America (Q5)"),
    ("COCTG", "Cartagena", "port", "Caribbean (Q5)"),
    ("AUSYD", "Sydney", "port", "Oceania (Q5)"),
    ("INTKD", "Delhi ICD Tughlakabad", "inland", "inland container depot"),
    ("INPNQ", "Pune", "inland", "factory city"),
    ("INAMD", "Ahmedabad", "inland", "factory city"),
    ("INBLR", "Bengaluru", "inland", "factory city"),
    ("INHYD", "Hyderabad", "inland", "factory city"),
]


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def wikidata():
    codes = " ".join(f'"{c}"' for c, *_ in PLACES)
    q = ("SELECT ?code ?item ?itemLabel ?coord WHERE { VALUES ?code {" + codes + "} ?item wdt:P1937 ?code; wdt:P625 ?coord. "
         'SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }')
    r = requests.get("https://query.wikidata.org/sparql", params={"query": q}, headers=UA, timeout=90)
    r.raise_for_status()
    (RAW / "places").mkdir(exist_ok=True)
    (RAW / "places" / "wikidata.csv").write_text(r.text)
    return pd.read_csv(io.StringIO(r.text))


def unlocode():
    f = RAW / "places" / "un_locode_code_list.csv"
    if not f.exists():
        r = requests.get("https://raw.githubusercontent.com/datasets/un-locode/main/data/code-list.csv", timeout=120)
        r.raise_for_status()
        f.write_bytes(r.content)
    df = pd.read_csv(f, dtype=str, keep_default_na=False)
    df["code"] = df.Country + df.Location
    return df.drop_duplicates("code", keep="last").set_index("code")


def locode_coord(s):
    m = re.fullmatch(r"(\d{2})(\d{2})([NS]) (\d{3})(\d{2})([EW])", s.strip())
    if not m:
        return None
    lat = (int(m[1]) + int(m[2]) / 60) * (1 if m[3] == "N" else -1)
    lon = (int(m[4]) + int(m[5]) / 60) * (1 if m[6] == "E" else -1)
    return lat, lon


def main():
    wd = wikidata()
    wd[["lon", "lat"]] = wd.coord.str.extract(r"Point\(([-\d.]+) ([-\d.]+)\)").astype(float)
    lc = unlocode()
    rows, missing = [], []
    for code, name, kind, role in PLACES:
        cand = wd[(wd.code == code) & ~wd.itemLabel.fillna("").str.contains("airport", case=False)]  # never an airport
        lco = locode_coord(lc.loc[code, "Coordinates"]) if code in lc.index else None
        if cand.empty:
            if not lco:
                missing.append(code)
                continue
            # Wikidata has no item for this code: use the official UN/LOCODE coordinates (DEVIATIONS.md)
            rows.append({"code": code, "name": name, "kind": kind, "role": role, "lat": round(lco[0], 5), "lon": round(lco[1], 5),
                         "source": "UN/LOCODE", "wikidata_item": "", "wikidata_label": "", "unlocode_lat": round(lco[0], 4),
                         "unlocode_lon": round(lco[1], 4), "gap_km_vs_unlocode": None, "flag": "UN/LOCODE only"})
            continue
        label = cand.itemLabel.fillna("")
        port_items = cand[label.str.contains(r"\b(?:port|harbou?r)\b", case=False, regex=True)
                          & ~label.str.contains("airport", case=False)]
        pick = port_items.iloc[0] if (kind == "port" and len(port_items)) else cand.iloc[0]
        gap = haversine_km(pick.lat, pick.lon, *lco) if lco else None
        rows.append({"code": code, "name": name, "kind": kind, "role": role, "lat": round(pick.lat, 5), "lon": round(pick.lon, 5),
                     "source": "Wikidata", "wikidata_item": pick["item"].rsplit("/", 1)[-1], "wikidata_label": pick.itemLabel,
                     "unlocode_lat": round(lco[0], 4) if lco else None, "unlocode_lon": round(lco[1], 4) if lco else None,
                     "gap_km_vs_unlocode": round(gap, 1) if gap is not None else None,
                     "flag": "check: over 25 km from UN/LOCODE" if gap is not None and gap > 25 else ""})
    if missing:
        raise SystemExit(f"no coordinates in either source for {missing}")
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "places.csv", index=False)
    print(df[["code", "name", "wikidata_label", "lat", "lon", "gap_km_vs_unlocode", "flag"]].to_string(index=False))


if __name__ == "__main__":
    main()
