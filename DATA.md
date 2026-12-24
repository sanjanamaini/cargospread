# Data

Every source, what was taken from it, its terms, and what is committed. Opened and checked 2026-12-18.

| Source | What | Terms | Committed |
|---|---|---|---|
| Maersk quarterly fuel charge notices, maersk.com/news/articles (15 notices, 2023-03-09 to 2026-12-01) | ship-fuel price used, review window, charge per 20ft and 40ft container for every trade | Maersk website content; robots.txt allows /news/articles; only the published figures are extracted, each with its notice URL | parsed tables in data/processed/ (raw HTML stays in data/raw/, not committed) |
| Maersk 2026 Hormuz and surcharge notices (2 Mar, 10 Mar, 16 Mar x2, 8 Apr, 25 May, 18 Jun, 12 Aug 2026) | Emergency Freight Increase, Emergency Bunker Surcharge, ECS India to UAE, LCL suspension, India inland fuel surcharge, the F4R route evidence | as above | data/manual/surcharges_2026.csv, data/manual/route_mapping.csv |
| US Energy Information Administration, series RBRTE (Brent spot), RCLC1 and RCLC4 (WTI futures), eia.gov/dnav/pet | daily prices | US government work, public domain | data/processed/brent_daily.csv, wti_futures.csv |
| Drewry Container Freight Rate Insight figures, reported by Hellenic Shipping News (hellenicshippingnews.com/?p=1142048) | all-in spot rates per 40ft: JNPT to Jebel Ali (2025 average, April and June 2026), Jeddah, Genoa, New York | quoted figures with attribution | data/manual/freight_rates.csv (with the quoted sentence) |
| UN Comtrade public API, India exports of HS 190531, partners UAE (784) and US (842), 2019-2024 | export value and net weight | licence restricts republishing original records | only the derived median price per kg (data/processed/biscuit_price_reference.csv); raw rows stay in data/interim/ |
| Maersk dry container fleet sheet (PDF) | inside dimensions and payload of 20ft, 40ft, 40ft high cube | Maersk website content | config/containers.json |
| Wikidata SPARQL endpoint (query.wikidata.org), items with UN/LOCODE (P1937) and coordinates (P625) | coordinates of 26 of the 28 places | CC0 | data/processed/places.csv (item id kept for each) |
| UN/LOCODE code list, GitHub copy of the UNECE list (github.com/datasets/un-locode) | coordinates for the cross-check; Kochi and Tughlakabad | UNECE code list, open data | only the coordinates used, in data/processed/places.csv |
| Eurostat MARNET sea-lane network (marnet_plus_20km.gpkg, github.com/eurostat/searoute) | shortest sea paths between ports | EUPL-1.2 | derived distances in data/processed/sea_distances.csv (the network file stays in data/raw/) |
| NGA Pub. 151 Distances Between Ports, 2001 edition (US government, public domain), copy hosted by EverySpec | eight distances from Bombay used to check the network | public domain | data/manual/pub151_checkpoints.csv |
| OSRM table service on OpenStreetMap (router.project-osrm.org, run by FOSSGIS e.V.) | road distances between 11 Indian places and between Khor Fakkan and Jebel Ali (two requests, only public place coordinates sent) | OpenStreetMap data ODbL; demo-server usage policy (light use, identified client) | data/processed/road_distances.csv |
| ICE Brent Crude Futures product page | contract size 1,000 barrels | public page | cited in src/cargospread/hedge.py |
| MCX crude oil and crude oil mini lot sizes (100 and 10 barrels) | contract sizes | broker guides (Zerodha Varsity, AlgoTest); not confirmed on mcxindia.com | cited in src/cargospread/hedge.py |

Known gaps: no Maersk notice for the quarter starting 2023-10-01; the December 2023 notice repeats the July 2023 price under a wrong date (dropped, see data/processed/maersk_dropped_rows.csv); from 2026 the India to Gulf trade is read from the "Intra Gulf" line; India to the US has one dated all-in rate. The NGA site (msi.nga.mil) returned 503 on 2026-12-18, so the World Port Index and the current Pub. 151 were not used; the 2001 Pub. 151 is the check. Its Bombay to Abadan figure (1,357) contradicts its own Abadan entry, which says to subtract 30 miles from the Al Basrah distances (1,564).
