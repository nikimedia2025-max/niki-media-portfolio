# server/migrations

Numbered SQL migrations for VIETLIFE-owned tables (ledger, inventory, farm, fishing, ...).
**Empty in Phase 0** — Nakama applies its own schema via `nakama migrate up` (see docker-compose.yml).
Design: `docs/DATABASE_SCHEMA.md`. Never modify Nakama's internal tables.
