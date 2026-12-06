# VIETLIFE — Game Design Document (working copy)

Derived from `VIETLIFE_MASTER_SPEC.md` v4.0 (authoritative). This document records how the spec is being
realised, which values are configured where, and what is still undecided. It does not override the spec.

## Pillars
1. **Social first.** Public spaces never require wealth, VIP or class. Meeting people is the core activity.
2. **Livelihood, not combat.** Farm, fish, work, trade, decorate, dress up.
3. **Miniature Vietnam.** Countryside (nhà cấp 4, ruộng lúa, ao, chợ quê, quán nước) and city (phố, công viên,
   shop thời trang, quán cà phê). Seasonal events: Tết, Trung thu, chợ hoa, mùa nước nổi.
4. **Fair F2P.** Payment buys capital, never skill, reputation or exclusive access to social play.
   No paid randomness, no cash-out, no pressure timers.
5. **Short sessions, no punishment for breaks.** Crops grow offline; nothing decays or is lost while away.

## Core loop
log in → meet/explore → work/produce → earn/spend/save → improve skills/assets → socialise.
Secondary: wardrobe, housing decoration, collections, events, trading, business.

## Systems and where their data lives

| System | Release | Config | Implemented |
|---|---|---|---|
| World / maps / portals | MVP | `maps.json`, `props.json` | Phase 1 (offline) |
| NPC dialogue | MVP | `npcs.json` + `vi.json` | Phase 1 (offline) |
| Avatar layers / appearance | MVP | `items.json`, `client/data/avatar_layers.json`, asset manifest | Phase 1 (placeholder art) |
| Economic classes | MVP | `social_classes.json` | display lookup only |
| Starter grant | MVP | `items.json → starter_grant` | config only (Phase 3) |
| Farming | MVP | `crops.json`, `farm_levels.json` | config only (Phase 3) |
| Fishing | MVP | `fish.json`, `fishing_rods.json` | config only (Phase 3) |
| Delivery job | MVP | `professions.json` | config only (Phase 3) |
| Quests (tutorial) | MVP | `quests.json` | config only |
| Housing, vehicles | Phase 4 | `properties.json`, `vehicles.json` | config only |
| VIP, premium Xu | Phase 5 | `vip.json`, `premium_products.json` | config only, payments disabled |
| Livestock, business, market | Phase 6 | `livestock.json`, `businesses.json` | config only |
| Currency sinks | MVP/later | `currency_sinks.json` | config only |

"Config only" means values are transcribed and validated, with no gameplay yet.

## Phase 1 player experience (what exists today)
- Boot/splash → spawn in **Làng quê** at the crossroads.
- Move with joystick, keyboard or tap-to-move (A* on a 32-unit grid built from collision footprints).
- Talk to Bác Ba (farm), Cô Hai (quán nước), Chú Tư (hồ câu) and Anh Nam (bán vé xe buýt).
- Walk east off the road or ask Anh Nam to travel to **Trung tâm thành phố**. In the city: Chị Lan (shop
  thời trang), Minh (quán cà phê), Anh Hùng (trung tâm việc làm), and Anh Nam again to go back.
- HUD: portrait, name, level, Xu (tap for exact value), reputation, class, map name, minimap, zoom.
  Inventory, chat, emote and menu buttons say which phase adds them.
- Dialogue that mentions future systems (farm, fishing, shop, delivery) says so honestly.

## Tutorial (configured in `quests.json`)
movement → talk to NPC → plant → harvest → fish → sell → wardrobe → visit city → chat.
Rewards are `0` placeholders pending owner decision. One-time, no streaks, no paid steps.

## Character
- One character per account (MVP). Level curve `100 + 50 × (level − 1)`, cap 50 (`Session.xp_to_next`).
- Skills are separate from level; reputation is earned, never sold.
- Proportions 3.5–4 heads (placeholder rig uses ~3.6).

## Open design decisions (need owner approval)
- Final name (VIETLIFE is a codename), landscape-only orientation.
- Tutorial rewards, NPC clothing prices (`price_xu: null` in `items.json`).
- VIP pricing; premium bonus percentages (disabled).
- Fishing 30 s recovery rule and its effect on high-tier rods (see `ECONOMY_BALANCE.md`).
- Durian / 60-plot offline income ceiling (see `ECONOMY_BALANCE.md`).
- Bus fare in MVP (currently free in the prototype dialogue).
