# VIETLIFE — Network Protocol (v1)

**Implemented today:** two Phase 0 RPCs. Everything else is the contract Phase 2+ must follow.

## Implemented RPCs (Nakama, `server/src`)

| RPC id | Auth | Request | Response `data` |
|---|---|---|---|
| `vietlife_healthcheck` | session or `http_key` | ignored | `{status:"ok", server_time_utc, module_version}` |
| `vietlife_protocol_info` | session or `http_key` | `{protocol_version?}` | `{protocol_version, compatible, error_codes[]}` |

Example (dev only):

```bash
curl -s -X POST "http://127.0.0.1:7350/v2/rpc/vietlife_healthcheck?http_key=dev_only_http_key&unwrap" -d '{}'
```

## Envelopes (`shared/protocol/rpc_envelope.schema.json`)
- Query: `{protocol_version: 1, payload}`.
- Mutation: `{protocol_version: 1, request_id: uuid, idempotency_key, payload}`.
- Response: `{ok, protocol_version, error?, revision?, result_reference?, data?}`.

## Error codes (`shared/protocol/error_codes.json`)
INVALID_ARGUMENT, UNAUTHENTICATED, FORBIDDEN, NOT_FOUND, INSUFFICIENT_FUNDS, INVENTORY_FULL, COOLDOWN,
NOT_READY, CONFLICT, RATE_LIMITED, INTERNAL. Client and server use exactly these strings (tested).

## Mutation rules
1. Authenticate, then validate actor ownership for every referenced object.
2. Same idempotency key + same request → return the stored result. Same key + different request → CONFLICT.
3. Commit wallet, items and ledger atomically; return the authoritative state and revision.
4. Never accept a price, reward, timestamp or position from the client as truth. UTC server time only.
5. Persist economic events before acknowledging.

## Planned RPCs (spec §8.3)
character.create/get/update_appearance · world.join/transition · inventory.list/equip/unequip ·
shop.list/buy/sell · wallet.get/history · farm.get/plant/harvest/upgrade · fishing.start/resolve/cancel ·
job.start/complete · quest.list/claim · social.friend_request/accept/block/report ·
housing.buy/place_furniture/visit · vehicle.buy/equip · payment.products/verify · admin.*

The Phase 1 client already routes world actions through `LocalWorldService.request_portal`,
`request_npc_interact` and `request_npc_travel`, whose checks mirror `world.transition` and NPC interaction.

## Realtime room protocol (Phase 2 draft)
- One authoritative Nakama match per map channel; capacity from `maps.json.room_capacity` (target 30–50).
- Tick 10–15 Hz. Client → server: `{seq, dir_x, dir_y, run, action?}` at ≤ 15 Hz, payload ≤ 256 B.
  The client never sends authoritative positions.
- Server → client snapshot/delta: `{room_id, tick, players:[{id, x, y, dir, anim, outfit_rev}]}`;
  client interpolates others and reconciles self against `last_processed_seq`.
- Server validates speed (walk 120 u/s; vehicle speeds from `vehicles.json`), collisions (same rects as
  client), bounds, portal distance (`max_use_distance`), cooldowns. Stale or out-of-order inputs dropped.
- Chat is a separate channel, rate limited, subject to block/mute.
- Disconnect: release presence and timed-activity locks; reconnect restores last valid position.
- Positions saved periodically and on valid transition/disconnect, never every tick.
