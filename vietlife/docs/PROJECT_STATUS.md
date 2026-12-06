# VIETLIFE — Project Status

**Milestone:** Phase 0 + Phase 1 complete (offline prototype). Date: 2026-12-06.
**Next milestone:** Phase 2 (accounts, Nakama rooms, two-player presence, chat). Plan: `DEVELOPMENT_ROADMAP.md`.

## Tóm tắt (VI)
- Đã xong: cấu trúc dự án, tài liệu, dữ liệu cấu hình theo spec v4 kèm schema và bộ kiểm tra, backend
  Nakama + PostgreSQL chạy bằng Docker, bản chơi thử ngoại tuyến với 2 bản đồ, nhân vật 4 hướng, joystick,
  chạm để đi, va chạm, cổng chuyển bản đồ, NPC có hội thoại, HUD và minimap.
- Chưa có: chơi mạng, tài khoản, kinh tế, thanh toán, đồ họa chính thức, file APK Android
  (máy build không có Android SDK).

## Completed
| Area | What exists | Evidence |
|---|---|---|
| Repo & docs | Structure from spec §8; all §11 docs; master spec copied unchanged (sha256 `7dc1161d…c3e3`) | this folder |
| Config | 18 `shared/game_data` files transcribed from spec V4; Xu as strings; 19 JSON Schemas; validator with cross-file + economy invariants | validator PASS |
| Client data pipeline | Public allowlist sync to `client/data/game_data`; startup validation; boot screen refuses bad config | tests |
| Placeholder art | 41 generated, flagged assets: 15 layered avatar sheets (4 dirs, idle 4 + walk 8), 19 props, 7 ground tiles | manifest + tests |
| Maps | `rural_village` (houses, 6 farm plots, rice paddy, pond + dock, tea stall, market, bus stop) and `city_center` (roads, fashion shop, café, apartments, job centre, park, fountain) | screenshots |
| Avatar | Data-driven `LayeredAvatar`: slot order, per-direction occlusion override, dye/skin tint, hidden slots, 4-direction idle/walk at fixed fps | tests |
| Movement | `CharacterBody2D`, 120 u/s from `vehicles.json`, joystick (multi-touch), keyboard, tap-to-move with A*, Y-sort by foot | tests |
| Camera | Smooth follow, bound limits, zoom buttons/wheel/pinch, clamped 0.6–1.6 | tests |
| Collision | Prop footprints + map rects + bound walls; same rects drive navigation | tests |
| Portals | Edge portals both ways with re-entry protection; bus-ticket NPC travel validated by NPC range and offered action | tests |
| NPCs | 8 NPCs with localized dialogue trees; contextual action button; tap NPC to walk + talk | tests, screenshot |
| HUD | Portrait, name, level, Xu short/exact, reputation, class, map name, minimap, zoom, placeholder watermark, safe-area margins, toasts, fade transitions | screenshots |
| Backend | Docker Compose Nakama 3.25.0 + Postgres 16.4 (localhost only); TS module with healthcheck + protocol RPCs | smoke PASS |
| Android | `export_presets.cfg` "Android Debug" (arm64, GLES3) | export blocked (see Limitations) |
| Web build | Preset "Web" (no threads, custom Vietnamese shell `client/web/shell.html`), `tools/build_web.sh`; engine gzipped + base64 so every file is a web type under 32 MiB. Published as a private claude.ai artifact for playtesting | loads, renders and moves with keyboard in local headless Chromium |

## Partial
- **Wallet / XP / reputation shown in HUD** are a local display-only profile (`client_config.json`), not an
  economy. They never change in Phase 1.
- **Quests, crops, fishing, jobs, housing, vehicles, VIP, premium, livestock, business**: config + validation
  only, no gameplay.
- **Safe area**: implemented and tested with simulated insets; not tested on a real notched device.

## Not started
Accounts/auth, multiplayer, chat, friends, inventory, shops, ledger, farming/fishing/job gameplay, housing,
vehicles, payments (none, not even mock), admin/moderation, economy simulator, audio, final art, iOS.

## Commands run and actual results (2026-12-06, build container)

```
$ GODOT=…/Godot_v4.3-stable_linux.x86_64 tools/check_all.sh --with-backend
=== client public config in sync with shared/game_data
client game_data in sync (14 files)                                   --> PASS
=== config schemas + cross-file + economy invariants
OK: 18 config files valid (schemas + cross-references + economy invariants)   --> PASS
=== validator unit tests            # pass 11  # fail 0                --> PASS
=== server module build + unit tests  # pass 4  # fail 0               --> PASS
=== godot import (4.3.stable.official.77dcf97d8)                       --> PASS
=== godot unit + integration tests (headless, fixed 60 fps)
RESULT: 29 tests, 678 checks, 0 failures                               --> PASS
=== backend smoke (docker compose)
healthcheck: {"ok":true,"protocol_version":1,"data":{"status":"ok",...,"module_version":"0.1.0-phase0"}}
BACKEND SMOKE: PASS                                                    --> PASS
ALL CHECKS PASSED
```

Visual check: `tests/capture_screens.tscn` under Xvfb + Mesa llvmpipe (OpenGL 4.5) produced
`docs/screenshots/*.jpg` (with `--simulate-notch`).

Android export attempt:
```
$ godot --headless --path client --export-debug "Android Debug" ../build/android/vietlife-debug.apk
ERROR: Cannot export project with preset "Android Debug" due to configuration errors:
No export template found at the expected path: /root/.local/share/godot/export_templates/4.3.stable/android_debug.apk
A valid Android SDK path is required in Editor Settings.
```

## Bugs found and fixed during the milestone
- Portal lock: arriving and then entering a portal within the 0.6 s cooldown blocked that portal until the
  player stepped out. Now: cooldown is time-only; the "must step out first" rule applies only when spawning
  inside a portal. Covered by `test_portal_round_trip`.
- Dialogue panel overlapped the action buttons; controls are now hidden while dialogue is open (tested).
- Ajv 8.17.1 had advisory GHSA-2g4f-4pwh-qvx6; pinned 8.20.0 (`npm audit`: 0 vulnerabilities).

## Limitations / blockers
1. **No APK**: Android SDK host (dl.google.com) is blocked in the build environment and Godot export templates
   are not installed. Instructions: `TECHNICAL_ARCHITECTURE.md#android-export`.
2. **No on-device testing**: touch, performance and safe areas verified only on desktop/headless.
3. **Placeholder art only.** Final HD art must be commissioned/approved.
4. **No audio.** Ambient sound ids in `maps.json` are placeholders.
5. Godot was run from a downloaded official 4.3-stable binary (not installed system-wide).
6. Package name `com.example.vietlife.prototype` is a placeholder.
7. Web build: not yet confirmed inside the claude.ai artifact viewer from this container (the viewer check
   could not run here); first load downloads ~12 MB and decodes it in the browser.

## Changed files (this milestone)
Everything under `vietlife/` is new: `client/` (project, scenes, scripts, data, localization, assets, tests,
export preset), `server/` (TS module, tests, tsconfig, lockfile), `shared/` (game_data, schemas, protocol),
`tools/` (placeholder art generator, sync, validator, check_all, backend_smoke), `docs/`, `docker-compose.yml`,
`.env.example`, `README.md`, `CLAUDE.md`.

## Decisions needing owner approval
See `GAME_DESIGN_DOCUMENT.md#open-design-decisions-need-owner-approval` and `ECONOMY_BALANCE.md`
(fishing recovery payback, durian ceiling, tutorial rewards, clothing prices, bus fare, VIP price).
