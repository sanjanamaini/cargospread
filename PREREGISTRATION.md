# Rules fixed before results

Written 2026-12-18 by Sanjana Maini, before any fit, average or share in this repo was computed. The commit that adds this file comes before the commit that adds the analysis code. Changes after that point go in `DEVIATIONS.md` with the reason and the date.

## The setting

A made-up Indian supplier sells biscuits by the carton. It pays for the ship (CIF or CFR terms), so container freight is its cost. Cartons go by truck from the factory to JNPT (Nhava Sheva), then by sea in 20ft or 40ft dry containers. Two routes are studied: JNPT to Jebel Ali (UAE) and JNPT to the US East Coast. The supplier's own numbers (carton size, cost, margin) are inputs and are labelled as illustrative wherever they appear. Market numbers come from public sources only.

Two people use the tool. The supplier wants to know how oil moves its profit and what fixed fuel price it should accept. The trader trades oil futures, sells the supplier a fixed fuel price, and covers that promise with futures. The tool shows both sides of that one deal.

## What I had already seen before writing this

- Two Maersk notices: the bunker price used for Q2 2024 (593.26 USD a tonne) and for Q4 2025 (509.82 USD a tonne), and the Q4 2025 charge of 118 USD per 40ft on the "Middle East to Middle East (F4R)" trade. No other notice has been parsed.
- Drewry figures reported by Hellenic Shipping News: JNPT to Jebel Ali averaged about 734 USD per 40ft in 2025, 6,216 in April 2026 and 5,609 in June 2026; JNPT to New York 5,797 in the first half of July 2026.
- News that Brent went above 108 USD a barrel in 2026 and that India raised retail diesel in four steps in May 2026.
- UN Comtrade 2023 and 2024 export values and weights for HS 190531 (sweet biscuits) from India to the UAE and the US.

No Brent average, regression, share or hedge result had been computed.

## Data rules

1. The fuel charge is Maersk's published quarterly Bunker Adjustment Factor (2023 to 2025) and Fossil Fuel Fee (2026), per 40ft dry container (40DRY), in USD, read from each notice on maersk.com (or its Internet Archive copy if the live page is gone). Every value keeps its notice URL.
2. The bunker price for a quarter is the average VLSFO price the notice says it used, with the review window the notice states.
3. Brent is the EIA daily Europe Brent spot price (series RBRTE). The Brent average for a quarter is the plain mean of trading days inside that notice's review window, inclusive.
4. Route mapping: Gulf route = the Maersk trade that carries cargo from India to the UAE; US route = "Middle East/Indian Subcont. to North America". If a notice does not let me confirm which trade covers India to the UAE, I say so and report the Gulf result as conditional on that mapping.
5. Freight rates (all-in spot) are used only when a named publisher (Drewry, S&P Global Platts or the carrier) is the source and the figure carries a date. Secondhand reports are allowed if they quote the publisher by name; each one is listed in `data/manual/` with its URL and the date I opened it.
6. No figure is typed from memory. A figure without a source row is not used.

## Questions and decision rules

### Q1. Does the fuel charge follow the bunker price by a fixed formula?

Fit `charge_40ft = a + b x bunker_price` per route on every notice available, and report the slope, intercept and largest absolute error.
- If the largest error is at most 5 USD per container, the charge is treated as a formula of the bunker price in the engine.
- Otherwise the engine uses the published charge directly and the formula is reported as approximate, with its error.

### Q2. Can crude oil stand in for ship fuel?

Fit `bunker_price = c + d x brent_window_average` on notices whose review window ends on or before 2026-02-25 (before the war). Test on notices whose review window ends after that date.
- Main measure: mean absolute percentage error of the predicted bunker price on the test notices, with the count of test notices stated.
- At most 10%: crude is a usable stand-in, even in the crisis.
- Above 10% and up to 20%: usable only with a wide safety margin; the tool says so on the page.
- Above 20%: a crude hedge fails exactly when it is needed; the tool says so, and that result is published as the finding.

### Q3. How much of the 2026 jump in Gulf container cost was fuel?

For JNPT to Jebel Ali, 40ft: total jump = Drewry all-in spot rate for April 2026 (and separately June 2026) minus the 2025 average of 734 USD. Fuel part = fuel charge in force that month minus the 2025 average fuel charge, plus any Maersk Emergency Bunker Surcharge in force that month for that trade. Emergency or contingency surcharges that are not fuel (war risk, Hormuz contingency) are counted as non-fuel.
- Fuel share below 25%: the crisis was a freight-market shock, and an oil hedge would have covered a small part of it.
- 25% to 60%: partly fuel.
- Above 60%: mainly fuel.
- If Drewry's rate cannot be confirmed as all-in, the share is reported with that caveat. If no dated all-in rate exists for a month, no share is computed for it.

### Q4. How well does an oil hedge reduce the swings in the fuel charge?

On quarter-to-quarter changes across all notices: hedge ratio = slope of the change in the charge per container on the change in the Brent window average (USD per container per USD a barrel); effectiveness = R squared of that fit.
- I report n (the number of changes), the ratio, the effectiveness and a bootstrap 90% interval (2,000 resamples, seed 20261218).
- Effectiveness at least 0.80: "a crude hedge removes most of the swing in the fuel charge."
- Below 0.80: "a crude hedge leaves a large part of the swing", stated plainly.
- With fewer than 12 changes the result is labelled small-sample in every place it appears.

## Engine rules (tool outputs, not findings)

- Container inside sizes and payload limits come from a published carrier specification, cited in `config/containers.json`.
- Carton fit counts whole cartons only, tries all six orientations (or only the upright ones if the carton must stay upright), and respects a maximum stack height and the payload limit. The binding limit (space or weight) is reported.
- Fill = cartons loaded / maximum cartons. A container's freight is charged per box, so freight per carton = container cost / cartons loaded.
- Oil scenarios for the trader and the supplier use a block bootstrap of Brent quarterly log changes from 2010-01-01 to 2025-12-31 (blocks of 4 quarters, 10,000 paths, seed 20261218). The war period is not in the calibration window, so the tool also shows a separate "2026 replay" path.
- Trader's lowest fair fixed price = expected charge + a risk charge equal to 1.65 times the standard deviation of what remains after the futures cover. Supplier's highest acceptable fixed price = the fixed price at which its 5th-percentile quarterly margin equals the margin it would accept; both formulas are shown on the page.

## What counts as nothing here

If Q2 fails above 20% and Q4 is below 0.80, the published finding is that crude oil is a poor hedge for an Indian exporter's freight cost, and the tool's hedge section says this before it shows any hedge number.

## Addendum, 2026-12-18 (later): distances, fixed before any distance was computed

Sanjana asked for distances between several points, pre-loaded with verified real places. What I had seen before writing this: that Eurostat's sea-route network tags the Suez, Bab-el-Mandeb, Panama, Malacca and Gibraltar passages, and that Wikidata gives coordinates for Nhava Sheva, Mundra, Jebel Ali, Khor Fakkan, Colombo, Rotterdam, Genoa, New York, Savannah, Singapore, Jeddah and Chennai. No distance had been computed.

### Places
- Port coordinates come from Wikidata (CC0), matched by UN/LOCODE (property P1937); when a code has both a city item and a "Port of" item, the port item is used. Where the UN/LOCODE list itself gives coordinates, the two are compared and any gap above 25 km is flagged.
- Sea distances are shortest paths over Eurostat's MARNET network (marnet_plus_20km, EUPL-1.2), in nautical miles, after snapping each port to its nearest network node. The snap distance is reported. Primary routing allows Suez and Bab-el-Mandeb; a second distance avoids both (around Africa). If the US NGA "Distances Between Ports" (Pub. 151) can be read, computed distances are compared with it for every pair it lists and gaps above 5% are reported.

### Q5. Does Maersk's fuel charge track sea distance?
For the trades leaving India in the Maersk notice effective 2025-10-01, the fuel factor is the 40ft charge divided by the notice's ship-fuel price (tonnes of fuel per 40ft container). Each trade gets one representative destination, fixed here: F4R Jebel Ali, F3E Shanghai, E3W Rotterdam, E4W Genoa, M3W New York, S5S Durban, W2MW Lagos (Apapa), Z3ME Mombasa, X5ML Santos, B1S (West Coast South America) Callao, B1S (Caribbean/Central America) Cartagena, O4S Sydney; origin Nhava Sheva for all.
- Fit factor = a + b x distance (Suez routing) across the trades; report n, slope (tonnes per 40ft per 1,000 nautical miles), R squared.
- R squared at least 0.70: "Maersk's fuel charge tracks distance". From 0.40 to below 0.70: "partly". Below 0.40: "priced by trade, not by distance".
- The same fit with the around-Africa distance is reported beside it, not used for the verdict.

### Engine use
Fuel per container for a port pair Maersk does not list = the fitted factor at that distance x the ship-fuel price, shown on the page as an estimate with the Q5 R squared beside it.

## Addendum, 2026-12-19: better fuel estimates, route IDs, road distances, six more routes

Fixed before any of the computations below. What I had seen: the Q5 line (intercept 0.33 tonnes, slope 0.137 tonnes per 1,000 nautical miles) gives 0.49 tonnes per 40ft for the Gulf against Maersk's 0.23, and the per-1,000-mile factor of each of the 12 trades (Q5 table). No other estimator had been fitted.

### Q6. Which fuel estimate predicts an unlisted route best?
On the 12 Q5 trades, leave one trade out, fit on the other 11, predict the one left out; repeat for all 12. Candidates:
- M0, the registered line: factor = a + b x distance.
- M1, per-mile rate through zero: factor = k x distance (least squares without an intercept).
- M2, median per-mile rate x distance.
- M3, power curve: log factor = a + b x log distance.
- M4, nearest trade: the per-mile factor of the trade with the closest distance x distance.
Measure: mean absolute percentage error over the 12 left-out predictions (also reported: median, and the error on the Gulf trade). Rule: the page adopts the candidate with the lowest mean error, but only if it beats M0 by at least 5 percentage points; otherwise M0 stays. The page shows the adopted model's left-out mean error beside every estimate.

### Route IDs and variants
A route ID is `<from>_<to>_<letter>`, with the three-letter UN/LOCODE location codes in lower case (nsa_nyc_a). For each pair of ports: `a` is the shortest sea route with every passage open; `b` is the route with Suez and Bab-el-Mandeb closed (around Africa), listed only if it differs from `a` by more than 1%; `c` is the route forced through the Panama Canal, listed only if it differs from `a` and `b` by more than 1% and is at most twice as long as `a`. For a destination inside the Strait of Hormuz (Jebel Ali), the next free letter is the 2026 landbridge: sea to Khor Fakkan plus road from Khor Fakkan.

### Road distances
Road distances come from OSRM (the OpenStreetMap router run by FOSSGIS e.V., router.project-osrm.org), approved by Sanjana on 2026-12-19, sending only the coordinates of the public places in data/processed/places.csv. One table request for the Indian places (inland depots, cities and Indian ports) and one for Khor Fakkan and Jebel Ali. Every road distance must be at least the straight-line distance; a road distance more than 1.8 times the straight line is flagged.

### Six more routes
Gulf and US are joined by: North Europe (E3W, Rotterdam), Mediterranean (E4W, Genoa), Far East (F3E, Shanghai), South Africa (S5S, Durban), West Africa (W2MW, Lagos), East Africa (Z3ME, Mombasa). Their Maersk charges are read from the trades leaving India in every notice (2026 names: "Middle East Asia to North Europe", "Middle East Asia to Mediterranean", "Indian Sub-Continent to Far East Asia", "Middle East Asia to South Africa", "Middle East Asia to West Africa", "Middle East Asia to East Africa"). Q1 and Q4 are applied to them unchanged and reported per route; nothing about Gulf or US changes.

## Addendum, 2026-12-19 (Cargospread round 3): the Maersk forecast and the positions desk

Sanjana's correction of "trader": someone taking positions across all markets, or forecasting a company's financials from its unit economics. Fixed before the Maersk history was loaded into any model. What I had seen: the rows and the Q1 2025 to Q3 2026 values of Maersk's "Quarterly Figures" spreadsheet (Ocean revenue, costs, EBITDA, loaded volumes, loaded freight rate, bunker price and consumption), and Maersk's Q3 2026 guidance sensitivities quoted in the press (about USD 0.3bn of full-year EBIT per 100 USD/FFE of freight rate, about USD 0.1bn per 100 USD/FOE tonne of bunker price).

### Q7. Can Maersk's Ocean EBITDA be forecast from its unit economics?
Data: Maersk's own "Quarterly Figures" spreadsheets (Q1 2024 onward); where two files overlap, the newer (restated) figure is used.
Forecast for quarter t, using only quarter t-1 figures and the Brent price on the last trading day of quarter t-1:
- volume, loaded freight rate, other revenue, network costs, SG&A and fuel consumption: the quarter t-1 value;
- container handling cost and cost of goods: quarter t-1 cost per FFE (handling) or share of revenue (cost of goods) times the forecast;
- freight revenue: volume x freight rate x the quarter t-1 ratio of freight revenue to (volume x rate);
- bunker price: quarter t-1 bunker price x (ship fuel at the end-of-quarter Brent / ship fuel at the quarter's average Brent), using the Q2 crude-to-ship-fuel line;
- EBITDA = revenue - operating costs (other income taken as zero).
Baselines: last quarter's EBITDA, and the EBITDA of the same quarter a year earlier. Measure: mean absolute error in USD million over every quarter all three can be computed. Rule: the unit-economics forecast "beats the baselines" if its error is at least 10% below both; otherwise that is reported plainly. With fewer than 12 quarters the result is labelled small-sample.
Also reported (descriptive, not a test): each quarter's change in EBITDA split into freight rate, volume, bunker price, consumption and other costs; and the model's EBIT sensitivity per 100 USD/FFE and per 100 USD/tonne for the remaining quarter, beside Maersk's guidance.

### The positions desk (a tool, not a test)
Prices come from Yahoo Finance and stay on Sanjana's Mac (never committed, never in public results). Instruments: Brent and WTI futures, USD/INR, Maersk, Hapag-Lloyd, ZIM, COSCO Shipping, Shipping Corporation of India, CONCOR, Adani Ports, LT Foods, KRBL, Britannia and Gokaldas Exports, all converted to US dollars. Risk: one-day historical-simulation value at risk at 95% and 99% over the last 500 trading days. Stress replays, windows fixed here: Covid crash 2020-02-20 to 2020-04-21; Ukraine 2022-02-23 to 2022-06-08; Red Sea 2023-12-15 to 2024-07-11; Hormuz 2026-02-25 to 2026-04-30. Freight-rate positions (USD per FFE on a route) have no daily history, so they enter the stress replays only, with the Drewry moves on record, and never the value at risk.

### The Indian exporter (LT Foods)
Its forecast rules will be fixed and committed in a further addendum before its data is fitted.
