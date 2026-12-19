"""Sea distances over Eurostat's MARNET network (marnet_plus_20km.gpkg, EUPL-1.2).

The network is a set of sea lanes (line strings). Each vertex becomes a node, each consecutive pair of vertices an
edge weighted by its great-circle length in nautical miles. A port is snapped to its nearest node; the shortest
path (Dijkstra) is the sea distance. Edges tagged with a passage (suez, babelmandeb, panama, ...) can be closed.

Run: python -m cargospread.searoute   (writes data/processed/sea_distances.csv)
"""
import heapq
import math
import sqlite3
import struct
from collections import defaultdict

import numpy as np
import pandas as pd
import requests

from cargospread.paths import PROCESSED, RAW

MARNET_URL = ("https://raw.githubusercontent.com/eurostat/searoute/master/modules/core/src/main/resources/marnet/"
              "marnet_plus_20km.gpkg")
EARTH_NM = 3440.065
ROUTINGS = {"suez": set(), "around_africa": {"suez", "babelmandeb"}}


def gc_nm(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * EARTH_NM * math.asin(min(1.0, math.sqrt(a)))


def _wkb_lines(b, o=0):
    """Yield lists of (lon, lat) from a WKB LineString or MultiLineString starting at offset o."""
    bo = "<" if b[o] == 1 else ">"
    gtype = struct.unpack_from(bo + "I", b, o + 1)[0]
    base, dims = gtype % 1000, 2 + (gtype // 1000 in (1, 2)) + (gtype // 1000 == 3) * 2
    o += 5
    if base == 2:
        n = struct.unpack_from(bo + "I", b, o)[0]
        o += 4
        pts = [struct.unpack_from(bo + "dd", b, o + i * 8 * dims) for i in range(n)]
        yield pts
    elif base == 5:
        k = struct.unpack_from(bo + "I", b, o)[0]
        o += 4
        for _ in range(k):
            bo2 = "<" if b[o] == 1 else ">"
            n = struct.unpack_from(bo2 + "I", b, o + 5)[0]
            yield [struct.unpack_from(bo2 + "dd", b, o + 9 + i * 8 * dims) for i in range(n)]
            o += 9 + n * 8 * dims
    else:
        raise ValueError(f"unexpected geometry type {gtype}")


def _gpkg_lines(blob):
    flags = blob[3]
    env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    return _wkb_lines(blob, 8 + env)


class SeaNetwork:
    def __init__(self, path=None):
        path = path or RAW / "marnet" / "marnet_plus_20km.gpkg"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(requests.get(MARNET_URL, timeout=120).content)
        con = sqlite3.connect(path)
        self.index, self.coords = {}, []
        self.adj = defaultdict(list)
        for blob, tag in con.execute("select geometry, pass from type"):
            for line in _gpkg_lines(blob):
                prev = None
                for lon, lat in line:
                    node = self._node(lon, lat)
                    if prev is not None and prev != node:
                        w = gc_nm(*self.coords[prev], *self.coords[node])
                        self.adj[prev].append((node, w, tag))
                        self.adj[node].append((prev, w, tag))
                    prev = node
        # the network is cut at the date line: join nodes at -180 and +180 on the same latitude
        for (lon, lat), i in list(self.index.items()):
            if lon == -180.0 and (180.0, lat) in self.index:
                j = self.index[(180.0, lat)]
                self.adj[i].append((j, 0.0, None))
                self.adj[j].append((i, 0.0, None))
        self.arr = np.array(self.coords)  # (lat, lon)

    def _node(self, lon, lat):
        key = (round(lon, 6), round(lat, 6))
        if key not in self.index:
            self.index[key] = len(self.coords)
            self.coords.append((key[1], key[0]))
        return self.index[key]

    def snap(self, lat, lon):
        la, lo = np.radians(self.arr[:, 0]), np.radians(self.arr[:, 1])
        p, l = math.radians(lat), math.radians(lon)
        a = np.sin((la - p) / 2) ** 2 + np.cos(p) * np.cos(la) * np.sin((lo - l) / 2) ** 2
        d = 2 * EARTH_NM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
        i = int(np.argmin(d))
        return i, float(d[i])

    def shortest(self, src, closed=frozenset()):
        dist = {src: 0.0}
        heap = [(0.0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist.get(u, math.inf):
                continue
            for v, w, tag in self.adj[u]:
                if tag in closed:
                    continue
                nd = d + w
                if nd < dist.get(v, math.inf):
                    dist[v] = nd
                    heapq.heappush(heap, (nd, v))
        return dist


def main():
    places = pd.read_csv(PROCESSED / "places.csv")
    ports = places[places.kind == "port"].reset_index(drop=True)
    net = SeaNetwork()
    snaps = {r.code: net.snap(r.lat, r.lon) for r in ports.itertuples()}
    rows = []
    for routing, closed in ROUTINGS.items():
        for a in ports.itertuples():
            dist = net.shortest(snaps[a.code][0], frozenset(closed))
            for b in ports.itertuples():
                if a.code == b.code:
                    continue
                sea = dist.get(snaps[b.code][0], math.inf)
                total = sea + snaps[a.code][1] + snaps[b.code][1]
                rows.append({"from": a.code, "to": b.code, "routing": routing,
                             "sea_nm": round(total, 1) if math.isfinite(total) else None,
                             "great_circle_nm": round(gc_nm(a.lat, a.lon, b.lat, b.lon), 1),
                             "snap_from_nm": round(snaps[a.code][1], 2), "snap_to_nm": round(snaps[b.code][1], 2)})
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "sea_distances.csv", index=False)
    print("nodes", len(net.coords), "pairs", len(df), "unreachable", int(df.sea_nm.isna().sum()))
    print("largest snap (nm):", round(max(s[1] for s in snaps.values()), 2))
    print(validate(net).to_string(index=False))
    lib = route_library(net)
    print("route library:", len(lib), "routes;", lib.variant.value_counts().to_dict())



def validate(net=None):
    """Compare network distances with NGA Pub. 151 (2001 edition, public domain), using Pub. 151's own coordinates."""
    from cargospread.paths import MANUAL, TABLES
    net = net or SeaNetwork()
    c = pd.read_csv(MANUAL / "pub151_checkpoints.csv")
    out = []
    for r in c.itertuples():
        a, sa = net.snap(r.from_lat, r.from_lon)
        b, sb = net.snap(r.to_lat, r.to_lon)
        d = net.shortest(a).get(b, math.inf) + sa + sb
        out.append({"from": r.from_name, "to": r.to_name, "pub151_nm": r.pub151_nm, "network_nm": round(d, 1),
                    "gap_pct": round((d / r.pub151_nm - 1) * 100, 2), "snap_nm": round(sa + sb, 1),
                    "over_5pct": abs(d / r.pub151_nm - 1) > 0.05})
    df = pd.DataFrame(out)
    df.to_csv(TABLES / "sea_distance_check.csv", index=False)
    return df



def loc(code):
    return code[2:].lower()


def route_library(net=None):
    """Every port pair gets lettered routes (rules in PREREGISTRATION.md, 2026-12-19 addendum):
    a shortest with every passage open; b around Africa; c through the Panama Canal; then the Hormuz landbridge."""
    net = net or SeaNetwork()
    places = pd.read_csv(PROCESSED / "places.csv")
    ports = places[places.kind == "port"]
    road = pd.read_csv(PROCESSED / "road_distances.csv").set_index(["from", "to"]).road_km
    snaps = {r.code: net.snap(r.lat, r.lon) for r in ports.itertuples()}
    pan = [(u, v, w) for u in net.adj for v, w, tag in net.adj[u] if tag == "panama"][0]
    open_d = {c: net.shortest(snaps[c][0]) for c in ports.code}
    africa_d = {c: net.shortest(snaps[c][0], frozenset({"suez", "babelmandeb"})) for c in ports.code}
    rows = []
    for a in ports.code:
        for b in ports.code:
            if a == b:
                continue
            extra = snaps[a][1] + snaps[b][1]
            na, nb = snaps[a][0], snaps[b][0]
            va = open_d[a].get(nb, math.inf) + extra
            vb = africa_d[a].get(nb, math.inf) + extra
            u, v, w = pan
            vc = min(open_d[a].get(u, math.inf) + w + open_d[b].get(v, math.inf),
                     open_d[a].get(v, math.inf) + w + open_d[b].get(u, math.inf)) + extra
            found = [("shortest sea route", va, None)]
            if math.isfinite(vb) and abs(vb / va - 1) > 0.01:
                found.append(("around Africa (Suez and Red Sea closed)", vb, None))
            if math.isfinite(vc) and vc <= 2 * va and all(abs(vc / x[1] - 1) > 0.01 for x in found):
                found.append(("through the Panama Canal", vc, None))
            if b == "AEJEA" and a != "AEKLF" and ("AEKLF", "AEJEA") in road.index:
                sea_klf = open_d[a].get(snaps["AEKLF"][0], math.inf) + snaps[a][1] + snaps["AEKLF"][1]
                found.append(("2026 landbridge: sea to Khor Fakkan, road to Jebel Ali", sea_klf, float(road[("AEKLF", "AEJEA")])))
            if len(found) > 1 and found[1][0].startswith("around Africa"):
                found[0] = ("shortest sea route, through Suez and the Red Sea", va, None)
            for i, (desc, nm, rkm) in enumerate(found):
                rows.append({"route_id": f"{loc(a)}_{loc(b)}_{'abcd'[i]}", "from": a, "to": b, "variant": "abcd"[i],
                             "description": desc, "sea_nm": round(nm, 1), "road_km": rkm,
                             "total_km": round(nm * 1.852 + (rkm or 0), 1)})
    df = pd.DataFrame(rows)
    if df.route_id.duplicated().any():
        raise SystemExit("duplicate route ids")
    df.to_csv(PROCESSED / "sea_routes.csv", index=False)
    return df


if __name__ == "__main__":
    main()
