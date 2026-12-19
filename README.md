# Cargospread: a terminal for what oil, freight and a half-empty container do to an exporter's margin

Cargospread is a browser terminal for Indian exporters who pay for the ship, and for the traders and analysts on the other side. Its first finding: when the Strait of Hormuz closed in 2026, the all-in rate for a 40ft container from Nhava Sheva to Jebel Ali rose by $5,482 by April, and Maersk's fuel charges explain only $173 of it (3.2%); its Hormuz emergency increase alone was 55%. An oil hedge would have covered the small part. Every rule was written before its result.

Open the terminal: https://sanjanamaini.github.io/cargospread/

![Where the April 2026 India to UAE container rate jump came from: the 2025 level, a small fuel rise, the Hormuz emergency increase and the rest of the market](results/figures/01_where_the_jump_came_from.png)

The figure is drawn by `src/cargospread/figures.py` from `results/metrics.json`.

## The question

A company that sells on CIF terms pays for the ship, and its price per carton is fixed months ahead, so every rise in freight comes out of its margin. The usual advice is to hedge fuel with oil futures. That helps only if fuel is what moves the freight bill, if crude follows ship fuel, and if the company is big enough to trade a futures contract. A trader on the other side wants the same answers as positions: what an oil, rupee or freight shock does to a book, and what a carrier's profit should look like when freight and fuel move.

## What the terminal does

Type a command and press Enter, or click a function key. HOME gives the headline numbers. MON is the market monitor. BOX counts how many whole cartons fit in a 20ft or 40ft container, by space and by weight. SHIP turns that into a margin per carton at any fill level, splitting the ocean cost into fuel, emergency charges and the rest. ROUTE builds a trip leg by leg from labelled routes such as nsa_nyc_a (through Suez), nsa_nyc_b (around Africa) and nsa_jea_b (the 2026 landbridge through Khor Fakkan). OIL shows what Brent does to the fuel charge. HEDGE prices a fixed fuel charge from both sides: the trader's lowest fair price and the exporter's highest sensible one. DESK takes positions across oil, the rupee, container lines, Indian logistics and exporter shares, fuel swaps and freight, and replays the Covid crash, the Ukraine war, the Red Sea diversions and the Hormuz closure. FA forecasts Maersk's Ocean profit from its unit economics. FIND and SRC hold the findings, figures, sources and limits.

## The data

The public build ships the tool, the code and the results. The datasets stay private by design: the route and road distance matrices, the price series, the carrier and company report tables, and every market price. The code rebuilds them from their public sources with `make data`. The sources are Maersk's quarterly fuel-charge notices and 2026 surcharge notices, Maersk's quarterly figures, the US Energy Information Administration (Brent and WTI), Drewry rates as reported by Hellenic Shipping News, UN Comtrade (a derived export price only), Wikidata and the UN/LOCODE list (port coordinates), Eurostat's sea-lane network, OpenStreetMap road distances through OSRM, and the US government's Distances Between Ports for checking. `DATA.md` lists each one with its terms. Market prices for the desk come from Yahoo Finance for private research only; they are not in this repository and the public desk works on shocks you enter.

## How it works

The chain runs from crude oil to ship fuel to the fuel charge on one container, each link a least-squares line fitted on Maersk's own notices. Carton fit counts whole cartons in rows, every allowed orientation and a two-block layout, capped by payload. Sea distances are shortest paths over the sea-lane network, with Suez and the Red Sea open or closed. The fuel estimate for a route Maersk does not list was chosen by a leave-one-out test among five methods. The Maersk forecast holds each driver at last quarter's value, moves bunker by the end-of-quarter oil price, and is scored against two naive baselines. The desk uses historical-simulation value at risk over 500 trading days. The rules for each test sit in `PREREGISTRATION.md`, committed before the result, and later changes sit in `DEVIATIONS.md`.

## What it found

The 2026 jump was a freight-market shock: fuel explains 3.2% of the April rise on the India to UAE route. Crude stands in for ship fuel even in the war: a line fitted on 13 pre-war quarters predicted the 3 war quarters with a mean error of 5.9%. An oil hedge covers at least 80% of the swing in the fuel charge on 4 of the 8 routes, and the carrier rewriting its fuel formula in 2026 hurt the hedge more than oil did. For a route Maersk does not list, a median per-mile rate of 0.165 tonnes of fuel per 40ft per 1,000 nautical miles missed by 21% on average, against 40% for a straight line. A small exporter cannot trade the hedge itself: one 1,000-barrel Brent contract matches about 574 Gulf containers a quarter.

Maersk's Ocean profit cannot be called a quarter ahead from unit economics alone: the forecast missed by $760 million on average against $772 million for simply repeating last quarter (7 quarters, a small sample), because freight rates drive it and nobody forecasts them. The same model reproduces Maersk's own freight-rate sensitivity (0.33bn per 100 USD/FFE against Maersk's 0.3bn), and Maersk's net bunker guidance implies its fuel fee passes about 60% of a fuel rise on to customers.

## What it does not show

The exporter in the worked example is made up; its carton, costs and insurance are illustrative. The fuel charges are one carrier's tariffs. The all-in rates are secondhand Drewry figures, and India to the US has one dated point. The oil scenarios replay 2010 to 2025, so they show a normal-times spread. The Maersk backtest has 7 shared quarters. Nothing here is advice.

## Run it

```bash
make setup      # Python 3.12 virtual environment with pinned packages
make data       # rebuild the private datasets from their public sources
make all        # analyse, draw figures, export the terminal's data, run tests and the parity check
make desk       # optional: market prices from Yahoo Finance for your own research (stays on your machine)
make open       # refresh market prices if older than 6 hours, then open the terminal at http://127.0.0.1:8761
```

Without `make data` the terminal runs on the published results (`web/data.public.json`).

## What is in here

```
src/cargospread/        fetch, parse, distances, engine (packing, model, fuel chain, hedge), company forecast, desk, analysis
web/                    the terminal; engine.js mirrors the Python engine and parity.mjs checks it
docs/                   the same terminal, served by GitHub Pages
results/                metrics.json, figures and result tables
PREREGISTRATION.md      rules fixed before each result
DEVIATIONS.md           what changed after, and why
tests/                  engine, privacy and result checks
```

Data credit: Maersk, US EIA (public domain), Drewry via Hellenic Shipping News, UN Comtrade (derived figure only), Wikidata (CC0), UN/LOCODE, Eurostat MARNET (EUPL-1.2), OpenStreetMap (ODbL) through OSRM, NGA Pub. 151 (public domain). Code under the MIT licence. Sanjana Maini, 2026.
