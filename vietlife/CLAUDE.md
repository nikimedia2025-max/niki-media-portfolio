# CLAUDE.md — persistent rules for VIETLIFE

Source of truth: `docs/VIETLIFE_MASTER_SPEC.md`. Never edit it without explicit owner approval.

## Always
- Read `docs/PROJECT_STATUS.md` first; update it at every milestone with completed / partial / not-started,
  changed files, exact commands and real output, limitations, next milestone.
- Small reviewable changes. Preserve existing work. Inspect before modifying.
- Run `GODOT=<godot 4.3> tools/check_all.sh` before claiming anything works. Never fake test results, never
  silently mock real functionality, record skipped checks with the reason.
- Player-facing text is Vietnamese via keys in `client/localization/vi.json`; identifiers are English.
- Config lives in `shared/game_data`; after edits run `python3 tools/sync_client_data.py` and the validator.
  Only public files may be synced to the client (allowlist in `tools/sync_client_data.py`).

## Money / economy
- Xu are integers only: decimal strings in JSON, `int` (int64) in Godot, BigInt/BIGINT on the server.
  No floats, no unsafe JS Number arithmetic, reject overflow and negative balances (`Money.checked_*`).
- Never grant money or items from client-supplied values. Server authoritative; UTC server time.
- Every mutation RPC: request_id + idempotency_key, atomic commit, returns revision. Error codes only from
  `shared/protocol/error_codes.json`.
- No randomized paid rewards, no cash-out, no pressure timers, no income multipliers for paying users.
- Premium bonuses stay disabled until owner approval (validator enforces).

## Art
- HD smooth 2D cartoon, 3/4 top-down. Not pixel art, not chibi, not 3D. Never copy Avatar Teamobi assets.
- Placeholder art must stay flagged `placeholder: true` in `client/assets/asset_manifest.json` and labelled
  in-game. Do not claim final art exists.

## Safety
- No credentials in the repo (`.env` is ignored). No production deploys, no real payments, no untrusted
  plugins without explicit approval.

## Layout
- Client modules: `client/scripts/{core,character,world,movement,camera,ui,game}`; tests in `client/tests`.
- World mutations from UI go through a service interface (`LocalWorldService` now, network service in Phase 2).
