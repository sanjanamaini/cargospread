import * as E from "./engine.js";

const $ = id => document.getElementById(id);
// Full data in the private research build; the public build ships results only 
async function getJSON(u) { try { const r = await fetch(u); return r.ok ? await r.json() : null; } catch { return null; } }
const D = (await getJSON("data.json")) || (await getJSON("data.public.json"));
const DESK = await getJSON("desk.json");          // Yahoo-derived, local only, never published
const PUBLIC = D.mode === "public";
const INITIAL_HASH = location.hash;
let current = "HOME";

// ---------- formatting ----------
const money = (v, d = 2) => (v < 0 ? "-$" : "$") + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const usd0 = v => money(v, 0);
const pct = (v, d = 0) => (v * 100).toFixed(d) + "%";
const int = v => Math.round(v).toLocaleString("en-US");
const css = name => getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(name).trim();

function tiles(el, items) {
  el.innerHTML = items.map(t => `<div class="tile ${t.cls || ""}"><div class="label">${t.label}</div>` +
    `<div class="value">${t.value}</div>${t.sub ? `<div class="sub">${t.sub}</div>` : ""}</div>`).join("");
}

// ---------- chart helper: line chart with crosshair tooltip, legend, end labels, data table ----------
function niceTicks(lo, hi, n = 5) {
  const span = hi - lo || 1, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(s => span / s <= n) || 10 * mag;
  const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

function lineChart(el, o) {
  const W = Math.max(320, el.clientWidth || 800), H = o.height || 300;
  const m = { l: 70, r: 132, t: 14, b: 46 };
  const all = o.series.flatMap(s => s.pts.map(p => p[1])).concat(o.zero ? [0] : []);
  let ylo = Math.min(...all), yhi = Math.max(...all); const pad = (yhi - ylo || 1) * 0.08; ylo -= pad; yhi += pad;
  const xs = o.series[0].pts.map(p => p[0]), xlo = xs[0], xhi = xs[xs.length - 1];
  const X = v => m.l + (v - xlo) / (xhi - xlo) * (W - m.l - m.r);
  const Y = v => m.t + (yhi - v) / (yhi - ylo) * (H - m.t - m.b);
  const ink = css("--ink"), muted = css("--muted"), grid = css("--grid"), rule = css("--rule"), surface = css("--surface");
  let s = `<svg width="${W}" height="${H}" role="img" aria-label="${o.aria}">`;
  for (const t of niceTicks(ylo, yhi)) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="${grid}"/>` +
    `<text x="${m.l - 8}" y="${Y(t) + 4}" text-anchor="end" font-size="12" fill="${muted}">${o.yFmt(t)}</text>`;
  for (const t of niceTicks(xlo, xhi, 6)) s += `<text x="${X(t)}" y="${H - m.b + 18}" text-anchor="middle" font-size="12" fill="${muted}">${o.xFmt(t)}</text>`;
  s += `<line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}" stroke="${rule}"/>`;
  if (o.zero && ylo < 0 && yhi > 0) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="${muted}" stroke-width="1"/>`;
  for (const v of o.vlines || []) s += `<line x1="${X(v.x)}" x2="${X(v.x)}" y1="${m.t}" y2="${H - m.b}" stroke="${muted}" stroke-dasharray="3 4"/>` +
    `<text x="${X(v.x) + 5}" y="${m.t + 12}" font-size="11.5" fill="${muted}">${v.label}</text>`;
  s += `<text x="${(m.l + W - m.r) / 2}" y="${H - 6}" text-anchor="middle" font-size="12.5" fill="${muted}">${o.xLabel}</text>`;
  s += `<text transform="translate(14 ${(m.t + H - m.b) / 2}) rotate(-90)" text-anchor="middle" font-size="12.5" fill="${muted}">${o.yLabel}</text>`;
  const ends = [];
  for (const se of o.series) {
    s += `<polyline fill="none" stroke="${se.color}" stroke-width="2" stroke-linejoin="round" points="${se.pts.map(p => `${X(p[0])},${Y(p[1])}`).join(" ")}"/>`;
    const last = se.pts[se.pts.length - 1]; ends.push({ y: Y(last[1]), se, v: last[1] });
  }
  ends.sort((a, b) => a.y - b.y); for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 30) ends[i].y = ends[i - 1].y + 30;
  for (const e of ends) s += `<text x="${W - m.r + 8}" y="${e.y}" font-size="12" fill="${e.se.color}"><tspan x="${W - m.r + 8}">${e.se.name}</tspan><tspan x="${W - m.r + 8}" dy="15">${o.yFmt(e.v)}</tspan></text>`;
  for (const p of o.points || []) s += `<circle cx="${X(p.x)}" cy="${Y(p.y)}" r="5" fill="${p.color}" stroke="${surface}" stroke-width="2"/>`;
  s += `<g class="hover" opacity="0"><line class="hx" y1="${m.t}" y2="${H - m.b}" stroke="${ink}" stroke-opacity="0.35"/>` +
    o.series.map((se, i) => `<circle class="hd${i}" r="4.5" fill="${se.color}" stroke="${surface}" stroke-width="2"/>`).join("") + `</g>`;
  s += `<rect x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent" class="hit"/></svg>`;
  const legend = o.series.length > 1 ? `<div class="legend">${o.series.map(se => `<span><i style="background:${se.color}"></i>${se.name}</span>`).join("")}</div>` : "";
  const rows = [0, 0.2, 0.4, 0.6, 0.8, 1].map(f => Math.round(f * (xs.length - 1)));
  const table = `<details><summary>Show the numbers</summary><table><tr><th>${o.xLabel}</th>${o.series.map(se => `<th>${se.name}</th>`).join("")}</tr>` +
    rows.map(i => `<tr><td>${o.xFmt(xs[i])}</td>${o.series.map(se => `<td>${o.yFmt(se.pts[i][1])}</td>`).join("")}</tr>`).join("") + `</table></details>`;
  el.innerHTML = legend + s + table;
  const svg = el.querySelector("svg"), hov = svg.querySelector(".hover"), tip = $("tip");
  svg.querySelector(".hit").addEventListener("mousemove", ev => {
    const r = svg.getBoundingClientRect(), px = ev.clientX - r.left;
    const xv = xlo + (px - m.l) / (W - m.l - m.r) * (xhi - xlo);
    let i = 0; for (let k = 1; k < xs.length; k++) if (Math.abs(xs[k] - xv) < Math.abs(xs[i] - xv)) i = k;
    hov.setAttribute("opacity", 1); hov.querySelector(".hx").setAttribute("x1", X(xs[i])); hov.querySelector(".hx").setAttribute("x2", X(xs[i]));
    o.series.forEach((se, j) => { const c = hov.querySelector(".hd" + j); c.setAttribute("cx", X(xs[i])); c.setAttribute("cy", Y(se.pts[i][1])); });
    tip.innerHTML = `<b>${o.xFmt(xs[i])}</b><br>` + o.series.map(se => `<span style="color:${se.color}">&#9632;</span> ${se.name}: ${o.yFmt(se.pts[i][1])}`).join("<br>");
    tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 270) + "px"; tip.style.top = ev.clientY + 14 + "px"; tip.style.opacity = 1;
  });
  svg.querySelector(".hit").addEventListener("mouseleave", () => { hov.setAttribute("opacity", 0); tip.style.opacity = 0; });
}

// ---------- inputs ----------
const ex = D.example;
const presetsFor = r => D.routes[r].presets.concat([{ id: "own", label: "My own quote" }]);
function fillSelect(el, opts, val) { el.innerHTML = opts.map(o => `<option value="${o.id}">${o.label}</option>`).join(""); if (val) el.value = val; }

fillSelect($("box"), Object.entries(D.containers).map(([k, v]) => ({ id: k, label: v.name })), "40DRY");
fillSelect($("route"), Object.entries(D.routes).map(([k, v]) => ({ id: k, label: v.name })), "gulf");
fillSelect($("preset"), presetsFor("gulf"), "2025");
const set = (id, v) => { $(id).value = v; };
set("cl", ex.carton.length_mm); set("cw", ex.carton.width_mm); set("ch", ex.carton.height_mm); set("ckg", ex.carton.gross_kg);
$("cup").checked = ex.carton.upright_only; set("clayers", ex.carton.max_layers ?? "");
set("truck", ex.truck); set("local", ex.local); set("price", ex.inputs.price_per_carton_cif.toFixed(2));
set("cogs", ex.inputs.cogs_per_carton.toFixed(2)); set("ins", (ex.insurance_pct * 100).toFixed(2)); set("fill", 100);
set("brent", Math.round(D.brent_spot.usd)); set("nq", ex.containers_per_quarter); set("minm", ex.inputs.min_margin_per_carton.toFixed(2)); set("h", 100);

let carriedBase = false;
function applyPreset() {
  const r = D.routes[$("route").value], p = r.presets.find(x => x.id === $("preset").value);
  carriedBase = false;
  if (p) { set("allin", p.all_in); set("fuel", +p.fuel.toFixed(2)); set("emerg", p.emergency); return; }
  if ($("preset").value === "own" && r.presets.length === 0) {
    // no dated all-in rate for this route in the sources: keep the base, swap in this route's latest fuel charge
    const base = num("allin") - num("fuel") - num("emerg"), fuel = r.latest_charge.dry40 + r.ebs40;
    set("fuel", fuel); set("emerg", 0); set("allin", Math.round(base + fuel)); carriedBase = true;
  }
}
applyPreset();
let fixedTouched = false;
$("route").addEventListener("change", () => { fillSelect($("preset"), presetsFor($("route").value)); applyPreset(); fixedTouched = false; update(); });
$("preset").addEventListener("change", () => { applyPreset(); update(); });
for (const id of ["allin", "fuel", "emerg"]) $(id).addEventListener("input", () => { $("preset").value = "own"; });
$("fixed").addEventListener("input", () => { fixedTouched = true; });
document.querySelectorAll("input, select").forEach(el => el.addEventListener("input", update));

const num = id => parseFloat($(id).value) || 0;

// ---------- the model on the page ----------
function update() {
  const box = D.containers[$("box").value], route = D.routes[$("route").value];
  const carton = { length_mm: num("cl"), width_mm: num("cw"), height_mm: num("ch"), gross_kg: Math.max(num("ckg"), 0.01),
    upright_only: $("cup").checked, max_layers: parseInt($("clayers").value) || null };
  const f = E.fit(box, carton);
  const over = f.naive_volume_ratio / Math.max(f.max_cartons, 1) - 1;
  tiles($("fitTiles"), [
    { label: "Most cartons that fit", value: int(f.max_cartons), sub: `limited by ${f.binding}; ${f.layout}` },
    { label: "Dividing the volumes says", value: int(f.naive_volume_ratio), sub: f.max_cartons ? `${pct(over)} more than really fit` : "" },
    { label: "Space actually used", value: pct(f.volume_used), sub: `by space ${int(f.by_space)}, by weight ${int(f.by_weight)}` },
  ]);
  if (!f.max_cartons) return;

  // section 2
  const fill = num("fill") / 100, n = Math.max(1, Math.round(f.max_cartons * fill));
  $("fillOut").textContent = `${pct(fill)} (${int(n)} of ${int(f.max_cartons)} cartons)`;
  const e = { price: num("price"), cogs: num("cogs"), truck: num("truck"), local: num("local"), insurance_pct: num("ins") / 100,
    all_in: num("allin"), fuel: num("fuel"), emergency: num("emerg"), cartons_loaded: n };
  const r = E.economics(e);
  const sizeNote = (box.charge_key === "dry20" && $("preset").value !== "own" ? " The presets are 40ft rates; type your 20ft quote." : "") +
    (carriedBase ? ` No dated all-in rate for this route is in the sources: the fuel part is Maersk's latest charge for it (${usd0(route.latest_charge.dry40)}) plus the Emergency Bunker Surcharge (${usd0(route.ebs40)}), and the base rate is carried over from your last entry. Type your forwarder's quote.` : "");
  tiles($("shipTiles"), [
    { label: "Freight per carton", value: money(r.freight_per_carton), sub: `ocean, truck and origin charges / ${int(n)} cartons` },
    { label: "Fuel part per carton", value: money(r.fuel_per_carton), sub: `${pct(e.fuel / Math.max(e.all_in, 1))} of the ocean rate` },
    { label: "Margin per carton", value: money(r.margin_per_carton), sub: `${pct(r.margin_pct, 1)} of the price`, cls: r.margin_per_carton < 0 ? "neg" : "pos" },
    { label: "Margin per container", value: usd0(r.margin_per_container), sub: `base ocean ${usd0(r.base)}, emergency ${usd0(e.emergency)}`, cls: r.margin_per_container < 0 ? "neg" : "pos" },
  ]);
  const lcl = E.lclBreakEven(carton, e);
  $("lclNote").innerHTML = `Sharing a container (LCL, charged per cubic metre or tonne, whichever is larger) is cheaper at this fill only if your forwarder quotes below <b>${money(lcl, 0)} per revenue tonne</b>.` +
    ($("route").value === "gulf" ? ` In the 2026 crisis this option disappeared: on 16 March 2026 Maersk suspended new LCL bookings to the UAE.` : "") + sizeNote;

  const fillPts = [];
  for (let p = 10; p <= 100; p += 1) { const k = Math.max(1, Math.round(f.max_cartons * p / 100)); fillPts.push([p, E.economics({ ...e, cartons_loaded: k }).margin_per_carton]); }
  const s1 = css("--s1"), s2 = css("--s2");
  lineChart($("chartFill"), { aria: "Margin per carton against how full the container is", height: 290,
    series: [{ name: "margin per carton", color: r.margin_per_carton < 0 ? s2 : s1, pts: fillPts }],
    points: [{ x: fill * 100, y: r.margin_per_carton, color: r.margin_per_carton < 0 ? s2 : s1 }],
    xFmt: v => v.toFixed(0) + "%", yFmt: v => money(v), xLabel: "how full the container is", yLabel: "margin per carton", zero: true });
  $("capFill").textContent = `With these costs every carton loses ${money(fillPts[fillPts.length - 1][1] - fillPts[49][1])} of margin when the container is 60% full instead of full.`;

  // section 3: oil
  const sizeF = box.charge_key === "dry20" ? route.latest_charge.dry20 / route.latest_charge.dry40 : 1;
  const ch = { ...route.chain, charge_intercept: route.chain.charge_intercept * sizeF, charge_slope: route.chain.charge_slope * sizeF,
    charge_resid_sd: route.chain.charge_resid_sd * sizeF };
  const B = num("brent"); $("brentOut").textContent = `$${B} (latest EIA spot $${D.brent_spot.usd.toFixed(2)} on ${D.brent_spot.date})`;
  const nonQuarterly = e.all_in - e.fuel;          // everything in the ocean rate except the fuel part you entered
  const marginAt = b => E.economics({ ...e, all_in: nonQuarterly + E.chargeFromBrent(b, ch) }).margin_per_carton;
  const chargeB = E.chargeFromBrent(B, ch);
  const per1 = E.barrelsPerContainer(ch) / n;
  tiles($("oilTiles"), [
    { label: "Quarterly fuel charge at this oil price", value: usd0(chargeB), sub: "per container, Maersk's Fossil Fuel Fee method (2026 on)" },
    { label: "Each $10 on Brent moves your margin by", value: money(-10 * per1, 3), sub: "per carton, at this fill" },
    { label: "Margin per carton at this oil price", value: money(marginAt(B)), cls: marginAt(B) < 0 ? "neg" : "pos", sub: "other costs held as entered above" },
  ]);

  // section 4: the deal
  const N = Math.max(1, num("nq")), qa = parseInt($("qa").value), minM = num("minm");
  const sD = { price: e.price, cogs: e.cogs, minMargin: minM, cartons: n, otherPerContainer: nonQuarterly + e.truck + e.local, insurance: e.insurance_pct * e.price };
  const d = E.deal({ spot: D.brent_spot.usd, curveRatio: D.wti_curve_ratio, chain: ch, s: sD, multipliers: D.multipliers, quarter: qa });
  if (!fixedTouched) set("fixed", Math.ceil(d.fMin));
  const F = num("fixed"), h = num("h") / 100; $("hOut").textContent = pct(h);
  tiles($("dealTiles"), [
    { label: "Charge expected at the futures price", value: usd0(d.expected), sub: `forward Brent ${money(d.forward)}; 90% of outcomes ${usd0(d.chargeP05)} to ${usd0(d.chargeP95)}` },
    { label: "Trader's lowest fair price", value: usd0(d.fMin), sub: `expected charge + 1.65 x ${money(d.residualSd)} that futures cannot cover` },
    { label: "Your highest sensible price", value: usd0(d.fMax), sub: d.fMax > 0 ? `fuel could rise ${(d.fMax / d.expected).toFixed(1)} times before your margin floor` : "your margin floor is already broken by other costs", cls: d.fMax < d.fMin ? "neg" : "" },
    { label: "Do you need the hedge?", value: d.wantsHedge ? "Yes" : "Not for fuel", sub: `5th-percentile margin ${money(d.marginP05)} vs your floor ${money(minM)}`, cls: d.wantsHedge ? "neg" : "pos" },
  ]);
  const bbl = d.barrels * N;
  const lots = Object.entries(D.lots).map(([k, v]) => `${k} (${int(v.barrels)} barrels): ${(bbl / v.barrels).toFixed(2)} contracts`).join("; ");
  $("lotNote").innerHTML = `Covering ${int(N)} containers needs about <b>${bbl.toFixed(0)} barrels</b> of oil futures (${d.barrels.toFixed(2)} per container). ${lots}. ` +
    `A small exporter cannot buy a fraction of a contract, which is why a trader who pools many exporters can sell this protection.` +
    (d.zone ? ` At these inputs a deal exists between ${usd0(d.fMin)} and ${usd0(d.fMax)} per container.` : ` At these inputs there is no price both sides accept.`);

  // supplier view under oil, then the trader's P&L
  const bs = []; for (let b = 40; b <= 160; b += 2) bs.push(b);
  const lockedMargin = sD.price - sD.cogs - sD.insurance - (sD.otherPerContainer + F) / n;
  lineChart($("chartOil"), { aria: "Margin per carton against the Brent price, with and without a fixed fuel charge", height: 300,
    series: [{ name: "no fixed price", color: s2, pts: bs.map(b => [b, marginAt(b)]) },
             { name: `fixed at ${usd0(F)}`, color: s1, pts: bs.map(b => [b, lockedMargin]) }],
    vlines: [{ x: D.brent_spot.usd, label: "today" }], points: [{ x: B, y: marginAt(B), color: s2 }],
    xFmt: v => "$" + v.toFixed(0), yFmt: v => money(v), xLabel: "Brent, USD a barrel", yLabel: "margin per carton", zero: true });
  $("capOil").textContent = `Fuel is ${pct(chargeB / Math.max(nonQuarterly + chargeB, 1))} of the ocean rate at $${B} Brent. The fixed price takes oil out of the margin; it cannot touch the base rate or emergency charges.`;

  const pnl = b => E.traderPnl({ brent: b, F, N, h, chain: ch, fwd: d.forward });
  lineChart($("chartTrader"), { aria: "Trader profit against the Brent price, with and without futures cover", height: 300,
    series: [{ name: "no futures", color: s2, pts: bs.map(b => [b, pnl(b) - h * N * d.barrels * (b - d.forward)]) },
             { name: `${pct(h)} covered`, color: s1, pts: bs.map(b => [b, pnl(b)]) }],
    vlines: [{ x: d.forward, label: "futures price" }],
    xFmt: v => "$" + v.toFixed(0), yFmt: v => usd0(v), xLabel: "Brent over the review window, USD a barrel", yLabel: "trader profit, USD", zero: true });
  const zz = E.normals(D.multipliers.length, 7);
  const sims = D.multipliers.map((mu, i) => pnl(D.brent_spot.usd * mu[qa - 1]) - N * d.residualSd * zz[i]);
  $("capTrader").textContent = `The trader sold ${int(N)} containers a fixed ${usd0(F)}. Replaying 2010 to 2025 oil moves, and adding the part of the charge that futures cannot cover, 90% of outcomes fall between ${usd0(E.percentile(sims, 5))} and ${usd0(E.percentile(sims, 95))} with ${pct(h)} cover.`;
}

// ---------- findings and sources, written from data.json ----------
function findings() {
  const q3 = D.findings.q3, a = q3[0], j = q3[1], q2 = D.findings.q2, q4 = D.findings.q4, q1 = D.findings.q1, L = D.findings.lots;
  $("headline").textContent = `Fuel was ${pct(a.fuel_share)} of the 2026 jump in India to UAE container cost`;
  $("lede").textContent = `In ${a.month} the all-in rate from JNPT to Jebel Ali reached ${usd0(a.all_in_rate)} per 40ft container, ${usd0(a.jump)} above the 2025 average. Maersk's fuel charges explain ${usd0(a.fuel_part_of_jump)} of that rise; its Hormuz emergency increase alone was ${usd0(a.non_fuel_emergency_in_force)}. An oil hedge would have covered the small part.`;
  const max = q3.map(x => x.max_fuel_share_any_variant);
  $("findings").innerHTML = `
  <p><b>The 2026 jump was a freight-market shock, not a fuel shock.</b> Fuel explains ${pct(a.fuel_share)} of the April 2026 rise and ${pct(j.fuel_share)} of the June rise (at most ${pct(Math.max(...max))} under any alternative, including fuel priced at war levels). The Hormuz emergency increase was ${pct(a.emergency_share_of_jump)} and ${pct(j.emergency_share_of_jump)} of those rises. The rule fixed before the analysis called anything below 25% a freight-market shock.</p>
  <p><b>Crude oil is a fair stand-in for ship fuel.</b> Fitted on ${q2.fit_n} pre-war quarters (R squared ${q2.fit_r2.toFixed(2)}), the line predicted the ${q2.test_n} war quarters' ship-fuel price with a mean error of ${pct(q2.test_mape, 1)}. The worst miss was ${pct(Math.max(...q2.test_rows.map(r => r.abs_pct_error)))}, when ship fuel stayed scarce while crude dipped.</p>
  <p><b>Maersk's charge is nearly a formula, but the formula changed in 2026.</b> Before 2026 the US-route charge stayed between ${q1.us.BAF.ratio_min.toFixed(3)} and ${q1.us.BAF.ratio_max.toFixed(3)} dollars per 40ft for each dollar a tonne of ship fuel. The 2026 Fossil Fuel Fee blends two fuels with new factors, so one line across all notices misses by up to ${usd0(q1.us.all.max_abs_error)}; the tool uses the published charges and the 2026 method.</p>
  <p><b>An oil hedge tracks the fuel charge roughly, with wide uncertainty.</b> Across ${q4.gulf.registered.n_changes} quarter-to-quarter changes, Brent explains ${pct(q4.gulf.registered.effectiveness_r2)} of the swing in the Gulf charge (90% interval ${pct(q4.gulf.registered.effectiveness_90[0])} to ${pct(q4.gulf.registered.effectiveness_90[1])}) and ${pct(q4.us.registered.effectiveness_r2, 1)} on the US route, just under the 80% bar set in advance. Leaving out the quarter where Maersk changed method, the US figure is ${pct(q4.us.without_method_change.effectiveness_r2)}.</p>
  <p><b>A small exporter cannot buy the hedge directly.</b> A 40ft container carries about ${L.gulf.barrels_per_container.toFixed(1)} barrels of oil exposure a quarter to the Gulf and ${L.us.barrels_per_container.toFixed(1)} to the US. One ICE Brent contract (1,000 barrels) matches about ${int(L.gulf["ICE Brent futures"].containers_per_quarter_for_one_lot)} Gulf containers or ${int(L.us["ICE Brent futures"].containers_per_quarter_for_one_lot)} US containers a quarter.</p>
  <p><b>Maersk's fuel charge only partly follows distance.</b> Across its ${D.q5.n} trades leaving India (notice effective ${D.q5.notice_effective}), the sea distance from Nhava Sheva explains ${pct(D.q5.r2)} of the differences in fuel per container, which the rule set in advance calls "partly". Per 1,000 nautical miles a container pays between ${D.q5.range_t_per_40ft_per_1000nm[0].toFixed(2)} and ${D.q5.range_t_per_40ft_per_1000nm[1].toFixed(2)} tonnes of fuel depending on the trade. Using the around-Africa distances the fit drops to ${pct(D.q5.around_africa.r2)}.</p>
  <p><b>A per-mile rate predicts unlisted routes better than a straight line.</b> Each of five methods predicted each of the ${D.q6.n} trades with that trade left out. The median per-mile rate missed by ${pct(D.q6.mean_ape.M2_median_per_mile)} on average, the straight line with a fixed starting amount by ${pct(D.q6.mean_ape.M0_line)}; for the Gulf the error fell from ${pct(D.q6.gulf_ape.M0_line)} to ${pct(D.q6.gulf_ape.M2_median_per_mile)}. The rule set in advance adopted the per-mile rate.</p>
  <p><b>The carrier changing its formula hurt an oil hedge more than oil did.</b> ${(() => { const q = D.findings.q4, pass = Object.keys(q).filter(r => q[r].registered.effectiveness_r2 >= 0.8); return `Across the eight routes, Brent explains at least 80% of the quarter-to-quarter swing in the fuel charge on ${pass.length} (${pass.map(r => D.routes[r].name.split(" (")[0].replace("India to ", "")).join(", ")}). Leaving out the one quarter when Maersk switched to its 2026 Fossil Fuel Fee, every route sits between ${pct(Math.min(...Object.values(q).map(x => x.without_method_change.effectiveness_r2)))} and ${pct(Math.max(...Object.values(q).map(x => x.without_method_change.effectiveness_r2)))}.`; })()}</p>
  <p><b>Dividing volumes overstates a full container.</b> For a 40 x 30 x 25 cm biscuit carton in a 40ft container, volume division says ${pct(D.findings.naive_overstates_by)} more cartons than whole rows can hold.</p>`;
  const src = [
    ["Maersk quarterly fuel charge notices (Bunker Adjustment Factor 2023-2025, Fossil Fuel Fee 2026)", "https://www.maersk.com/news/articles/2026/12/01/fossil-fuel-fee-fff"],
    ["Maersk, Strait of Hormuz Emergency Freight Increase (2 March 2026)", "https://www.maersk.com/news/articles/2026/03/02/strait-of-hormuz-emergency-freight-increase"],
    ["Maersk, Emergency Bunker Surcharge (10 March 2026)", "https://www.maersk.com/news/articles/2026/03/10/emergency-bunker-surcharge-ebs-global"],
    ["Maersk, Hormuz ECS overview naming trade F4R for India to the Middle East (16 March 2026)", "https://www.maersk.com/news/articles/2026/03/16/strait-of-hormuz-closure-ecs-surcharge-overview"],
    ["Maersk, LCL suspension to the Upper Gulf (16 March 2026)", "https://www.maersk.com/news/articles/2026/03/16/hormuz-closure-emergency-freight-operational-update"],
    ["Maersk, ECS India to UAE revision (12 August 2026)", "https://www.maersk.com/news/articles/2026/08/12/ecs-increase-india-bangladesh-sri-lanka-nepal-maldives-uae"],
    ["Drewry Container Freight Rate Insight figures, reported by Hellenic Shipping News", "https://www.hellenicshippingnews.com/?p=1142048"],
    ["US Energy Information Administration, Brent spot and WTI futures (public domain)", "https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm"],
    ["UN Comtrade, India exports of HS 190531 (derived median price only)", "https://comtradeplus.un.org/"],
    ["Maersk dry container specifications (fleet sheet)", "https://www.maersk.com/~/media_sc9/maersk/local-information/files/africa/madagascar/overview/container-type-and-sizes/dry-equipment-specifications.pdf"],
    ["ICE Brent Crude Futures contract (1,000 barrels)", "https://www.ice.com/products/219/Brent-Crude-Futures"],
  ];
  $("sources").innerHTML = src.map(([t, u]) => `<li><a href="${u}" rel="noopener">${t}</a></li>`).join("") +
    `<li>MCX crude oil (100 barrels) and crude oil mini (10 barrels): broker guides; confirm on mcxindia.com.</li>`;
}


// ---------- route, leg by leg ----------
const P = Object.fromEntries(D.places.map(x => [x.code, x]));
const nmKm = 1.852;
const LIB = {}; for (const r of D.route_library) (LIB[r.from + "|" + r.to] ??= []).push(r);
const BYID = Object.fromEntries(D.route_library.map(r => [r.route_id, r]));
const ROAD = Object.fromEntries(D.road.map(r => [r.from + "|" + r.to, r.road_km]));
const DEST_ROUTE = { AEJEA: "gulf", AEKLF: "gulf", USNYC: "us", USSAV: "us", NLRTM: "europe_n", ITGOA: "med", CNSHG: "fareast",
  ZADUR: "s_africa", NGAPP: "w_africa", KEMBA: "e_africa" };
const ROUTE_PRESETS = [
  { label: "India to UAE, direct", stops: ["INNSA", "AEJEA"], legs: ["a"] },
  { label: "India to UAE, 2026 landbridge", stops: ["INNSA", "AEJEA"], legs: ["b"] },
  { label: "Delhi depot to UAE via Mundra", stops: ["INTKD", "INMUN", "AEJEA"], legs: ["road", "a"] },
  { label: "Pune to Shanghai via Nhava Sheva", stops: ["INPNQ", "INNSA", "CNSHG"], legs: ["road", "a"] },
  { label: "Chennai to Rotterdam via Colombo", stops: ["INMAA", "LKCMB", "NLRTM"], legs: ["a", "a"] },
  { label: "India to New York via Suez", stops: ["INNSA", "USNYC"], legs: ["a"] },
  { label: "India to New York around Africa", stops: ["INNSA", "USNYC"], legs: ["b"] },
  { label: "India to New York via Panama", stops: ["INNSA", "USNYC"], legs: ["c"] },
];
const route = { stops: ["INNSA", "AEJEA", "", "", ""], legs: ["a", "a", "a", "a"], roadKm: ["", "", "", ""] };
const placeOptions = (val, blank) => (blank ? `<option value="">(none)</option>` : "") +
  ["port", "inland"].map(k => `<optgroup label="${k === "port" ? "Ports" : "Inland depots and cities"}">` +
    D.places.filter(x => x.kind === k).map(x => `<option value="${x.code}" ${x.code === val ? "selected" : ""}>${x.name}</option>`).join("") + `</optgroup>`).join("");
const loc = c => c.slice(2).toLowerCase();

function setRoute(stops, legs) {
  route.stops = [...stops, "", "", "", ""].slice(0, 5); route.legs = [...legs, "a", "a", "a"].slice(0, 4); route.roadKm = ["", "", "", ""];
  drawStops(); renderRoute();
}
function drawStops() {
  $("legInputs").innerHTML = route.stops.map((v, i) =>
    `<label>${i === 0 ? "Start" : "Stop " + i}<select data-stop="${i}">${placeOptions(v, i > 1)}</select></label>`).join("");
  document.querySelectorAll("[data-stop]").forEach(el => el.addEventListener("change", ev => {
    const i = +ev.target.dataset.stop; route.stops[i] = ev.target.value;
    if (i > 0) { const a = P[route.stops[i - 1]], b = P[route.stops[i]]; if (a && b) route.legs[i - 1] = LIB[a.code + "|" + b.code] ? "a" : "road"; }
    renderRoute();
  }));
}
$("routePresets").innerHTML = ROUTE_PRESETS.map((r, i) => r.stops.every(c => P[c]) ? `<button type="button" data-preset="${i}">${r.label}</button>` : "").join("");
document.querySelectorAll("[data-preset]").forEach(b => b.addEventListener("click", () => { const r = ROUTE_PRESETS[+b.dataset.preset]; setRoute(r.stops, r.legs); }));

function legs() {
  const st = route.stops.filter(Boolean), out = [];
  for (let i = 0; i < st.length - 1; i++) {
    const a = P[st[i]], b = P[st[i + 1]], vars = LIB[a.code + "|" + b.code] || [];
    const choice = route.legs[i] || "road", v = vars.find(x => x.variant === choice);
    if (v) { out.push({ i, a, b, vars, choice, id: v.route_id, desc: v.description, nm: v.sea_nm, roadKm: v.road_km || 0 }); continue; }
    const typed = parseFloat(route.roadKm[i]), osrm = ROAD[a.code + "|" + b.code];
    const km = typed > 0 ? typed : osrm ?? (a.lat != null && b.lat != null ? E.gcKm(a, b) : 0);
    out.push({ i, a, b, vars, choice: "road", id: `${loc(a.code)}_${loc(b.code)}_road`, desc: typed > 0 ? "road, as you typed" : osrm != null ? "road (OpenStreetMap, OSRM)" : a.lat != null ? "road, straight line (no road distance stored)" : "road: type the km", nm: 0, roadKm: km, src: typed > 0 ? "typed" : osrm != null ? "osrm" : "straight" });
  }
  return out;
}

function renderRoute() {
  const L = legs();
  $("legTable").innerHTML = L.length ? `<table class="legs"><tr><th>Leg</th><th>From</th><th>To</th><th>Route</th><th>Sea</th><th>Road</th><th>Your road km</th></tr>` + L.map(l => {
    const opts = l.vars.map(v => `<option value="${v.variant}" ${v.variant === l.choice ? "selected" : ""}>${v.route_id}: ${v.description}</option>`).join("") +
      `<option value="road" ${l.choice === "road" ? "selected" : ""}>${loc(l.a.code)}_${loc(l.b.code)}_road: by road</option>`;
    return `<tr><td>${l.i + 1}</td><td>${l.a.name}</td><td>${l.b.name}</td><td><select data-leg="${l.i}">${opts}</select></td>` +
      `<td class="dist">${l.nm ? int(l.nm) + " nm" : ""}</td><td class="dist">${l.roadKm ? int(l.roadKm) + " km" : ""}</td>` +
      `<td>${l.choice === "road" ? `<input type="number" min="0" step="1" placeholder="road km" data-road="${l.i}" value="${route.roadKm[l.i] || ""}">` : ""}</td></tr>`;
  }).join("") + `</table>` : "";
  document.querySelectorAll("[data-leg]").forEach(el => el.addEventListener("change", ev => { route.legs[+ev.target.dataset.leg] = ev.target.value; renderRoute(); }));
  document.querySelectorAll("[data-road]").forEach(el => el.addEventListener("change", ev => { route.roadKm[+ev.target.dataset.road] = ev.target.value; renderRoute(); }));
  const sea = L.reduce((s, l) => s + l.nm, 0), road = L.reduce((s, l) => s + l.roadKm, 0);
  const fit = D.q6.adopted_fit, v = D.latest_vlsfo.usd_t, est = sea > 0 ? E.estimateFuelCharge(sea, v, fit) : 0, err = D.q6.adopted_mean_ape;
  const st = route.stops.filter(Boolean), first = P[st[0]], last = P[st[st.length - 1]];
  const rk = first && last && first.code.startsWith("IN") ? DEST_ROUTE[last.code] : null, actual = rk ? D.routes[rk].latest_charge.dry40 : null;
  const roadSrc = L.some(l => l.src === "straight") ? "includes straight-line legs" : L.some(l => l.src === "typed") ? "includes your typed km" : road > 0 ? "OpenStreetMap road distances (OSRM)" : "";
  tiles($("routeTiles"), [
    { label: "Route", value: L.map(l => l.id).join(" + ") || "-", sub: L.map(l => l.desc).join("; ") },
    { label: "Sea distance", value: sea > 0 ? `${int(sea)} nm` : "none", sub: sea > 0 ? `${int(sea * nmKm)} km` : "" },
    { label: "Road distance", value: road > 0 ? `${int(road)} km` : "none", sub: roadSrc },
    { label: "Ship-fuel charge, estimate", value: sea > 0 ? usd0(est) : "-", sub: `per 40ft at $${v.toFixed(0)} a tonne; typical error ${pct(err)} (left-out test)` },
    { label: "Maersk's published charge", value: actual ? usd0(actual) : "not listed", sub: actual ? `${D.routes[rk].maersk_trade_2026}, from ${D.routes[rk].latest_charge.effective}` : "no Maersk trade from India to this stop" },
  ]);
  $("routeNote").innerHTML = `The estimate charges ${fit.per_1000nm_t.toFixed(3)} tonnes of ship fuel per 40ft for every 1,000 nautical miles, the median rate across Maersk's ${D.q6.n} trades leaving India. In a test where each trade was predicted with that trade left out, this method missed by ${pct(err)} on average, against ${pct(D.q6.mean_ape.M0_line)} for a straight line with a fixed starting amount, which badly overstated short routes. Trades priced above or below their distance (Africa and Australia above, North Europe below) are where it still misses most, so the published charge is the real number wherever it exists.` +
    (L.some(l => l.desc.startsWith("2026 landbridge")) ? ` In 2026 Jebel Ali cargo was landed at Khor Fakkan, outside the Strait of Hormuz, and trucked 164 km on.` : "");
  const shareId = L.length === 1 && L[0].choice !== "road" ? L[0].id : null;
  if (shareId && current === "ROUTE") history.replaceState(null, "", "#route=" + shareId);
}

// route library: every labelled route, searchable, downloadable
function drawLibrary() {
  const ports = D.places.filter(x => x.kind === "port" && (!PUBLIC || x.code === "INNSA"));
  const opt = (sel, any) => (any ? `<option value="">any</option>` : "") + ports.map(x => `<option value="${x.code}" ${x.code === sel ? "selected" : ""}>${x.name} (${loc(x.code)})</option>`).join("");
  $("libFilters").innerHTML = `<label>From<select id="libFrom">${opt("INNSA")}</select></label><label>To<select id="libTo">${opt("", true)}</select></label>`;
  const show = () => {
    const f = $("libFrom").value, t = $("libTo").value;
    const rows = D.route_library.filter(r => r.from === f && (!t || r.to === t));
    $("libTable").innerHTML = `<table class="legs"><tr><th>Route ID</th><th>To</th><th>Route</th><th>Sea</th><th>Road</th><th>Total</th></tr>` + rows.map(r =>
      `<tr><td class="mono"><a href="#route=${r.route_id}" data-open="${r.route_id}">${r.route_id}</a></td><td>${P[r.to].name}</td><td>${r.description}</td><td class="dist">${int(r.sea_nm)} nm</td><td class="dist">${r.road_km ? int(r.road_km) + " km" : ""}</td><td class="dist">${int(r.sea_nm * nmKm + (r.road_km || 0))} km</td></tr>`).join("") + `</table>`;
    document.querySelectorAll("[data-open]").forEach(a => a.addEventListener("click", ev => { ev.preventDefault(); openRoute(a.dataset.open); document.getElementById("s2b").scrollIntoView({ behavior: "smooth" }); }));
  };
  $("libFrom").addEventListener("change", show); $("libTo").addEventListener("change", show); show();
  $("libDownload").addEventListener("click", () => {
    const head = "route_id,from,to,variant,description,sea_nm,road_km\n";
    const body = D.route_library.map(r => [r.route_id, r.from, r.to, r.variant, `"${r.description}"`, r.sea_nm, r.road_km ?? ""].join(",")).join("\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([head + body], { type: "text/csv" })); a.download = "route_library.csv"; a.click();
  });
}
function openRoute(id) { const r = BYID[id]; if (r) setRoute([r.from, r.to], [r.variant]); }

drawStops();
const hp = (INITIAL_HASH.match(/preset=(\d+)/) || [])[1], hr = (INITIAL_HASH.match(/route=([a-z]{3}_[a-z]{3}_[a-z]+)/) || [])[1];
if (hr && BYID[hr]) openRoute(hr); else if (hp !== undefined && ROUTE_PRESETS[+hp]) { const r = ROUTE_PRESETS[+hp]; setRoute(r.stops, r.legs); } else renderRoute();
drawLibrary();

findings();
update();

// =====================================================================================
// Terminal: function keys, command line, router, HOME, MON, DESK, FA
// =====================================================================================
const FNS = [
  ["HOME", "Overview, headline numbers, functions"], ["MON", "Market monitor: fuel charges by route" + (DESK ? ", oil, rupee, shipping and exporter shares" : "")],
  ["BOX", "Carton fit: how many cartons really fit"], ["SHIP", "Shipment margin by fill and ocean cost"],
  ["ROUTE", "Route builder and labelled route library"], ["OIL", "What oil does to the fuel charge and margin"],
  ["HEDGE", "Fixed fuel charge: exporter and trader"], ["DESK", "Positions desk: value at risk and stress replays"],
  ["FA", "Company forecast from unit economics (Maersk)"], ["FIND", "Findings and figures"], ["SRC", "Sources, method, limits"],
];
$("fkeys").innerHTML = FNS.map(([c], i) => `<button type="button" data-fn="${c}"><b>${i < 10 ? "F" + (i + 1) : "F" + (i + 1)}</b>${c}</button>`).join("");
document.querySelectorAll(".fkeys button").forEach(b => b.addEventListener("click", () => show(b.dataset.fn)));

function show(fn) {
  current = fn;
  document.querySelectorAll(".panel").forEach(p => p.classList.toggle("on", p.dataset.fn === fn));
  document.querySelectorAll(".fkeys button").forEach(b => b.classList.toggle("on", b.dataset.fn === fn));
  if (["SHIP", "OIL", "HEDGE", "BOX"].includes(fn)) update();
  if (fn === "ROUTE") renderRoute();
  if (fn === "DESK") renderDesk();
  if (fn === "FA") renderFA();
  if (fn === "MON") renderMon();
  if (fn !== "ROUTE") history.replaceState(null, "", "#" + fn.toLowerCase());
  window.scrollTo(0, 0);
}

// ----- command line -----
const routeIds = (D.route_library || []).map(r => r.route_id);
function suggestions(q) {
  const u = q.trim().toUpperCase(), out = [];
  for (const [c, d] of FNS) if (!u || c.startsWith(u.split(" ")[0])) out.push([c, d]);
  if (q.trim().length >= 2) for (const id of routeIds) if (id.startsWith(q.trim().toLowerCase().replace(/\s+/g, "_"))) { out.push(["ROUTE " + id, BYID[id].description]); if (out.length > 10) break; }
  if (/^OIL/.test(u)) out.unshift(["OIL <price>", "set Brent, e.g. OIL 110"]);
  if (/^BOX/.test(u)) out.unshift(["BOX <LxWxH> <kg>", "e.g. BOX 400x300x250 7"]);
  if (/^FA/.test(u)) out.unshift(["FA MAERSK", "Maersk Ocean forecast from unit economics"]);
  return out.slice(0, 10);
}
let sIdx = -1;
function drawSuggest() {
  const list = suggestions($("cmd").value);
  $("suggest").innerHTML = list.map(([c, d], i) => `<li data-c="${c}" class="${i === sIdx ? "on" : ""}"><b>${c}</b><span>${d}</span></li>`).join("");
  $("suggest").style.display = list.length && document.activeElement === $("cmd") ? "block" : "none";
  document.querySelectorAll("#suggest li").forEach(li => li.addEventListener("mousedown", ev => { ev.preventDefault(); run(li.dataset.c.replace(/<.*>/, "").trim()); }));
}
function run(text) {
  const t = text.trim(); if (!t) return;
  const parts = t.split(/\s+/), head = parts[0].toUpperCase();
  const asRoute = t.toLowerCase().replace(/\s+/g, "_").replace(/^route_/, "");
  if (BYID[asRoute]) { openRoute(asRoute); show("ROUTE"); }
  else if (head === "OIL" && parts[1] && !isNaN(+parts[1])) { $("brent").value = Math.max(40, Math.min(160, +parts[1])); show("OIL"); }
  else if (head === "BOX" && parts[1]) {
    const d = parts[1].toLowerCase().split("x").map(Number);
    if (d.length === 3 && d.every(x => x > 0)) { set("cl", d[0]); set("cw", d[1]); set("ch", d[2]); }
    if (parts[2] && +parts[2] > 0) set("ckg", +parts[2].replace(/kg/i, ""));
    show("BOX");
  }
  else if (head === "FA") { faCompany = (parts[1] || "MAERSK").toUpperCase(); show("FA"); }
  else if (head === "HELP") show("HOME");
  else if (FNS.some(([c]) => c === head)) show(head);
  else { $("statusLeft").textContent = `Unknown command "${t}". Type HELP.`; return; }
  $("cmd").value = ""; sIdx = -1; drawSuggest(); $("cmd").blur();
}
$("cmd").addEventListener("input", () => { sIdx = -1; drawSuggest(); });
$("cmd").addEventListener("focus", drawSuggest);
$("cmd").addEventListener("blur", () => setTimeout(() => ($("suggest").style.display = "none"), 120));
$("cmd").addEventListener("keydown", ev => {
  const list = suggestions($("cmd").value);
  if (ev.key === "ArrowDown") { sIdx = Math.min(list.length - 1, sIdx + 1); drawSuggest(); ev.preventDefault(); }
  else if (ev.key === "ArrowUp") { sIdx = Math.max(-1, sIdx - 1); drawSuggest(); ev.preventDefault(); }
  else if (ev.key === "Enter") { run(sIdx >= 0 ? list[sIdx][0].replace(/<.*>/, "").trim() : $("cmd").value); }
  else if (ev.key === "Escape") { $("cmd").value = ""; sIdx = -1; drawSuggest(); $("cmd").blur(); }
});
document.addEventListener("keydown", ev => {
  const typing = ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName);
  if (ev.key === "/" && !typing) { ev.preventDefault(); $("cmd").focus(); }
  if (ev.altKey && /^Digit[0-9]$/.test(ev.code)) { const i = (+ev.code.slice(5) + 9) % 10; if (FNS[i]) { ev.preventDefault(); show(FNS[i][0]); } }
});

// ----- clock and status -----
function tick() {
  const now = new Date(), f = tz => now.toLocaleTimeString("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit" });
  $("clock").textContent = `MUMBAI ${f("Asia/Kolkata")}  DUBAI ${f("Asia/Dubai")}  LONDON ${f("Europe/London")}  NEW YORK ${f("America/New_York")}`;
}
tick(); setInterval(tick, 30000);
$("mode").textContent = PUBLIC ? "public build: results only" : DESK ? "research build: full data + market prices" : "research build: full data";
$("mode").classList.add(PUBLIC ? "public" : "local");
$("statusLeft").textContent = `Data built ${D.generated}  |  Brent ${money(D.brent_spot.usd)} (EIA, ${D.brent_spot.date})${DESK ? `  |  market prices ${DESK.as_of} (Yahoo, private)` : ""}`;
$("modeNote").textContent = PUBLIC
  ? "This is the public build: the tool, the code and the results. The datasets behind them (distance matrices, price series, report tables) stay private, so the route library here covers the study's own routes and the positions desk works on shocks you enter."
  : "Research build: every dataset is loaded. Market prices on MON and DESK come from Yahoo Finance for private research and are never published.";

// ----- HOME -----
function renderHome() {
  const a = D.findings.q3[0], q4 = D.findings.q4, q7 = D.fa.maersk.q7;
  const pass = Object.values(q4).filter(v => v.registered.effectiveness_r2 >= 0.8).length;
  tiles($("homeTiles"), [
    { label: "Fuel share of the 2026 India-UAE jump", value: pct(a.fuel_share, 1), sub: `${usd0(a.fuel_part_of_jump)} of ${usd0(a.jump)} per 40ft; Hormuz emergency increase ${pct(a.emergency_share_of_jump)}` },
    { label: "Oil hedge clears 80% of fuel-charge swings", value: `${pass} of ${Object.keys(q4).length} routes`, sub: "the carrier's 2026 formula change was the bigger risk" },
    { label: "Fuel estimate for unlisted routes", value: `${pct(D.q6.adopted_mean_ape)} error`, sub: `median per-mile rate, left-out test (straight line: ${pct(D.q6.mean_ape.M0_line)})` },
    { label: "Maersk forecast from unit economics", value: q7.beats_baselines ? "beats baselines" : "no better than naive", sub: `error ${usd0(q7.mae_usd_m.unit_economics)}m vs ${usd0(q7.mae_usd_m.naive_last_quarter)}m (n ${q7.n_common}, small sample)` },
    { label: "Maersk freight-rate sensitivity", value: `${q7.sensitivities.model_usd_bn.freight_rate.toFixed(2)}bn`, sub: `per 100 USD/FFE; Maersk guides ${q7.sensitivities.guidance_usd_bn.freight_rate}bn` },
    { label: "Fuel passed on by Maersk's fuel fee", value: `${pct(q7.sensitivities.implied_fuel_fee_coverage_range[0])} to ${pct(q7.sensitivities.implied_fuel_fee_coverage_range[1])}`, sub: "implied by its own guidance, which is rounded to 0.1bn" },
  ]);
  $("homeFns").innerHTML = FNS.map(([c, d], i) => `<tr><td>F${i + 1} ${c}</td><td>${d}</td></tr>`).join("") +
    `<tr><td>ROUTE nsa_nyc_b</td><td>open a labelled route</td></tr><tr><td>OIL 110</td><td>set Brent and jump to OIL</td></tr><tr><td>BOX 400x300x250 7</td><td>set a carton</td></tr>`;
}

// ----- MON -----
function spark(vals, w = 110, h = 22) {
  const v = vals.filter(x => x != null && isFinite(x)); if (v.length < 2) return "";
  const lo = Math.min(...v), hi = Math.max(...v), up = v[v.length - 1] >= v[0];
  const pts = v.map((x, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(h - 2 - (x - lo) / (hi - lo || 1) * (h - 4)).toFixed(1)}`).join(" ");
  return `<svg width="${w}" height="${h}"><polyline fill="none" stroke="${css(up ? "--s1" : "--s2")}" stroke-width="1.5" points="${pts}"/></svg>`;
}
const chgCell = v => v == null || !isFinite(v) ? "<td></td>" : `<td class="${v >= 0 ? "up" : "dn"}">${v >= 0 ? "+" : ""}${(v * 100).toFixed(1)}%</td>`;
function renderMon() {
  const hist = D.charges_history;
  const rows = Object.entries(D.routes).map(([k, r]) => {
    const yearAgo = hist ? hist.filter(h => h.route === k).slice(-5)[0] : null;
    return `<tr><td>${r.name}</td><td class="mono">${r.maersk_trade_2026}</td><td class="n">${usd0(r.latest_charge.dry40)}</td>` +
      (yearAgo ? chgCell(r.latest_charge.dry40 / yearAgo.dry40 - 1) : "<td></td>") + `<td class="n">${r.latest_charge.effective}</td></tr>`;
  }).join("");
  $("monBoard").innerHTML = `<div class="cols2"><div class="box"><h3>Maersk fuel charge per 40ft, by route</h3><table class="mon"><tr><th>Route</th><th>Maersk trade</th><th>Charge</th><th>Vs a year ago</th><th>From</th></tr>${rows}</table></div>` +
    `<div class="box"><h3>Fuel</h3><table class="mon"><tr><th>Series</th><th>Last</th><th>Date</th></tr>` +
    `<tr><td>Brent spot (EIA)</td><td class="n">${money(D.brent_spot.usd)}</td><td class="n">${D.brent_spot.date}</td></tr>` +
    `<tr><td>Ship fuel VLSFO, Maersk's review average</td><td class="n">${money(D.latest_vlsfo.usd_t, 0)}/t</td><td class="n">${D.latest_vlsfo.effective}</td></tr>` +
    `<tr><td>Ship fuel implied by Brent (Q2 line)</td><td class="n">${money(D.q2_chain.intercept + D.q2_chain.slope * D.brent_spot.usd, 0)}/t</td><td class="n">${D.brent_spot.date}</td></tr>` +
    `<tr><td>WTI futures curve, contract 4 / contract 1</td><td class="n">${D.wti_curve_ratio.toFixed(3)}</td><td></td></tr></table></div></div>`;
  if (!DESK) { $("monTable").innerHTML = `<p class="note">${PUBLIC ? "Live market prices (oil futures, the rupee, shipping and exporter shares) come from Yahoo Finance and stay in the private research build." : "Run make desk to load market prices (Yahoo Finance, private research only)."}</p>`; $("monAsof").textContent = ""; return; }
  $("monAsof").textContent = `prices ${DESK.as_of}, Yahoo Finance, private research only`;
  const groups = { oil: "Oil", fx: "Rupee", shipping: "Container lines", india_logistics: "India ports and logistics", india_exporter: "India exporters" };
  let html = `<table class="mon"><tr><th>Name</th><th>Ticker</th><th>Last</th><th>CCY</th><th>Close of</th><th>1D</th><th>1M</th><th>YTD</th><th>1Y</th><th>Vol 1Y</th><th>52 weeks</th></tr>`;
  for (const [g, gl] of Object.entries(groups)) {
    html += `<tr class="grp"><td colspan="11">${gl}</td></tr>`;
    for (const m of DESK.monitor.filter(x => x.group === g))
      html += `<tr><td>${m.name}</td><td class="mono">${m.ticker}</td><td class="n">${m.last_local.toLocaleString("en-US", { maximumFractionDigits: 2 })}</td><td>${m.currency}</td><td class="n">${m.last_date}</td>${chgCell(m.d1)}${chgCell(m.m1)}${chgCell(m.ytd)}${chgCell(m.y1)}<td class="n">${(m.vol_1y * 100).toFixed(0)}%</td><td>${spark(m.spark)}</td></tr>`;
  }
  $("monTable").innerHTML = html + `</table><p class="note">Each 1-day change compares that instrument's own last two closes. Changes are in US dollars (local prices converted); the rupee row is rupees per dollar, so up means a weaker rupee.</p>`;
}

// ----- DESK -----
const GROUP_LABEL = { oil: "Oil", fx: "Rupee", shipping: "Container lines", india_logistics: "India logistics", india_exporter: "India exporters", fuel_swap: "Fuel swaps sold", freight: "Freight" };
const desk = {
  rows: DESK ? [
    { kind: "mkt", ticker: "BZ=F", usd: 100000 }, { kind: "mkt", ticker: "INR=X", usd: 100000 },
    { kind: "mkt", ticker: "MAERSK-B.CO", usd: -50000 }, { kind: "mkt", ticker: "LTFOODS.NS", usd: 50000 },
    { kind: "swap", containers: 20 }, { kind: "freight", containers: 10 },
  ] : [
    { kind: "grp", group: "oil", usd: 100000, shock: 0.6 }, { kind: "grp", group: "fx", usd: 100000, shock: 0.03 },
    { kind: "grp", group: "shipping", usd: -50000, shock: 0.2 }, { kind: "grp", group: "india_exporter", usd: 50000, shock: -0.1 },
    { kind: "swap", containers: 20 }, { kind: "freight", containers: 10 },
  ],
};
const gulfChain = () => D.routes.gulf.chain;
const swapPnl = (containers, brentMove) => -containers * (E.chargeFromBrent(D.brent_spot.usd * (1 + brentMove), gulfChain()) - E.chargeFromBrent(D.brent_spot.usd, gulfChain()));
const hormuzFreight = () => { const r = D.findings.q3[0]; return r.jump; };
function deskRowHtml(r, i) {
  const del = `<button type="button" class="btn" data-del="${i}">x</button>`;
  if (r.kind === "mkt") return `<tr><td>Market</td><td><select data-k="${i}:ticker">${DESK.instruments.map(x => `<option value="${x.ticker}" ${x.ticker === r.ticker ? "selected" : ""}>${x.name} (${x.ticker})</option>`).join("")}</select></td><td><input type="number" step="1000" data-k="${i}:usd" value="${r.usd}"></td><td class="muted">USD, negative = short</td><td>${del}</td></tr>`;
  if (r.kind === "grp") return `<tr><td>Group</td><td><select data-k="${i}:group">${["oil", "fx", "shipping", "india_logistics", "india_exporter"].map(g => `<option value="${g}" ${g === r.group ? "selected" : ""}>${GROUP_LABEL[g]}</option>`).join("")}</select></td><td><input type="number" step="1000" data-k="${i}:usd" value="${r.usd}"></td><td>shock % <input type="number" step="1" data-k="${i}:shockpct" value="${Math.round(r.shock * 100)}" style="width:70px"></td><td>${del}</td></tr>`;
  if (r.kind === "swap") return `<tr><td>Fuel swap sold</td><td class="muted">fixed Gulf fuel charge sold to exporters (HEDGE)</td><td><input type="number" step="1" data-k="${i}:containers" value="${r.containers}"></td><td class="muted">containers a quarter</td><td>${del}</td></tr>`;
  return `<tr><td>Freight</td><td class="muted">long India to Gulf freight, USD per 40ft</td><td><input type="number" step="1" data-k="${i}:containers" value="${r.containers}"></td><td class="muted">containers</td><td>${del}</td></tr>`;
}
function renderDesk() {
  $("deskAsof").textContent = DESK ? `prices ${DESK.as_of}, Yahoo Finance, private research only` : "public build";
  $("deskNote").textContent = DESK
    ? "Positions in US dollars. Value at risk replays the last 500 trading days of each instrument together, so their correlations are kept. Fuel swaps are revalued through the Brent to ship fuel to Maersk charge chain. Freight has no daily price history, so it enters the stress replays only."
    : "Public build: market prices stay private, so enter a shock for each group. Fuel swaps and freight use the study's own results (the Brent chain and the Hormuz move).";
  const head = `<tr><th>Type</th><th>Instrument</th><th>Size</th><th></th><th></th></tr>`;
  $("deskPositions").innerHTML = `<table class="legs pos">${head}${desk.rows.map(deskRowHtml).join("")}</table>` +
    `<div class="presets"><button type="button" class="btn" id="addMkt">+ ${DESK ? "market position" : "group position"}</button><button type="button" class="btn" id="addSwap">+ fuel swap</button><button type="button" class="btn" id="addFreight">+ freight</button></div>`;
  document.querySelectorAll("[data-k]").forEach(el => el.addEventListener("change", ev => {
    const [i, k] = ev.target.dataset.k.split(":"), r = desk.rows[+i], v = ev.target.value;
    if (k === "shockpct") r.shock = +v / 100; else r[k] = ["usd", "containers"].includes(k) ? +v : v;
    renderDesk();
  }));
  document.querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", () => { desk.rows.splice(+b.dataset.del, 1); renderDesk(); }));
  $("addMkt").onclick = () => { desk.rows.push(DESK ? { kind: "mkt", ticker: "ZIM", usd: 10000 } : { kind: "grp", group: "shipping", usd: 10000, shock: 0.1 }); renderDesk(); };
  $("addSwap").onclick = () => { desk.rows.push({ kind: "swap", containers: 10 }); renderDesk(); };
  $("addFreight").onclick = () => { desk.rows.push({ kind: "freight", containers: 10 }); renderDesk(); };

  const groupOf = t => DESK.instruments.find(x => x.ticker === t).group;
  const expo = {};
  const bpc = E.barrelsPerContainer(gulfChain());
  for (const r of desk.rows) {
    if (r.kind === "mkt") expo[groupOf(r.ticker)] = (expo[groupOf(r.ticker)] || 0) + r.usd;
    if (r.kind === "grp") expo[r.group] = (expo[r.group] || 0) + r.usd;
    if (r.kind === "swap") expo.fuel_swap = (expo.fuel_swap || 0) - r.containers * bpc * D.brent_spot.usd;
    if (r.kind === "freight") expo.freight = (expo.freight || 0) + r.containers * (D.routes.gulf.presets[0]?.all_in || 0);
  }
  const t = [];
  let scen = [];
  if (DESK) {
    const n = DESK.returns_dates.length, pnl = new Float64Array(n), b = DESK.returns["BZ=F"];
    for (const r of desk.rows) {
      if (r.kind === "mkt") { const x = DESK.returns[r.ticker]; for (let d = 0; d < n; d++) pnl[d] += r.usd * x[d]; }
      if (r.kind === "swap") for (let d = 0; d < n; d++) pnl[d] += swapPnl(r.containers, b[d]);
    }
    const v95 = -E.percentile(pnl, 5), v99 = -E.percentile(pnl, 1), worst = Math.min(...pnl);
    t.push({ label: "1-day value at risk, 95%", value: usd0(v95), sub: `historical, ${n} trading days to ${DESK.as_of}` },
           { label: "1-day value at risk, 99%", value: usd0(v99), sub: "a loss this large or worse on 1 day in 100" },
           { label: "Worst single day", value: usd0(worst), sub: DESK.returns_dates[pnl.indexOf(worst)], cls: "neg" });
    scen = Object.entries(DESK.stress).map(([k, s]) => {
      let p = 0;
      for (const r of desk.rows) {
        if (r.kind === "mkt") p += r.usd * (s.moves[r.ticker] ?? 0);
        if (r.kind === "swap") p += swapPnl(r.containers, s.moves["BZ=F"] ?? 0);
        if (r.kind === "freight" && k === "hormuz") p += r.containers * hormuzFreight();
      }
      return [`${s.label} ${s.from.slice(0, 4)}${s.to.slice(0, 4) !== s.from.slice(0, 4) ? "-" + s.to.slice(2, 4) : ""}`, p];
    });
  } else {
    let p = 0;
    for (const r of desk.rows) {
      if (r.kind === "grp") p += r.usd * r.shock;
      if (r.kind === "swap") p += swapPnl(r.containers, (desk.rows.find(x => x.kind === "grp" && x.group === "oil") || { shock: 0 }).shock);
      if (r.kind === "freight") p += r.containers * hormuzFreight();
    }
    scen = [["Your shocks + Hormuz freight", p]];
    t.push({ label: "Profit or loss under your shocks", value: usd0(p), cls: p < 0 ? "neg" : "pos", sub: "group shocks you entered, fuel swaps via the Brent chain, freight at the April 2026 Gulf jump" });
  }
  t.push({ label: "Gross exposure", value: usd0(Object.values(expo).reduce((s, v) => s + Math.abs(v), 0)), sub: "sum of absolute group exposures, USD" });
  tiles($("deskTiles"), t);
  barChart($("deskStress"), scen, "stress replay profit or loss, USD");
  $("capStress").textContent = DESK ? "Each window replays every instrument's actual move between the two dates. Freight is marked only in the Hormuz window (Drewry: JNPT to Jebel Ali rose by " + usd0(hormuzFreight()) + " per 40ft by April 2026)." + missingNote() : "";
  barChart($("deskExposure"), Object.entries(expo).map(([g, v]) => [GROUP_LABEL[g] || g, v]), "net exposure, USD");
  if (DESK) heatmap($("deskCorr"), DESK.corr); else $("corrFig").style.display = "none";
  $("capCorr").textContent = DESK ? "Correlation of daily returns over the last two years (teal positive, warm negative, grey near zero)." : "";
}

// instruments that were not listed yet in a stress window count as zero there, so say so
function missingNote() {
  const held = desk.rows.filter(r => r.kind === "mkt").map(r => r.ticker), out = [];
  for (const s of Object.values(DESK.stress)) { const m = held.filter(t => s.moves[t] == null); if (m.length) out.push(`${m.join(", ")} in the ${s.label}`); }
  return out.length ? ` No price existed for ${out.join("; ")}, so it counts as zero there.` : "";
}

function barChart(el, rows, label) {
  const longest = Math.max(...rows.map(r => String(r[0]).length), 4);
  const W = Math.max(320, el.clientWidth || 600), rh = 26, m = { l: Math.min(340, 16 + longest * 7.2), r: 90, t: 8, b: 26 }, H = m.t + m.b + rows.length * rh;
  const max = Math.max(1, ...rows.map(r => Math.abs(r[1]))), X = v => m.l + (v + max) / (2 * max) * (W - m.l - m.r);
  let s = `<svg width="${W}" height="${H}" role="img" aria-label="${label}"><line x1="${X(0)}" x2="${X(0)}" y1="${m.t}" y2="${H - m.b}" stroke="${css("--muted")}"/>`;
  rows.forEach(([name, v], i) => {
    const y = m.t + i * rh, x0 = Math.min(X(0), X(v)), w = Math.max(2, Math.abs(X(v) - X(0)));
    s += `<text x="${m.l - 8}" y="${y + rh / 2 + 4}" text-anchor="end" font-size="11.5" fill="${css("--ink")}">${name}</text>` +
      `<rect x="${x0}" y="${y + 5}" width="${w}" height="${rh - 10}" rx="2" fill="${css(v >= 0 ? "--s1" : "--s2")}"><title>${name}: ${usd0(v)}</title></rect>` +
      `<text x="${v >= 0 ? X(v) + 6 : X(v) - 6}" y="${y + rh / 2 + 4}" text-anchor="${v >= 0 ? "start" : "end"}" font-size="11.5" fill="${css("--ink")}">${usd0(v)}</text>`;
  });
  el.innerHTML = s + `<text x="${(m.l + W - m.r) / 2}" y="${H - 6}" text-anchor="middle" font-size="11" fill="${css("--muted")}">${label}</text></svg>`;
}

function heatmap(el, c) {
  const n = c.tickers.length, cell = 30, m = { l: 110, t: 96 }, W = m.l + n * cell + 70, H = m.t + n * cell + 10;
  const mix = (a, b, f) => a.map((x, i) => Math.round(x + (b[i] - x) * f));
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), grey = [40, 48, 54];
  const pos = hex(css("--s1")), neg = hex(css("--s2"));
  let s = `<svg width="${W}" height="${H}" role="img" aria-label="correlation heatmap">`;
  c.tickers.forEach((t, i) => {
    s += `<text x="${m.l - 6}" y="${m.t + i * cell + cell / 2 + 4}" text-anchor="end" font-size="10.5" fill="${css("--ink")}">${t}</text>`;
    s += `<text transform="translate(${m.l + i * cell + cell / 2 + 4} ${m.t - 6}) rotate(-55)" font-size="10.5" fill="${css("--ink")}">${t}</text>`;
    c.tickers.forEach((u, j) => {
      const v = c.matrix[i][j], col = mix(grey, v >= 0 ? pos : neg, Math.min(1, Math.abs(v)));
      s += `<rect x="${m.l + j * cell + 1}" y="${m.t + i * cell + 1}" width="${cell - 2}" height="${cell - 2}" fill="rgb(${col})"><title>${t} / ${u}: ${v.toFixed(2)}</title></rect>`;
      if (cell >= 28) s += `<text x="${m.l + j * cell + cell / 2}" y="${m.t + i * cell + cell / 2 + 3}" text-anchor="middle" font-size="9" fill="#E6EDF3">${v.toFixed(1)}</text>`;
    });
  });
  el.innerHTML = s + "</svg>";
}

// ----- FA -----
let faCompany = "MAERSK";
function renderFA() {
  $("faCompanies").innerHTML = `<button type="button" class="${faCompany === "MAERSK" ? "on" : ""}" data-co="MAERSK">MAERSK  Ocean</button><button type="button" class="${faCompany === "LTFOODS" ? "on" : ""}" data-co="LTFOODS">LT FOODS  basmati exporter</button>`;
  document.querySelectorAll("[data-co]").forEach(b => b.addEventListener("click", () => { faCompany = b.dataset.co; renderFA(); }));
  if (faCompany !== "MAERSK") { $("faBody").innerHTML = `<p class="callout">LT Foods: next. Its quarterly history comes from its own filings (Yahoo holds only five quarters, and BSE refuses requests from outside India). The forecast rules will be fixed and committed before any of its data is fitted.</p>`; return; }
  const F = D.fa.maersk, q7 = F.q7, sens = q7.sensitivities, last = F.latest || F.quarters[F.quarters.length - 1];
  const bt = F.backtest.filter(r => r.unit_economics != null);
  $("faBody").innerHTML = `
    <div class="tiles" id="faTiles"></div>
    <div class="cols2">
      <figure class="chart"><div id="faBacktest"></div><figcaption>Ocean EBITDA, USD million: actual against the unit-economics forecast and last quarter's value. Rules fixed in advance; ${q7.n_common} shared quarters, so small sample.</figcaption></figure>
      <div><div class="grid inputs"><label>Quarter<select id="faQ">${F.attribution.map(a => `<option ${a.quarter === F.attribution[F.attribution.length - 1].quarter ? "selected" : ""}>${a.quarter}</option>`).join("")}</select></label></div>
      <figure class="chart"><div id="faAttr"></div><figcaption>What moved Ocean EBITDA from the quarter before, USD million.</figcaption></figure></div>
    </div>
    <div class="cols2">
      <div class="box"><h3>Sensitivities: model against Maersk's guidance</h3><table class="mon"><tr><th>Change</th><th>Model (one quarter)</th><th>Maersk (full-year 2026)</th></tr>
        <tr><td>Freight rate +100 USD/FFE</td><td class="n">${sens.model_usd_bn.freight_rate.toFixed(2)}bn</td><td class="n">${sens.guidance_usd_bn.freight_rate}bn</td></tr>
        <tr><td>Volume +100,000 FFE</td><td class="n">${sens.model_usd_bn.volume.toFixed(2)}bn</td><td class="n">${sens.guidance_usd_bn.volume}bn</td></tr>
        <tr><td>Bunker +100 USD/tonne</td><td class="n">${sens.model_usd_bn.bunker_price_gross.toFixed(2)}bn gross</td><td class="n">${sens.guidance_usd_bn.bunker_price}bn net of fuel fee</td></tr></table>
        <p class="note">The freight sensitivity matches. Volume does not: an extra container earns far less than the average one, which a unit-economics identity cannot see. Fuel: Maersk's net figure implies its fuel fee passes between ${pct(sens.implied_fuel_fee_coverage_range[0])} and ${pct(sens.implied_fuel_fee_coverage_range[1])} of a fuel rise to customers; the range is wide because the guidance is rounded to 0.1bn.</p></div>
      <div class="box"><h3>Scenario: next quarter</h3><div class="grid inputs">
        <label>Freight rate, USD/FFE<input type="number" id="faRate" value="${Math.round(last.freight_rate)}" step="10"></label>
        <label>Volume, thousand FFE<input type="number" id="faVol" value="${Math.round(last.volume_kffe)}" step="10"></label>
        <label>Bunker price, USD/tonne<input type="number" id="faBp" value="${Math.round(last.bunker_price)}" step="5"></label>
        <label>Fuel passed on by the fuel fee, %<input type="number" id="faCov" value="${Math.round(sens.implied_fuel_fee_coverage * 100)}" step="5"></label></div>
        <div class="tiles" id="faScen"></div></div>
    </div>
    <div id="faTable"></div>`;
  tiles($("faTiles"), [
    { label: `Ocean EBITDA, ${last.quarter}`, value: `${usd0(last.ebitda)}m`, sub: `revenue ${usd0(last.revenue)}m` },
    { label: "Loaded freight rate", value: usd0(last.freight_rate), sub: "USD per FFE" },
    { label: "Loaded volume", value: `${int(last.volume_kffe)}k`, sub: "FFE" },
    { label: "Bunker price", value: usd0(last.bunker_price), sub: "USD per tonne" },
    { label: "Forecast test", value: q7.beats_baselines ? "beats baselines" : "no better than naive", sub: `mean error ${usd0(q7.mae_usd_m.unit_economics)}m vs ${usd0(q7.mae_usd_m.naive_last_quarter)}m (last quarter) and ${usd0(q7.mae_usd_m.same_quarter_last_year)}m (a year ago)` },
  ]);
  const xs = bt.map((r, i) => i), lab = i => bt[Math.round(i)]?.quarter || "";
  lineChart($("faBacktest"), { aria: "Maersk Ocean EBITDA backtest", height: 270, xFmt: lab, yFmt: v => usd0(v), xLabel: "quarter", yLabel: "USD million",
    series: [{ name: "actual", color: css("--ink"), pts: bt.map((r, i) => [i, r.actual]) },
             { name: "unit economics", color: css("--s1"), pts: bt.map((r, i) => [i, r.unit_economics]) },
             { name: "last quarter", color: css("--s2"), pts: bt.map((r, i) => [i, r.naive_last_quarter]) }] });
  const drawAttr = () => {
    const a = F.attribution.find(x => x.quarter === $("faQ").value);
    barChart($("faAttr"), [["Freight rate", a.freight_rate], ["Volume", a.volume], ["Bunker price", a.bunker_price], ["Bunker consumption", a.bunker_consumption], ["Other costs and revenue", a.other], ["Total change", a.change]], "USD million");
    $("faAttr").querySelectorAll("text").forEach(tx => { if (/\$/.test(tx.textContent)) tx.textContent = tx.textContent.replace(/^(-?)\$/, "$1$") + "m"; });
  };
  $("faQ").addEventListener("change", drawAttr); drawAttr();
  const scen = () => {
    const k = last.freight_revenue / (last.volume_kffe * last.freight_rate / 1000), cov = +$("faCov").value / 100;
    const model = (vol, rate, bp) => {
      const rev = vol * rate / 1000 * k + last.other_revenue;
      const bunker = (last.bunker_price + (bp - last.bunker_price) * (1 - cov)) * last.bunker_consumption_kt / 1000;
      return [rev, rev - (last.handling_costs / last.volume_kffe * vol + bunker + last.network_costs + last.sga + last.cogs_other / last.revenue * rev)];
    };
    // the scenario moves EBITDA by the model's change from the actual quarter, so unchanged inputs give the actual figure
    const [rev, ebm] = model(+$("faVol").value, +$("faRate").value, +$("faBp").value), [, eb0] = model(last.volume_kffe, last.freight_rate, last.bunker_price);
    const eb = last.ebitda + (ebm - eb0);
    tiles($("faScen"), [{ label: "Ocean EBITDA, scenario", value: `${usd0(eb)}m`, sub: `${eb >= last.ebitda ? "+" : ""}${usd0(eb - last.ebitda)}m vs ${last.quarter}`, cls: eb >= last.ebitda ? "pos" : "neg" },
                        { label: "Ocean revenue, scenario", value: `${usd0(rev)}m`, sub: "freight revenue scales with volume x rate" }]);
  };
  ["faRate", "faVol", "faBp", "faCov"].forEach(id => $(id).addEventListener("input", scen)); scen();
  if (!PUBLIC && F.quarters) {
    const cols = [["quarter", "Quarter"], ["revenue", "Revenue"], ["ebitda", "EBITDA"], ["ebit", "EBIT"], ["volume_kffe", "Volume k FFE"], ["freight_rate", "Rate USD/FFE"], ["bunker_price", "Bunker USD/t"], ["bunker_consumption_kt", "Fuel kt"], ["bunker_costs", "Bunker cost"], ["network_costs", "Network"]];
    $("faTable").innerHTML = `<h3 class="sub">Maersk Ocean, quarterly (research build only)</h3><table class="mon"><tr>${cols.map(c => `<th>${c[1]}</th>`).join("")}</tr>` +
      F.quarters.map(q => `<tr>${cols.map(([k]) => `<td class="${k === "quarter" ? "" : "n"}">${k === "quarter" ? q[k] : int(q[k])}</td>`).join("")}</tr>`).join("") + `</table>`;
  }
}

// ----- start -----
renderHome();
const startFn = (INITIAL_HASH.match(/^#([a-z]+)/) || [])[1]?.toUpperCase();
show(INITIAL_HASH.includes("route=") || INITIAL_HASH.includes("preset=") ? "ROUTE" : FNS.some(([c]) => c === startFn) ? startFn : "HOME");
window.addEventListener("resize", () => show(current));
