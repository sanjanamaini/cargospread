// The tool's engine in the browser. Mirrors src/cargospread/packing.py, model.py and hedge.py;
// web/parity.mjs checks it against the Python answers in web/parity_cases.json.

function orientations(c) {
  const { length_mm: l, width_mm: w, height_mm: h } = c;
  if (c.upright_only) return [[l, w, h], [w, l, h]];
  const perms = [[l, w, h], [l, h, w], [w, l, h], [w, h, l], [h, l, w], [h, w, l]];
  const seen = new Set();
  return perms.filter(p => { const k = p.join("x"); if (seen.has(k)) return false; seen.add(k); return true; })
    .sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]);
}

const layers = (h, H, max) => { const n = Math.floor(H / h); return max ? Math.min(n, max) : n; };

export function spaceLimit(box, c) {
  const L = box.length_mm, W = box.width_mm, H = box.height_mm;
  const ors = orientations(c);
  let best = 0, layout = "";
  for (const [a, b, h] of ors) {
    const n = Math.floor(L / a) * Math.floor(W / b) * layers(h, H, c.max_layers);
    if (n > best) { best = n; layout = `one block, cartons ${a} x ${b} mm along the floor`; }
  }
  for (const [a1, b1, h1] of ors) for (const [a2, b2, h2] of ors) {
    if (a1 === a2 && b1 === b2 && h1 === h2) continue;
    const row1 = Math.floor(W / b1) * layers(h1, H, c.max_layers);
    const row2 = Math.floor(W / b2) * layers(h2, H, c.max_layers);
    for (let k = 1; k <= Math.floor(L / a1); k++) {
      const rest = L - k * a1;
      const n = k * row1 + Math.floor(rest / a2) * row2;
      if (n > best) { best = n; layout = `${k} rows of ${a1} x ${b1} mm, then ${Math.floor(rest / a2)} rows turned ${a2} x ${b2} mm`; }
    }
  }
  return { count: best, layout };
}

export function fit(box, c) {
  const s = spaceLimit(box, c);
  const byWeight = Math.floor(box.payload_kg / c.gross_kg);
  const n = Math.min(s.count, byWeight);
  const vBox = box.length_mm * box.width_mm * box.height_mm;
  const vCarton = c.length_mm * c.width_mm * c.height_mm;
  return {
    max_cartons: n, by_space: s.count, by_weight: byWeight,
    binding: s.count <= byWeight ? "space" : "weight", layout: s.layout,
    volume_used: n * vCarton / vBox, naive_volume_ratio: Math.floor(vBox / vCarton),
  };
}

// e: {price, cogs, truck, local, insurance_pct, all_in, fuel, emergency, cartons_loaded}
export function economics(e) {
  const perContainer = e.all_in + e.truck + e.local;
  const insurance = e.insurance_pct * e.price;
  const n = e.cartons_loaded;
  const freightPerCarton = perContainer / n;
  const margin = e.price - e.cogs - freightPerCarton - insurance;
  return {
    freight_per_carton: freightPerCarton, fuel_per_carton: e.fuel / n, margin_per_carton: margin,
    margin_pct: margin / e.price, margin_per_container: margin * n, base: e.all_in - e.fuel - e.emergency,
  };
}

export function lclBreakEven(c, e) {
  const n = e.cartons_loaded;
  const cbm = n * c.length_mm * c.width_mm * c.height_mm / 1e9;
  const tonnes = n * c.gross_kg / 1000;
  return (e.all_in + e.local) / Math.max(cbm, tonnes);
}

export const chargeFromBrent = (b, ch) => ch.charge_intercept + ch.charge_slope * (ch.vlsfo_intercept + ch.vlsfo_slope * b);
export const residualSd = ch => Math.hypot(ch.charge_slope * ch.vlsfo_resid_sd, ch.charge_resid_sd);
export const barrelsPerContainer = ch => ch.charge_slope * ch.vlsfo_slope;
export const traderMinPrice = (fwd, ch, z = 1.65) => chargeFromBrent(fwd, ch) + z * residualSd(ch);
export const supplierMaxPrice = (price, cogs, minMargin, cartons, otherPerContainer, insurance = 0) =>
  (price - cogs - insurance - minMargin) * cartons - otherPerContainer;

// seeded normal draws so the page shows the same spread on every load
function mulberry32(a) {
  return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
export function normals(n, seed = 20261218) {
  const r = mulberry32(seed), out = new Float64Array(n);
  for (let i = 0; i < n; i += 2) {
    const u = Math.max(r(), 1e-12), v = r(), m = Math.sqrt(-2 * Math.log(u));
    out[i] = m * Math.cos(2 * Math.PI * v); if (i + 1 < n) out[i + 1] = m * Math.sin(2 * Math.PI * v);
  }
  return out;
}

export function percentile(arr, p) {
  const s = Array.from(arr).sort((a, b) => a - b);
  const i = (s.length - 1) * p / 100, lo = Math.floor(i), hi = Math.ceil(i);
  return s[lo] + (s[hi] - s[lo]) * (i - lo);
}

// The deal for one quarter ahead. s: {price, cogs, minMargin, cartons, otherPerContainer, insurance}
export function deal({ spot, curveRatio, chain, s, multipliers, quarter = 1 }) {
  const z = normals(multipliers.length);
  const sd = residualSd(chain);
  const charges = multipliers.map((m, i) => chargeFromBrent(spot * m[quarter - 1], chain) + sd * z[i]);
  const margins = charges.map(c => s.price - s.cogs - s.insurance - s.otherPerContainer / s.cartons - c / s.cartons);
  const fwd = spot * curveRatio;
  const fMin = traderMinPrice(fwd, chain);
  const fMax = supplierMaxPrice(s.price, s.cogs, s.minMargin, s.cartons, s.otherPerContainer, s.insurance);
  const q05 = percentile(margins, 5);
  return {
    forward: fwd, expected: chargeFromBrent(fwd, chain), fMin, fMax, zone: fMin <= fMax,
    chargeP05: percentile(charges, 5), chargeP50: percentile(charges, 50), chargeP95: percentile(charges, 95),
    marginP05: q05, marginP50: percentile(margins, 50), wantsHedge: q05 < s.minMargin, residualSd: sd,
    barrels: barrelsPerContainer(chain),
  };
}

// Trader who sold N containers a fixed charge F and bought h of the matching barrels at the forward price.
export function traderPnl({ brent, F, N, h, chain, fwd }) {
  const b = barrelsPerContainer(chain);
  return N * (F - chargeFromBrent(brent, chain)) + h * N * b * (brent - fwd);
}

// Ship-fuel charge per 40ft for a sea distance, with the estimator Q6 adopted (leave-one-out test across Maersk's trades)
export const estimateFuelCharge = (nm, vlsfo, fit) => (fit.intercept_t + fit.per_1000nm_t * nm / 1000) * vlsfo;
export function gcKm(a, b) {
  const r = Math.PI / 180, p1 = a.lat * r, p2 = b.lat * r, dl = (b.lon - a.lon) * r;
  const h = Math.sin((p2 - p1) / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * 6371.0088 * Math.asin(Math.min(1, Math.sqrt(h)));
}
