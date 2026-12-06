// Nakama entry point. Phase 0 registers only health/protocol RPCs.
// Game RPCs (character, world, inventory, ledger, farm, fishing, jobs...) arrive in Phases 2-3 and
// must follow docs/NETWORK_PROTOCOL.md (idempotency keys, authoritative revisions, atomic ledger).

function InitModule(ctx: nkruntime.Context, logger: nkruntime.Logger, nk: nkruntime.Nakama, initializer: nkruntime.Initializer) {
  initializer.registerRpc("vietlife_healthcheck", rpcHealthcheck);
  initializer.registerRpc("vietlife_protocol_info", rpcProtocolInfo);
  logger.info("VIETLIFE module %s loaded (protocol v%d)", SERVER_MODULE_VERSION, PROTOCOL_VERSION);
}

// Reference InitModule so the TypeScript compiler keeps it; Nakama looks it up by name.
!InitModule && InitModule.bind(null);
