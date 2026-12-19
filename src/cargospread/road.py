"""Road distances from OSRM (OpenStreetMap router run by FOSSGIS e.V.), approved by Sanjana on 2026-12-19.

Only the coordinates of the public places in data/processed/places.csv are sent: one table request for the
Indian places and one for Khor Fakkan and Jebel Ali. Run: python -m cargospread.road  (writes data/processed/road_distances.csv)
"""
import json
import time

import pandas as pd
import requests

from cargospread.paths import PROCESSED, RAW
from cargospread.places import haversine_km

OSRM = "https://router.project-osrm.org/table/v1/driving/"
UA = {"User-Agent": "container-fuel-hedge research script (one-off table request)"}
GROUPS = {
    "india": ["INTKD", "INPNQ", "INAMD", "INBLR", "INHYD", "INNSA", "INMUN", "INMAA", "INVTZ", "INCCU", "INCOK"],
    "uae": ["AEKLF", "AEJEA"],
}


def table(codes, places):
    pts = ";".join(f"{places.loc[c, 'lon']:.5f},{places.loc[c, 'lat']:.5f}" for c in codes)
    r = requests.get(OSRM + pts, params={"annotations": "distance"}, headers=UA, timeout=90)
    r.raise_for_status()
    j = r.json()
    if j.get("code") != "Ok":
        raise SystemExit(f"OSRM: {j.get('code')} {j.get('message')}")
    return j


def main():
    places = pd.read_csv(PROCESSED / "places.csv").set_index("code")
    (RAW / "osrm").mkdir(parents=True, exist_ok=True)
    rows = []
    for name, codes in GROUPS.items():
        j = table(codes, places)
        (RAW / "osrm" / f"table_{name}.json").write_text(json.dumps(j))
        for i, a in enumerate(codes):
            for k, b in enumerate(codes):
                if a == b:
                    continue
                m = j["distances"][i][k]
                straight = haversine_km(places.loc[a, "lat"], places.loc[a, "lon"], places.loc[b, "lat"], places.loc[b, "lon"])
                road = None if m is None else m / 1000
                ratio = None if road is None else road / straight
                rows.append({"from": a, "to": b, "road_km": None if road is None else round(road, 1),
                             "straight_km": round(straight, 1), "ratio": None if ratio is None else round(ratio, 3),
                             "snap_from_m": round(j["sources"][i]["distance"], 1), "snap_to_m": round(j["destinations"][k]["distance"], 1),
                             "flag": ("road shorter than straight line" if ratio is not None and ratio < 1
                                      else "over 1.8 x straight line" if ratio is not None and ratio > 1.8 else "")})
        time.sleep(1.5)  # OSRM demo server: at most one request a second
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "road_distances.csv", index=False)
    print(df.sort_values("ratio").to_string(index=False))


if __name__ == "__main__":
    main()
