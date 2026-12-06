# VIETLIFE — Database Schema (design, not yet migrated)

**Status:** design only. Phase 0 creates no tables of its own; Nakama runs its own migrations on start.
Tables below are planned for Phase 2–3 and will be added as numbered SQL migrations in `server/migrations/`
once the transactional approach in `TECHNICAL_ARCHITECTURE.md` is verified.

## Conventions
- UUID primary keys, `timestamptz` in UTC, `revision BIGINT` for optimistic concurrency.
- Money: `BIGINT` with `CHECK (amount >= 0)`; deltas `BIGINT`; amounts serialized to clients as decimal strings.
- Every economic mutation: single DB transaction, idempotency key unique per player, ledger row written in
  the same transaction as the balance change.
- Never modify Nakama internal tables. Our tables reference `users.id` logically (no FK into Nakama schema
  unless verified safe across Nakama upgrades).

## Core tables (Phase 2–3)

```sql
characters (character_id uuid PK, account_id uuid UNIQUE, display_name text UNIQUE (normalised),
            appearance jsonb, level int, xp bigint, reputation bigint, map_id text, pos_x int, pos_y int,
            last_safe_map text, last_safe_spawn text, created_at, updated_at, revision bigint)

wallets (player_id uuid PK, currency text CHECK (currency = 'XU'),
         amount bigint NOT NULL CHECK (amount >= 0 AND amount <= 9223372036854775807),
         purchased_amount_issued bigint, gameplay_amount_issued bigint, revision bigint)

wallet_ledger (tx_id uuid PK, player_id uuid, signed_delta bigint, balance_after bigint CHECK (>= 0),
               reason text, source_type text, reference_id text, idempotency_key text,
               created_at timestamptz,
               UNIQUE (player_id, idempotency_key))

idempotency (player_id uuid, idempotency_key text, request_hash text, response jsonb, created_at,
             PRIMARY KEY (player_id, idempotency_key))   -- same key + different hash => CONFLICT

item_definitions  -- loaded from shared/game_data/items.json at startup (not a DB table in MVP)

inventory (owner_id uuid, stack_key text, item_id text, instance_id uuid NULL, quantity int CHECK (> 0),
           bound boolean, revision bigint, PRIMARY KEY (owner_id, stack_key))

equipment (owner_id uuid, slot text, item_id text, dye text, PRIMARY KEY (owner_id, slot))

farm_plots (farm_id uuid, owner_id uuid, slot_index int, crop_id text NULL, planted_at, ready_at,
            status text CHECK (status IN ('EMPTY','GROWING','READY')), revision bigint,
            UNIQUE (farm_id, slot_index))

fishing_casts (cast_id uuid PK, owner_id uuid, spot_id text, rod_id text, bait_id text, started_at,
               earliest_resolution_at, state text, result_reference text,
               -- one active cast per player:
               EXCLUDE/partial unique index ON (owner_id) WHERE state = 'ACTIVE')

player_skills (player_id uuid, skill_id text, level int, points bigint, PRIMARY KEY (player_id, skill_id))
player_quests (player_id uuid, quest_id text, progress jsonb, state text, claimed_at, PRIMARY KEY (...))
friendships, blocks, chat_reports, audit_logs (append-only)
```

## Later tables (Phase 4–6)
properties, furniture, vehicles, businesses, business_ledger, market_listings (escrow), purchases
(`UNIQUE (provider, external_transaction_id)`), subscriptions, achievements.

## Net worth (spec §6.1)
`spendable Xu + server-appraised eligible property/vehicles (resale_appraisal_bp of catalog price)
 + verified non-double-counted business equity − liabilities (none in MVP)`. Starter non-transferable grants
and cosmetics are excluded. Computed server-side; cached with revision; recalculated on asset changes.

## Backups
Point-in-time recovery and a documented restore drill are required before launch (Phase 7).
