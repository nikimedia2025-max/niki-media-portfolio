# VIETLIFE — Development Roadmap

MVP = Phases 0–3 (spec §10). Status as of 2026-12-06.

| Phase | Scope | Status |
|---|---|---|
| 0 | Repo, env verification, architecture, docs, dev Docker backend, config schemas | **Done** |
| 1 | Offline playable prototype: 2 maps, avatar, 4-dir movement, camera, joystick/tap, collision, portals, NPC, HUD, Android preset | **Done** (APK not built: SDK/templates unavailable here) |
| 2 | Accounts, character creation, Nakama rooms, 2-player presence/movement, chat, emotes, friends, reconnect | Not started |
| 3 | Ledger, inventory/equipment, NPC shops, delivery job, farm, fishing, skills/quests persistence, class display | Not started |
| 4 | Housing, wardrobe, furniture, vehicles, wealth display | Not started |
| 5 | Mock/sandbox billing, premium store, VIP, admin, moderation, privacy/deletion, purchase history | Not started |
| 6 | Livestock, market/business, more jobs/maps, economy simulation, art production | Not started |
| 7 | Device/perf/load/security testing, accessibility, signed builds, store/legal readiness | Not started |

## Next milestone: Phase 2 plan
1. **Verify first:** Nakama 3.25.0 JS runtime APIs needed (authoritative match handler, `nk.sql*`
   transactions, storage). Record results in PROJECT_STATUS before writing gameplay code.
2. Godot networking: choose and pin a Nakama Godot client (official `heroiclabs/nakama-godot`, matching
   Godot 4.3). Review the source before adding; it is a third-party dependency requiring approval.
3. Auth: device/guest auth + email link; session refresh; display-name validation (Vietnamese-aware
   normalisation, duplicate policy, profanity list).
4. Character create/get with server-owned UUID; appearance validated against `items.json`.
5. Authoritative map match per channel: input+seq → server movement with the same collision rects as the
   client (`maps.json` + `props.json` footprints), snapshot at 10–15 Hz, interpolation + reconciliation.
6. Portal transition RPC replacing `LocalWorldService.request_portal` (identical validation).
7. Area chat (rate limited), emote wheel, friends, block/mute/report, reconnect with last safe position.
8. Tests: two headless clients in the same room, speed/teleport rejection, block enforcement, reconnect.

## Risks
- Godot ↔ Nakama client compatibility for 4.3 (verify before committing).
- Ledger transactions inside the JS runtime (fallback: Go module or sidecar service).
- Art production pipeline and budget (no final art exists).
- Economy inflation from offline farming and business compounding (simulate before Phase 3 values lock).
- Legal: Vietnamese game licensing and virtual-currency rules, age ratings — not reviewed.
