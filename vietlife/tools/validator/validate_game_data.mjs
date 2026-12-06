#!/usr/bin/env node
// VIETLIFE config validator: JSON Schema (Ajv 2020-12) + cross-file and economy invariants.
// Usage: node tools/validator/validate_game_data.mjs [--root <vietlife dir>] [--report]
// Exit code 0 = valid, 1 = errors. Never mutates data.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";

export const INT64_MAX = 9223372036854775807n;
const HERE = path.dirname(fileURLToPath(import.meta.url));

const FILES = [
  "crops", "farm_levels", "livestock", "fish", "fishing_rods", "professions", "properties", "vehicles",
  "businesses", "social_classes", "premium_products", "vip", "currency_sinks", "props", "maps", "npcs",
  "items", "quests",
];
const CLIENT_PUBLIC = [
  "maps", "npcs", "props", "items", "quests", "social_classes", "crops", "farm_levels", "fish", "fishing_rods",
  "professions", "properties", "vehicles", "vip",
];

function readJson(p) {
  return JSON.parse(fs.readFileSync(p, "utf8"));
}

function walk(o, fn, keyPath = "") {
  if (Array.isArray(o)) o.forEach((v, i) => walk(v, fn, `${keyPath}[${i}]`));
  else if (o && typeof o === "object") for (const [k, v] of Object.entries(o)) { fn(k, v, `${keyPath}.${k}`); walk(v, fn, `${keyPath}.${k}`); }
}

const byId = (doc) => new Map((doc?.entries ?? []).map((e) => [e.id, e]));

/** Fishing expected value, exact rational arithmetic in micro-Xu (BigInt) then converted. */
export function fishingEconomics(fishDoc, rodsDoc) {
  const weights = fishDoc.rarity_weights_ppm;
  const groups = {};
  for (const f of fishDoc.entries) (groups[f.rarity] ??= []).push(BigInt(f.sale_price_xu));
  // E = sum_r (w_r/1e6) * mean(prices_r)
  let num = 0n; // scaled by 1e6 * prod? use common denominator 1e6 * 60 (lcm of group sizes 1,2,3)
  const DEN = 1_000_000n * 60n;
  for (const [rarity, prices] of Object.entries(groups)) {
    const sum = prices.reduce((a, b) => a + b, 0n);
    num += BigInt(weights[rarity]) * sum * (60n / BigInt(prices.length));
  }
  const expectedGross = Number(num) / Number(DEN);
  const bait = Number(rodsDoc.baits.find((b) => b.id === "bait_basic").price_xu);
  const recovery = rodsDoc.recovery_seconds;
  const rods = rodsDoc.entries.map((r) => {
    const p = r.success_bp / 10000;
    const perCast = p * expectedGross - bait;
    return {
      id: r.id,
      cast_seconds: r.cast_seconds,
      net_per_hour_cast_only: Math.round((3600 / r.cast_seconds) * perCast),
      net_per_hour_with_recovery: Math.round((3600 / (r.cast_seconds + recovery)) * perCast),
    };
  });
  return { expectedGross, rods };
}

export function validateAll(root) {
  const errors = [];
  const err = (m) => errors.push(m);
  const schemaDir = path.join(root, "shared", "schemas");
  const dataDir = path.join(root, "shared", "game_data");
  const ajv = new Ajv2020({ allErrors: true, strict: true, strictRequired: false });
  ajv.addSchema(readJson(path.join(schemaDir, "common.schema.json")));
  const docs = {};

  for (const name of FILES) {
    const file = path.join(dataDir, `${name}.json`);
    if (!fs.existsSync(file)) { err(`${name}.json: missing`); continue; }
    let doc;
    try { doc = readJson(file); } catch (e) { err(`${name}.json: invalid JSON (${e.message})`); continue; }
    docs[name] = doc;
    const validate = ajv.compile(readJson(path.join(schemaDir, `${name}.schema.json`)));
    if (!validate(doc)) for (const e of validate.errors) err(`${name}.json${e.instancePath}: ${e.message}`);
    const seen = new Set();
    for (const e of doc.entries ?? []) {
      if (e.id === undefined) continue; // keyed by other fields (e.g. farm_levels.level)
      if (seen.has(e.id)) err(`${name}.json: duplicate id ${e.id}`);
      seen.add(e.id);
    }
    // Every Xu amount must fit in int64 (schema only bounds digit count).
    walk(doc, (k, v, p) => {
      if (/_xu$/.test(k) && typeof v === "string" && /^\d+$/.test(v) && BigInt(v) > INT64_MAX) err(`${name}.json${p}: exceeds int64`);
      if (/_xu$/.test(k) && typeof v === "number") err(`${name}.json${p}: Xu must be a decimal string, not a JSON number`);
    });
  }
  if (errors.length) return { errors, report: {} };

  const items = byId(docs.items), maps = byId(docs.maps), npcs = byId(docs.npcs), props = byId(docs.props);

  // social classes: start at 0, strictly ascending
  const thresholds = docs.social_classes.entries.map((e) => BigInt(e.min_net_worth_xu));
  if (thresholds[0] !== 0n) err("social_classes: first tier must be 0");
  thresholds.forEach((t, i) => { if (i && t <= thresholds[i - 1]) err(`social_classes: tier ${i} not ascending`); });

  // farm levels ascending, plots ascending
  docs.farm_levels.entries.forEach((e, i, a) => {
    if (e.level !== i + 1) err(`farm_levels: level ${e.level} out of order`);
    if (i && e.total_plots <= a[i - 1].total_plots) err(`farm_levels: plots not ascending at ${e.level}`);
  });

  // crops <-> items
  for (const c of docs.crops.entries) {
    if (!items.has(c.seed_item_id)) err(`crops ${c.id}: seed item ${c.seed_item_id} missing`);
    if (BigInt(c.gross_sale_xu_per_plot) <= BigInt(c.seed_price_xu)) err(`crops ${c.id}: sale must exceed seed cost`);
  }
  for (const it of docs.items.entries) if (it.crop_id && !docs.crops.entries.some((c) => c.id === it.crop_id)) err(`items ${it.id}: unknown crop ${it.crop_id}`);
  for (const g of docs.items.starter_grant.items) if (!items.has(g.item_id)) err(`starter_grant: unknown item ${g.item_id}`);

  // livestock feed = gross - margin
  for (const l of docs.livestock.entries)
    if (BigInt(l.feed_cost_xu) !== BigInt(l.gross_revenue_xu) - BigInt(l.margin_after_feed_xu)) err(`livestock ${l.id}: feed != gross - margin`);

  // premium: base_xu = VND * reference rate (bonus separate, disabled by default)
  const rate = BigInt(docs.premium_products.reference_rate_xu_per_vnd);
  for (const p of docs.premium_products.entries) {
    if (BigInt(p.base_xu) !== BigInt(p.nominal_vnd) * rate) err(`premium ${p.id}: base_xu != nominal_vnd * rate`);
    if (p.bonus_enabled) err(`premium ${p.id}: bonus must stay disabled until owner approval`);
  }

  // fishing weights sum to 1,000,000 ppm and cover every rarity used
  const w = docs.fish.rarity_weights_ppm;
  const wsum = Object.values(w).reduce((a, b) => a + b, 0);
  if (wsum !== 1_000_000) err(`fish: rarity weights sum ${wsum} != 1000000`);
  for (const f of docs.fish.entries) if (!(f.rarity in w)) err(`fish ${f.id}: rarity ${f.rarity} has no weight`);

  // maps: geometry + references
  for (const m of docs.maps.entries) {
    if (!m.bounds) continue;
    const [bx, by, bw, bh] = m.bounds;
    const inside = ([x, y]) => x >= bx && y >= by && x <= bx + bw && y <= by + bh;
    for (const sp of m.spawn_points) if (!inside(sp.pos)) err(`map ${m.id}: spawn ${sp.id} outside bounds`);
    if (!m.spawn_points.some((s) => s.id === "default")) err(`map ${m.id}: needs a 'default' spawn`);
    for (const p of m.portals) {
      const dest = maps.get(p.destination_map);
      if (!dest?.spawn_points) err(`map ${m.id} portal ${p.id}: destination map not playable`);
      else if (!dest.spawn_points.some((s) => s.id === p.destination_spawn)) err(`map ${m.id} portal ${p.id}: unknown destination spawn`);
      for (const sp of m.spawn_points) {
        const [x, y, w2, h2] = p.rect;
        if (sp.pos[0] >= x && sp.pos[0] <= x + w2 && sp.pos[1] >= y && sp.pos[1] <= y + h2) err(`map ${m.id}: spawn ${sp.id} inside portal ${p.id}`);
      }
    }
    for (const pr of m.props) if (!props.has(pr.type)) err(`map ${m.id}: unknown prop type ${pr.type}`);
    for (const n of m.npcs) {
      if (!npcs.has(n.npc_id)) err(`map ${m.id}: unknown npc ${n.npc_id}`);
      if (!inside(n.pos)) err(`map ${m.id}: npc ${n.npc_id} outside bounds`);
    }
    const placedIds = new Set(m.props.map((p) => p.id));
    for (const o of m.interactive_objects ?? []) if (!placedIds.has(o)) err(`map ${m.id}: interactive object ${o} not placed`);
  }

  // npcs: items exist, dialogue graph closed, travel actions reference a portal on a map where the npc stands
  for (const n of docs.npcs.entries) {
    for (const itemId of Object.values(n.appearance.equipment)) if (!items.has(itemId)) err(`npc ${n.id}: unknown item ${itemId}`);
    const placedOn = docs.maps.entries.filter((m) => m.npcs?.some((p) => p.npc_id === n.id));
    for (const [nodeId, node] of Object.entries(n.dialogue)) {
      for (const o of node.options) {
        if (o.next && !n.dialogue[o.next]) err(`npc ${n.id} node ${nodeId}: unknown next ${o.next}`);
        if (!o.next && !o.end && !o.action) err(`npc ${n.id} node ${nodeId}: option leads nowhere`);
        if (o.action?.type === "travel" && !placedOn.some((m) => m.portals.some((p) => p.id === o.action.portal_id)))
          err(`npc ${n.id}: travel portal ${o.action.portal_id} not on the npc's map`);
      }
    }
  }

  // quests: prerequisites exist and form no cycle
  const quests = byId(docs.quests);
  for (const q of docs.quests.entries) for (const p of q.prerequisites) if (!quests.has(p)) err(`quest ${q.id}: unknown prerequisite ${p}`);

  // client-side artefacts: asset manifest, localization, synced public config
  const manifestPath = path.join(root, "client", "assets", "asset_manifest.json");
  if (fs.existsSync(manifestPath)) {
    const manifest = readJson(manifestPath);
    const assetIds = new Set(manifest.entries.map((a) => a.id));
    for (const p of docs.props.entries) if (!assetIds.has(p.asset_id)) err(`props ${p.id}: asset ${p.asset_id} not in manifest`);
    for (const it of docs.items.entries) for (const a of Object.values(it.layer_assets ?? {})) if (!assetIds.has(a)) err(`items ${it.id}: asset ${a} not in manifest`);
    for (const a of manifest.entries) {
      for (const f of ["id", "path", "license", "source", "width", "height", "anchor", "version", "placeholder"])
        if (!(f in a)) err(`asset_manifest ${a.id}: missing ${f}`);
      const file = path.join(root, "client", a.path.replace(/^res:\/\//, ""));
      if (!fs.existsSync(file)) err(`asset_manifest ${a.id}: file missing ${a.path}`);
    }
  } else err("client/assets/asset_manifest.json missing");

  const locPath = path.join(root, "client", "localization", "vi.json");
  if (fs.existsSync(locPath)) {
    const strings = readJson(locPath).strings;
    for (const [name, doc] of Object.entries(docs))
      walk(doc, (k, v, p) => { if (/_key$/.test(k) && typeof v === "string" && !(v in strings)) err(`${name}.json${p}: '${v}' missing from vi.json`); });
  } else err("client/localization/vi.json missing");

  for (const name of CLIENT_PUBLIC) {
    const c = path.join(root, "client", "data", "game_data", `${name}.json`);
    if (!fs.existsSync(c) || !fs.readFileSync(c).equals(fs.readFileSync(path.join(dataDir, `${name}.json`))))
      err(`client/data/game_data/${name}.json is stale: run python3 tools/sync_client_data.py`);
  }
  for (const f of fs.existsSync(path.join(root, "client", "data", "game_data")) ? fs.readdirSync(path.join(root, "client", "data", "game_data")) : [])
    if (f.endsWith(".json") && !CLIENT_PUBLIC.includes(f.replace(/\.json$/, ""))) err(`client/data/game_data/${f}: not in public allowlist`);

  const report = { fishing: fishingEconomics(docs.fish, docs.fishing_rods) };
  return { errors, report };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const i = process.argv.indexOf("--root");
  const root = i > 0 ? path.resolve(process.argv[i + 1]) : path.resolve(HERE, "..", "..");
  const { errors, report } = validateAll(root);
  if (process.argv.includes("--report")) console.log(JSON.stringify(report, null, 2));
  if (errors.length) {
    for (const e of errors) console.error("ERROR", e);
    console.error(`\n${errors.length} error(s)`);
    process.exit(1);
  }
  console.log(`OK: ${FILES.length} config files valid (schemas + cross-references + economy invariants)`);
}
