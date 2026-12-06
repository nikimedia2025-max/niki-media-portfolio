// Unit tests for the compiled Nakama module, executed in a Node vm sandbox with a fake initializer.
// The live-server check is tools/backend_smoke.sh (requires Docker).
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const code = fs.readFileSync(path.join(ROOT, "server", "build", "index.js"), "utf8");

function load() {
  const sandbox = {};
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  const rpcs = {};
  const logs = [];
  const initializer = { registerRpc: (id, fn) => { rpcs[id] = fn; } };
  const logger = { info: (...a) => logs.push(a), warn() {}, error() {}, debug() {} };
  sandbox.InitModule({}, logger, {}, initializer);
  return { sandbox, rpcs, logs, logger };
}

test("registers only phase 0 RPCs", () => {
  const { rpcs } = load();
  assert.deepEqual(Object.keys(rpcs).sort(), ["vietlife_healthcheck", "vietlife_protocol_info"]);
});

test("healthcheck shape", () => {
  const { rpcs, logger } = load();
  const res = JSON.parse(rpcs.vietlife_healthcheck({}, logger, {}, ""));
  assert.equal(res.ok, true);
  assert.equal(res.protocol_version, 1);
  assert.equal(res.data.status, "ok");
  assert.match(res.data.server_time_utc, /^\d{4}-\d{2}-\d{2}T.*Z$/);
});

test("protocol_info validates payload", () => {
  const { rpcs, logger } = load();
  assert.equal(JSON.parse(rpcs.vietlife_protocol_info({}, logger, {}, "{bad")).error, "INVALID_ARGUMENT");
  assert.equal(JSON.parse(rpcs.vietlife_protocol_info({}, logger, {}, "null")).error, "INVALID_ARGUMENT");
  assert.equal(JSON.parse(rpcs.vietlife_protocol_info({}, logger, {}, '{"protocol_version":2}')).data.compatible, false);
  assert.equal(JSON.parse(rpcs.vietlife_protocol_info({}, logger, {}, '{"protocol_version":1}')).data.compatible, true);
});

test("error codes match shared/protocol/error_codes.json", () => {
  const { sandbox } = load();
  const shared = JSON.parse(fs.readFileSync(path.join(ROOT, "shared", "protocol", "error_codes.json"), "utf8"));
  assert.deepEqual(Object.keys(vm.runInContext("ErrorCode", sandbox)).sort(), Object.keys(shared.codes).sort());
});
