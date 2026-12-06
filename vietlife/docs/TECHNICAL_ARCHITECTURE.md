# VIETLIFE — Technical Architecture

## Stack (verified in the build environment, 2026-12-06)
| Component | Version | Notes |
|---|---|---|
| Godot | 4.3.stable.official.77dcf97d8 | GDScript, Compatibility renderer (GLES3) for broad Android support |
| Nakama | 3.25.0 (`heroiclabs/nakama:3.25.0`) | TypeScript runtime, typings `nakama-common` v1.35.0 |
| TypeScript | 5.6.3 | target ES5, `outFile` bundle (goja runtime) |
| PostgreSQL | 16.4-alpine | Nakama storage; future ledger tables (see DATABASE_SCHEMA.md) |
| Ajv | 8.20.0 | config validation (JSON Schema 2020-12) |
| Node.js | 22.x | tooling only |

All dependencies are pinned. No third-party Godot plugins are used.

## Client (Godot)

```
scenes/boot.tscn        splash; refuses to start with invalid config
scenes/game.tscn        GameRoot (built in code)
scripts/core/           GameConfig, Loc, EventBus, Session (autoloads); Money, SocialClass, InputSetup
scripts/character/      LayeredAvatar
scripts/world/          WorldMap (builder), WorldNpc, NavGrid, LocalWorldService
scripts/movement/       PlayerController
scripts/camera/         FollowCamera
scripts/ui/             Hud, VirtualJoystick, DialogueBox, Minimap
scripts/game/           GameRoot, boot
```

### Principles
- **Data-driven.** Maps, NPCs, props, items, dialogue and economy values come from JSON; UI never hard-codes
  economy values. `GameConfig` validates every file at startup (kind, schema_version, cross-references).
- **Presentation vs domain.** World mutations go through `LocalWorldService`, which performs the same checks
  the server will (proximity, existence, destination validity) and returns protocol error codes. Phase 2
  replaces it with a network service with the same shape.
- **Scenes are independent.** `WorldMap.build(map_id)` creates one map; transitions free the old map.
- **Y-sort by foot anchor.** All objects/NPCs/players live under `Entities` (y_sort_enabled); ground tiles and
  decals sit below at z −10.
- **Collision from config.** Static colliders = map collision rects + prop footprints + bound walls. The same
  rects (inflated by the player radius) build the A* navigation grid used for tap-to-move.
- **Deterministic tests.** Gameplay timers use a simulation clock (sum of physics steps), so headless
  `--fixed-fps 60` runs match real play.

### Input
- Virtual joystick tracks its own touch index (multi-touch safe) and consumes its events.
- Tap-to-move uses the (touch-emulated) left mouse button in `_unhandled_input`, so taps on UI never move the
  player; drags over 24 px are ignored (pinch/pan). Tapping an NPC walks to it and opens dialogue on arrival.
- Keyboard actions are registered at runtime (`InputSetup`).
- Camera: smooth follow, limits = map bounds, zoom 0.6–1.6 via buttons, wheel, pinch, magnify gesture.

### UI
- Vector UI (StyleBoxFlat, `_draw`) — no texture dependency.
- `Hud.apply_safe_area()` converts `DisplayServer.get_display_safe_area()` into margins on mobile;
  `--simulate-notch` tests it on desktop.
- Base font size and scale come from `client_config.json`. Default Godot font renders Vietnamese diacritics
  (verified by screenshot). A bundled font is a Phase 7 accessibility item.
- Landscape (`sensor_landscape`), stretch `canvas_items` + `expand`, 1280×720 design size.

## Server (Nakama)
- Phase 0 module registers only `vietlife_healthcheck` and `vietlife_protocol_info`. No gameplay RPCs exist.
- Planned modules (spec §8): auth, world, inventory, ledger, farming, fishing, jobs, social, moderation,
  housing, vehicles, business, market, payments, admin.
- Ledger atomicity: Nakama's `walletUpdate`/`storageWrite` cannot express a multi-table invariant with
  idempotency keys and unique external transaction IDs in one transaction. **Decision for Phase 3:** keep
  wallet, ledger, inventory and purchases in our own PostgreSQL tables (migrations in `server/migrations/`)
  accessed from the runtime via `nk.sqlExec/sqlQuery` within one transaction per RPC, **after** verifying
  that the goja `nk.sql*` API supports explicit transactions in 3.25.0. If it does not, a small transactional
  service (Go runtime module or sidecar) will own the ledger. Never write to Nakama internal tables.
- Room model (Phase 2): one authoritative match per map channel, 10–15 Hz tick, capacity from `maps.json`.

## Shared
- `shared/game_data/*.json`: authoritative config, `schema_version` 1, Xu as decimal strings.
- `shared/schemas/*.schema.json`: one schema per file + `common.schema.json`.
- `shared/protocol/`: error codes and RPC envelope schema.
- `tools/sync_client_data.py`: copies only allowlisted public files into `client/data/game_data`.

## Environments
- Local dev: `docker-compose.yml`, ports bound to 127.0.0.1, dev-only keys from `.env`.
- Production: not designed yet. Requires TLS/WSS, secrets manager, backups, monitoring (Phase 7).

## Android export
Configured preset: `client/export_presets.cfg` → **"Android Debug"** (arm64-v8a, Compatibility renderer,
INTERNET + ACCESS_NETWORK_STATE, placeholder package `com.example.vietlife.prototype` — change before any
store upload).

**Blocked in the build environment:** Android SDK download host is not reachable and Godot export templates
are not installed, so no APK was produced. Exact error:

```
No export template found at the expected path: .../export_templates/4.3.stable/android_debug.apk
A valid Android SDK path is required in Editor Settings.
```

On a developer machine:
1. Install Godot **4.3-stable** and its export templates (Editor → Manage Export Templates → Download).
2. Install JDK 17 and Android SDK (command-line tools, platform-tools, build-tools 34.0.0, platform 34).
3. Godot Editor Settings → Export → Android: set *Java SDK Path* and *Android SDK Path*. Godot generates the
   debug keystore automatically.
4. Export from the command line:

```bash
godot4 --headless --path client --export-debug "Android Debug" ../build/android/vietlife-debug.apk
```

```bash
adb install -r build/android/vietlife-debug.apk
```

iOS export requires macOS + Xcode + Apple signing; not attempted.
