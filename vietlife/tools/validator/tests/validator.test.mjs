import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateAll } from "../validate_game_data.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "..");

// Values copied from VIETLIFE_MASTER_SPEC v4.0 §6.4 (rod table, "Expected net Xu/h, rounded").
const SPEC_ROD_NET_PER_HOUR = {
  can_tre: 1266175, pho_thong: 1512709, carbon: 1808550, chuyen_nghiep: 2170133, cao_cap: 2622113, huyen_thoai: 2989680,
};

function copyRepo() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "vietlife-validate-"));
  for (const sub of ["shared", "client/data", "client/localization", "client/assets"]) {
    fs.cpSync(path.join(ROOT, sub), path.join(dir, sub), { recursive: true });
  }
  return dir;
}

function mutate(dir, file, fn) {
  for (const p of [path.join(dir, "shared/game_data", file), path.join(dir, "client/data/game_data", file)]) {
    if (!fs.existsSync(p)) continue;
    const doc = JSON.parse(fs.readFileSync(p, "utf8"));
    fn(doc);
    fs.writeFileSync(p, JSON.stringify(doc, null, 2) + "\n");
  }
}

test("repository config is valid", () => {
  const { errors } = validateAll(ROOT);
  assert.deepEqual(errors, []);
});

test("fishing expected value matches master spec", () => {
  const { report } = validateAll(ROOT);
  assert.equal(report.fishing.expectedGross.toFixed(2), "80316.67");
  for (const rod of report.fishing.rods) assert.equal(rod.net_per_hour_cast_only, SPEC_ROD_NET_PER_HOUR[rod.id], rod.id);
  // spec: bamboo with 150 s total cycle ~1.01M/hour
  assert.equal(Math.round(report.fishing.rods[0].net_per_hour_with_recovery / 10000) / 100, 1.01);
});

test("rejects Xu above int64", () => {
  const dir = copyRepo();
  mutate(dir, "vehicles.json", (d) => { d.entries[0].price_xu = "9223372036854775808"; });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("exceeds int64")));
});

test("rejects Xu as JSON number", () => {
  const dir = copyRepo();
  mutate(dir, "crops.json", (d) => { d.entries[0].seed_price_xu = 5000; });
  assert.ok(validateAll(dir).errors.length > 0);
});

test("rejects duplicate ids", () => {
  const dir = copyRepo();
  mutate(dir, "fish.json", (d) => { d.entries.push({ ...d.entries[0] }); });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("duplicate id")));
});

test("rejects broken portal destination", () => {
  const dir = copyRepo();
  mutate(dir, "maps.json", (d) => { d.entries[0].portals[0].destination_spawn = "nowhere"; });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("unknown destination spawn")));
});

test("rejects non-ascending social classes", () => {
  const dir = copyRepo();
  mutate(dir, "social_classes.json", (d) => { d.entries[2].min_net_worth_xu = "1"; });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("not ascending")));
});

test("rejects enabling unapproved premium bonus", () => {
  const dir = copyRepo();
  mutate(dir, "premium_products.json", (d) => { d.entries[3].bonus_enabled = true; });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("bonus must stay disabled")));
});

test("rejects missing localization key", () => {
  const dir = copyRepo();
  mutate(dir, "npcs.json", (d) => { d.entries[0].name_key = "npc.nobody.name"; });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("missing from vi.json")));
});

test("detects stale client copy", () => {
  const dir = copyRepo();
  const p = path.join(dir, "shared/game_data/crops.json");
  const doc = JSON.parse(fs.readFileSync(p, "utf8"));
  doc.entries[0].grow_seconds = 301;
  fs.writeFileSync(p, JSON.stringify(doc, null, 2) + "\n");
  assert.ok(validateAll(dir).errors.some((e) => e.includes("stale")));
});

test("rejects rarity weights not summing to 100%", () => {
  const dir = copyRepo();
  mutate(dir, "fish.json", (d) => { d.rarity_weights_ppm.COMMON = 600000; });
  assert.ok(validateAll(dir).errors.some((e) => e.includes("weights sum")));
});
