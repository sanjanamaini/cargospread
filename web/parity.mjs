// Checks that the browser engine gives the Python engine's answers. Run: node web/parity.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import * as E from "./engine.js";

const here = dirname(fileURLToPath(import.meta.url));
const cases = JSON.parse(readFileSync(join(here, "parity_cases.json"), "utf8"));
const full = join(here, "data.json"), pubf = join(here, "data.public.json");
let data; try { data = JSON.parse(readFileSync(full, "utf8")); } catch { data = JSON.parse(readFileSync(pubf, "utf8")); }
let fails = 0, checks = 0;
const close = (a, b, tol = 1e-6) => Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));
const check = (name, ok) => { checks++; if (!ok) { fails++; console.log("FAIL", name); } };

for (const c of cases) {
  if (c.q5_estimate) {
    for (const e of c.q5_estimate) check(`q5 ${e.nm}`, close(E.estimateFuelCharge(e.nm, e.vlsfo, data.q6.adopted_fit), e.usd, 1e-4));
    continue;
  }
  if (c.carton) {
    const f = E.fit(data.containers[c.container], c.carton);
    for (const k of ["max_cartons", "by_space", "by_weight", "binding", "naive_volume_ratio"])
      check(`${c.container} ${JSON.stringify(c.carton)} ${k}`, f[k] === c.fit[k]);
    const e = E.economics(c.economics_input);
    check("margin", close(e.margin_per_carton, c.margin_per_carton));
    check("lcl", close(E.lclBreakEven(c.carton, c.economics_input), c.lcl_break_even));
  } else {
    const ch = data.routes[c.chain_route].chain;
    c.brent.forEach((b, i) => check(`charge ${c.chain_route} ${b}`, close(E.chargeFromBrent(b, ch), c.charge[i], 1e-4)));
    check("trader min", close(E.traderMinPrice(85, ch), c.trader_min_at_85, 1e-4));
    check("barrels", close(E.barrelsPerContainer(ch), c.barrels_per_container, 1e-4));
    check("supplier max", close(E.supplierMaxPrice(13.0, 10.9, 0.65, 1890, 860.0, 0.026), c.supplier_max, 1e-6));
  }
}
console.log(`${checks - fails} of ${checks} parity checks pass`);
process.exit(fails ? 1 : 0);
