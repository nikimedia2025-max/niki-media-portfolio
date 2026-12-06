# VIETLIFE — Test Plan

## How to run (all from `vietlife/`)

| Check | Command | Needs |
|---|---|---|
| Everything | `GODOT=<godot 4.3> tools/check_all.sh --with-backend` | all below |
| Client config sync | `python3 tools/sync_client_data.py --check` | Python 3 |
| Config validation | `node tools/validator/validate_game_data.mjs [--report]` | Node ≥ 20 (`npm ci` in tools/validator) |
| Validator tests | `cd tools/validator && npm test` | Node |
| Server build + tests | `cd server && npm ci && npm test` | Node |
| Godot import | `godot --headless --path client --import` | Godot 4.3 |
| Godot tests | `godot --headless --path client --fixed-fps 60 res://tests/run_tests.tscn` | Godot 4.3 |
| Backend smoke | `tools/backend_smoke.sh` | Docker |
| Screenshots (visual, not a test) | `xvfb-run godot --path client --rendering-driver opengl3 --fixed-fps 60 res://tests/capture_screens.tscn -- --out=/abs/dir [--simulate-notch]` | GPU or Xvfb + Mesa |

`--fixed-fps 60` makes physics deterministic and lets integration tests run faster than real time.

## Implemented coverage (Phase 0–1)

### Godot (`client/tests`, 29 tests)
- **Money** — parse valid/invalid strings, int64 overflow, checked add/sub (no negative balance),
  exact formatting `5.000.000`, short formatting `1,5M` with truncation (never rounds up), int64 min.
- **Social class** — table equals spec, every boundary at threshold and threshold − 1, negative/int64 max,
  bad tables rejected; XP curve.
- **Config** — GameConfig valid; every `*_key` in maps/NPCs/items localized; Vietnamese diacritics survive;
  every asset flagged placeholder, file exists, manifest fields present; every spawn walkable and outside
  portals; every NPC reachable.
- **Avatar** — layer order front/back with per-direction override, dye tint applied, sheet row/column,
  hat hides front hair.
- **World service** — portal proximity/unknown/cross-map rejection; NPC range; NPC travel only when offered.
- **Navigation** — path exists, all waypoints walkable, water target snaps to shore, house footprint solid.
- **Integration (real scene + physics)** — boot state & HUD text, walk speed ≈ 120 u/s and animation state,
  house collision, map bounds, portal round trip (rural → city → rural, old map freed), NPC dialogue locks
  movement/hides controls and bus ticket travels, tap-to-move reaches target, tap NPC opens dialogue,
  joystick cancels path, camera limits and zoom clamps, safe-area margins.

### Validator (`tools/validator/tests`, 11 tests)
Repo valid; fishing EV and all six rod rows equal the spec; mutation tests for int64 overflow, numeric Xu,
duplicate ids, broken portal, non-ascending classes, enabled premium bonus, missing localization, stale
client copy, rarity weights.

### Server (`server/tests`, 4 tests + smoke)
Only phase-0 RPCs registered; healthcheck shape; protocol_info payload validation; error codes identical to
`shared/protocol/error_codes.json`. Smoke test runs the module in real Nakama 3.25.0 + Postgres 16.4.

## Not yet covered (by design, later phases)
Accounts/auth, multiplayer (two sessions, load), wallet/item atomicity and concurrency, idempotency
conflicts, restart persistence, admin authorization, billing sandbox (duplicate/pending/refund/restore),
economy simulation, on-device tests (touch, safe area on real notches, performance), accessibility audit.

## Manual checklist for a device build
- [ ] Joystick + second finger tapping a button at the same time.
- [ ] Tap-to-move vs pinch zoom do not interfere.
- [ ] Safe area on a notched phone (left/right landscape).
- [ ] Vietnamese text legible at the smallest supported size.
- [ ] 60 FPS on mid device, ≥ 30 FPS on agreed low-end device.
