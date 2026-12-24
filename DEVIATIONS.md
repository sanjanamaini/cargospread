# Deviations from PREREGISTRATION.md

Each change after the rules were committed (2026-12-18) is listed with its date and reason. The registered result is always reported first; anything below is extra.

## 2026-12-18: Q1 also fitted per pricing method (addition)

Maersk renamed and changed its fuel charge in 2026: the Bunker Adjustment Factor (one fuel, VLSFO, window 26th to 25th) became the Fossil Fuel Fee (a blend of VLSFO and LSMGO, window 11th to 10th). The registered fit over every notice fails on both routes because of that switch. I added one fit per method so the reader can see that each method on its own is close to a formula. The registered verdict (the formula does not hold across all notices, so the engine uses published charges) stands.

## 2026-12-18: Q4 also reported without the quarter where the method changed (addition)

The change from 2026-01-01 to 2026-04-01 mixes a fuel move with Maersk's method change (the US-route charge fell from 600 to 453 USD while fuel moved from 461.54 to 438.20 USD a tonne). The registered all-notice figure is reported first; the version without that one change is shown beside it and is not used for the verdict.

## 2026-12-18: Q3 sensitivity rows (addition)

Two assumptions sit inside the registered Q3 number: the 2026 Gulf fuel charge is read from Maersk's "Intra Gulf" line (the 2026 tables no longer name trade F4R), and India to the UAE pays the intra-trade Emergency Bunker Surcharge (200 USD per 40ft). Q3 also reports the share with the 2023 to 2025 F4R formula instead of "Intra Gulf", and with the long-haul surcharge (400 USD). The verdict uses the registered number; the largest share across the variants is shown so the verdict can be checked against them.

## 2026-12-18: wording of the supplier's highest price (clarification)

The rule said the supplier's highest acceptable fixed price is "the fixed price at which its 5th-percentile quarterly margin equals the margin it would accept". A fixed price has no spread, so the engine reads this as two parts: the highest price is the fixed charge that leaves exactly the accepted margin per carton, and the supplier wants a hedge only when its unhedged 5th-percentile margin is below that accepted margin.

## 2026-12-18: forward oil price for the trader (clarification)

The rules said "expected charge" without saying at which oil price. The engine uses the forward price: the latest EIA Brent spot times the ratio of WTI futures contract 4 to contract 1 (EIA publishes WTI futures, not Brent futures). This is stated on the page.

## 2026-12-18: UN Comtrade rows are not committed (data handling)

UN Comtrade's licence restricts republishing its original records. The raw rows stay in `data/interim/` (not committed); the repo commits only the derived median export price per kg.

## 2026-12-18: place coordinates (data handling)

- Kochi (INCOK) and Delhi ICD Tughlakabad (INTKD) have no Wikidata item carrying their UN/LOCODE, so their coordinates come from the UN/LOCODE list itself (marked "UN/LOCODE only" in data/processed/places.csv).
- Airports are never used as places: Wikidata and UN/LOCODE now give the code CNSHA to Shanghai Hongqiao airport, so Shanghai's port is taken under its port code CNSHG (both sources agree within a few km). The registered destination (Shanghai) is unchanged.
- Sydney resolves to a terminal inside Sydney Harbour, about 10 nautical miles from the Port Botany container terminal; kept, since the gap is small against a route of several thousand miles.

## 2026-12-23: corrections after an audit

- Q3 has two more sensitivity rows. The charge in force from April to June 2026 was set on fuel prices from before the war, so the share is also computed with the next quarter's charge (review window 11 February to 10 May 2026), alone and with the long-haul emergency surcharge. The registered figure and its verdict are unchanged; the largest share across all variants is now 9.2%.
- The share of a fuel rise that Maersk's fuel fee passes on was given as 60%. Maersk rounds the guidance behind it to 0.1bn, so it is now given as a range, 40% to 80%.
- Currency prices were dated in UTC, which moved some Monday prices to Sunday in summer. They are now dated in the exchange's own time zone, and the desk uses one calendar of weekdays on which at least half the instruments traded. The registered window (the last 500 trading days) had contained weekend rows and now contains none.
- The 1-day change on the market monitor showed only the currency's move for shares priced in other currencies. It now compares each instrument's own last two closes.
- The wording of PREREGISTRATION.md was edited in five places to remove references to people; no rule changed.
- The hand-entered tables of quoted public figures (`data/manual/`) now ship with the public code, each row with its source. A rebuild from the public sources in a clean copy on 2026-12-23 reproduced every finding; the only differences were values that depend on the latest oil price.
