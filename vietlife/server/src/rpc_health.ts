// Phase 0 RPCs: liveness + protocol negotiation. No game state, no economy.

var rpcHealthcheck: nkruntime.RpcFunction = function (
  ctx: nkruntime.Context, logger: nkruntime.Logger, nk: nkruntime.Nakama, payload: string
): string {
  return okResponse({
    status: "ok",
    server_time_utc: new Date().toISOString(),
    module_version: SERVER_MODULE_VERSION,
  });
};

var rpcProtocolInfo: nkruntime.RpcFunction = function (
  ctx: nkruntime.Context, logger: nkruntime.Logger, nk: nkruntime.Nakama, payload: string
): string {
  var req: any = {};
  if (payload) {
    try {
      req = JSON.parse(payload);
    } catch (e) {
      return errorResponse(ErrorCode.INVALID_ARGUMENT);
    }
  }
  if (req === null || typeof req !== "object") {
    return errorResponse(ErrorCode.INVALID_ARGUMENT);
  }
  var clientVersion = req.protocol_version;
  var compatible = clientVersion === undefined || clientVersion === PROTOCOL_VERSION;
  return okResponse({
    protocol_version: PROTOCOL_VERSION,
    compatible: compatible,
    error_codes: Object.keys(ErrorCode),
  });
};
