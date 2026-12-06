// VIETLIFE protocol constants. Must match shared/protocol/error_codes.json (checked by tests).
// Compiled with outFile (no module system) for the Nakama JS runtime (goja, ES5 target).

var PROTOCOL_VERSION = 1;
var SERVER_MODULE_VERSION = "0.1.0-phase0";

var ErrorCode = {
  INVALID_ARGUMENT: "INVALID_ARGUMENT",
  UNAUTHENTICATED: "UNAUTHENTICATED",
  FORBIDDEN: "FORBIDDEN",
  NOT_FOUND: "NOT_FOUND",
  INSUFFICIENT_FUNDS: "INSUFFICIENT_FUNDS",
  INVENTORY_FULL: "INVENTORY_FULL",
  COOLDOWN: "COOLDOWN",
  NOT_READY: "NOT_READY",
  CONFLICT: "CONFLICT",
  RATE_LIMITED: "RATE_LIMITED",
  INTERNAL: "INTERNAL",
};

function okResponse(data: { [key: string]: any }): string {
  return JSON.stringify({ ok: true, protocol_version: PROTOCOL_VERSION, data: data });
}

function errorResponse(code: string): string {
  return JSON.stringify({ ok: false, protocol_version: PROTOCOL_VERSION, error: code });
}
