# VIETLIFE — MASTER GAME DESIGN & TECHNICAL SPECIFICATION

Version 4.0 | 06/12/2026 | Working codename: VIETLIFE

This is the consolidated source of truth for Claude Code. It supersedes all earlier prompts and economy tables. Vietnamese is the default player-facing language; English is used for code identifiers. All balance values are prototype configuration, not validated production economics. Do not claim that untested systems are complete.

## 1. Product vision

Build an original native mobile social MMORPG and life/economic simulation inspired by the social experience of classic Avatar Teamobi, set in a miniature Vietnam. Players inhabit a persistent shared world, meet friends, work, farm, fish, dress up, buy homes and vehicles, start businesses and progress through economic classes. No combat-first design. Free-to-play with optional real-money purchases of Xu. No cash-out or real-world ownership claims. Players should be able to enjoy social and basic livelihood activities without paying. Payment accelerates capital accumulation; skill and management determine productive capacity.

Audience: casual social players, nostalgic Vietnamese mobile gamers, players interested in fashion, farming, fishing, business and asset collection. Core loop: log in → meet/explore → work/produce → earn/spend/save → improve skills/assets → socialize. Secondary loops: wardrobe, housing decoration, collections, events, trading and business. Design short sessions without requiring constant logins or punishing breaks.

## 2. Art bible — mandatory

- Original polished HD 2D digital cartoon, smooth illustrated sprites, classic Avatar-like social RPG readability, not pixel art, not 8/16-bit, not exaggerated super-deformed chibi, not primary 3D. Do not reproduce Avatar's copyrighted assets, UI, maps, characters or music.
- Character proportions provisionally 3.5–4 heads tall; expressive faces, recognizable silhouettes, modern Vietnamese fashion, inclusive skin tones and body options compatible with clothing rig. Preserve friendly stylized appearance, not photorealism.
- Top-down three-quarter orthographic world; consistent building/character scale, soft directional shadows, clear walkable paths and foreground occlusion. Y-sort objects by foot anchor; collision footprint separate from visible art.
- Rural palette: greens, warm earth, river blue, tile-roof red. Urban palette: muted blue, cream, greenery, warm storefronts. Luxury district: restrained ivory, gold, charcoal and landscaped greenery. Night: cool navy with warm lights. Avoid visual clutter and excessive neon.
- Suggested logical grid 64 world units; character animation frame canvas 256×256 source pixels, common foot pivot at (128,224), displayed at a consistent world scale after visual testing. These dimensions are provisional and not pixel-art requirements. Use smooth filtered textures, atlases and mipmaps where appropriate. Original PNG transparent sprites, vector UI where supported, texture compression tested on target devices.
- Four directional animations initially: idle, walk, run; later sit, wave, dance, fish, farm, work, drive, emotes. Initial target idle 4 frames, walk 8 frames, 8–12 fps animation, independent of 60 fps render loop. Standardize layer anchors and timelines.
- Avatar layers back-to-front: shadow, rear accessory, rear hair, body, trousers, shoes, top/outfit, face, front hair, hat, front accessory, held item, cosmetic effect. Per-direction overrides for occlusion; full outfits can hide incompatible slots. Data-driven slot rules and dye palettes.
- Art deliverables: two base avatar designs, 4 directional animation sets, 8 hairstyles, 12 starter outfits, 6 shoes, 6 accessories; rural and city environment kits, trees, paths, houses, shops, NPCs, vehicles, crop stages, fish/item icons, UI atlas, audio. Counts are initial targets. Asset manifest must include path, ID, license/source, dimensions, anchor, direction, frames, version, placeholder flag.
- Claude Code must not silently substitute primitive shapes for release art. Temporary assets may be used for functional testing, explicitly marked and replaceable. Final production art requires external asset creation/approval; do not claim it exists.

## 3. World and maps

World is a graph of independently loaded scenes and server-authoritative rooms. Public zones are accessible regardless of wealth; ownership controls private property access, not basic social participation.

| Zone ID | Content | Release scope |
|---|---|---|
| rural_village | nhà cấp 4, vườn, ruộng, ao, chợ quê, quán nước, bến sông, farm NPC | MVP |
| city_center | phố, công viên, cửa hàng thời trang, quán cà phê, job NPC | MVP |
| fishing_lake | river/lake spots, tackle NPC, fish collection | MVP (may be within rural scene) |
| bus_station | portals, ticket NPC, transit | MVP portal; full scene later |
| traditional_market | produce, ingredients, shops | expansion |
| shopping_district | fashion, salons, entertainment | expansion |
| industrial_district | factory and logistics jobs | expansion |
| residential_district | housing and apartment access | expansion |
| luxury_district | villas, showrooms, premium fashion | expansion |
| beach | fishing, tourism, leisure | expansion |
| mountain_village | tea, coffee, regional specialties | expansion |
| entertainment_district | mini games, concerts, seasonal events | expansion |

Each map config: map_id, localized name, bounds, collision geometry, navigation, spawn points, portal IDs/destinations, NPCs, interactive object IDs, room capacity, ambient sound, weather profile, asset bundle. Portals validate proximity and eligibility server-side, then transfer room and spawn safely. Private farm/home/business instances have owner/visitor permissions. Camera follows player, clamps to bounds, supports adjustable zoom and smooth movement. Public room/channel selection and population limits. Day/night and weather cosmetic first; economic effects later. Seasonal Vietnamese events: Tết, Trung thu, chợ hoa, mùa nước nổi; no fake scarcity timers.

## 4. Account, character and onboarding

Registration/login, guest account linking, recovery, session refresh, account deletion, privacy settings. One character per account for MVP; server-owned UUID. Display name validation, duplicate-name policy, profanity filter. Starter grant only once per eligible account: 5,000,000 Xu, basic outfit, bicycle, bamboo rod, 6 farm plots, starter seeds (6 rau cải), free rental room for first 7 days. Starter bicycle/rod/seed grants non-transferable initially to deter account farming. Starter tutorial: movement → NPC → plant → harvest → fish → sell → wardrobe → visit city → chat. Tutorial rewards configurable and nonrepeatable. Persist last safe spawn, appearance, experience, skill levels, inventory, wallet, quest state and ownership. No mandatory paid feature in tutorial.

Character state: account_id, character_id, display_name, appearance IDs, level, xp, profession skills, reputation, equipped items, map/position, permissions. Proposed XP curve: next level requirement = 100 + 50×(level−1); cap 50 for first release; tune with telemetry. Skills separate from character level. Reputation earned through achievement and contribution, not purchased. No offline loss of basic access.

## 5. Controls, gameplay and social

Landscape touch-first iOS/Android; virtual joystick and tap-to-move; contextual action button, tap NPC/player, emote wheel, chat, minimap. UI safe areas, scalable fonts, Vietnamese diacritics, color-independent statuses, adjustable audio and graphics. HUD: portrait/name/level, Xu, reputation, minimap, joystick, interaction, inventory, chat, menu. Screens: splash, login, account linking, creation, gameplay, wardrobe, inventory, shops, map, jobs, farm, fishing, quest, profile, friends, housing, vehicles, premium store, purchase history, settings, report/block. Show loading/error/empty states and reconnect feedback. No modal purchase prompts during core play.

Social: same-room presence, area chat, friend requests/accept/remove, private messages subject to age/privacy settings, emotes, inspect public profile, block/mute/report, optional wealth display, home invitations, group photo. Later: clubs, parties, eligible gifts, group events and age-appropriate relationship systems. Chat messages rate limited, moderation queue with authorized staff, no precise real-world location or unnecessary personal data. Block applies to messaging and invitations. Basic public map access never requires VIP or economic class.

## 6. Economy — authoritative V4

One spendable currency: XU. No mandatory GEM intermediary. REPUTATION is a non-spendable progression score. 1 VND = 10,000 Xu reference; 10,000 VND = 100,000,000 Xu; 100,000 VND = 1 billion Xu. Xu cannot be withdrawn, redeemed for money, or exchanged outside game. Do not present conversion as real-world asset value. Use actual store localized prices and fixed verified product grants; reference rate is configurable. Purchased and gameplay-issued Xu tracked separately in ledger analytics, while ordinary spending uses one balance. Do not change earnings based on individual purchase history.

Baseline active ordinary labor target: 0.5–1M Xu net/hour; skilled labor target 1–3M/hour. At 1M/hour, 10,000 VND equals 100 hours of ordinary labor. This is a benchmark, not a guaranteed total earnings ratio: offline farming, business, quests and reinvestment change accumulation. Avoid deliberately frustrating play, deceptive discounts or excessive pressure. Free users must have achievable intermediate milestones and meaningful activities, with a route to business ownership.

### 6.1 Economic classes

Net worth = spendable Xu + server-appraised eligible owned property and vehicles + verified non-double-counted business equity − liabilities. No debt implementation in MVP. Exclude nontransferable starter grants and cosmetics from appraisal; count purchased Xu in wallet. Server appraisals, not player asking prices. Rank may rise or fall. No essential gameplay restrictions by wealth. VIP, skill, reputation, level and economic class are independent.

| ID | Vietnamese label | Minimum net worth Xu |
|---|---|---:|
| STARTER | Khởi nghiệp | 0 |
| COMMON | Bình dân | 10000000 |
| WORKING_CLASS | Lao động khá | 50000000 |
| MIDDLE_CLASS | Trung lưu | 100000000 |
| AFFLUENT | Khá giả | 500000000 |
| MILLIONAIRE | Triệu phú | 1000000000 |
| MAGNATE | Đại gia | 5000000000 |
| ELITE | Thượng lưu | 10000000000 |
| BILLIONAIRE | Tỷ phú | 50000000000 |
| OLIGARCH | Đại phú hào | 100000000000 |
| TYCOON | Tài phiệt | 500000000000 |
| ECONOMIC_EMPEROR | Ông trùm kinh tế | 1000000000000 |

Each tier ends immediately below the next. Display optional class titles respectfully. Format K/M/B/T with exact balance on tap. Integer currency only, PostgreSQL BIGINT/NUMERIC with explicit bounds, exact arithmetic compatible with Nakama runtime, decimal strings over JSON for large values, Godot int64 with bounds validation. No unsafe JS Number arithmetic beyond safe range. Reject overflow/negative balances.

### 6.2 Farming

Each farm plot: owner, plot index, crop ID, planted_at, ready_at, state, version. States EMPTY → GROWING → READY → EMPTY. Plant consumes seed atomically; harvest awards crop inventory exactly once; sale converts inventory to Xu at NPC configured price. Crop growth uses UTC server time and continues offline; no automatic replant/harvest. Watering is optional bonus or clearly defined gameplay, not a mandatory offline timer; MVP no bonus. Crop revenue below means total NPC sale per plot, not price per unit. Set harvest quantity 1 initially. Skill gates and land upgrade requirements configurable.

| Crop | Grow seconds | Seed Xu | Gross sale Xu |
|---|---:|---:|---:|
| Rau cải | 300 | 5000 | 12000 |
| Xà lách | 600 | 8000 | 22000 |
| Cà chua | 1200 | 15000 | 42000 |
| Bắp | 1800 | 25000 | 65000 |
| Lúa | 3600 | 40000 | 115000 |
| Khoai lang | 7200 | 70000 | 210000 |
| Dưa hấu | 14400 | 150000 | 450000 |
| Thanh long | 28800 | 250000 | 900000 |
| Xoài | 43200 | 400000 | 1500000 |
| Mít | 64800 | 600000 | 2300000 |
| Sầu riêng | 86400 | 1000000 | 3500000 |

Suggested crop skill gates by listed order: 1,1,2,3,4,5,6,7,8,9,10. Farm upgrade table (level, total plots, incremental cost Xu):

```json
[[1,6,0],[2,9,5000000],[3,12,15000000],[4,16,35000000],[5,20,75000000],[6,25,150000000],[7,30,300000000],[8,40,600000000],[9,50,1200000000],[10,60,2500000000]]
```

Farm level requires matching farm skill level. Farm XP per harvest initially 1 point per plot, next skill level requires 50×current skill points; tune. Example six plots of rice: 450,000 Xu gross margin per harvest; six plots of durian: 15M per 24h after seeds, requiring unlock and 6M seed capital. At 60 plots, durian margin 150M/day before other costs; this is a known potential inflation risk, not a validated target. Test aggregate offline income and add transparent production/market limits or costs if needed. Do not secretly nerf individual users.

### 6.3 Livestock (post-MVP)

Format [name, purchase price, cycle hours, gross revenue, margin after feed]:
```json
[["Gà",300000,2,80000,45000],["Vịt",500000,3,120000,70000],["Dê",3000000,6,450000,250000],["Heo",5000000,12,750000,400000],["Bò sữa",15000000,8,1200000,700000],["Bò giống cao cấp",50000000,12,3000000,1800000]]
```
Feed cost = gross − margin. Barn capacity and skill gates, one stored ready cycle per animal, manual collect/feed, no infinite offline accumulation. For pigs/cattle use appropriate fictional husbandry production outputs rather than implying unrealistic biology; final product names to be approved.

### 6.4 Fishing

Player selects spot/rod/bait, server starts unique timed cast, consumes bait once, issues minigame challenge, validates time/input and resolves result once. One active cast per player. Cancel/disconnect rules documented; no double awards. Randomness server-side; probabilities below conditional on success. No paid random loot boxes or wagering/cash-out. Basic bait from gameplay-earned resources; preserve free fishing path.

| Rarity | Weight | Fish and sale Xu |
|---|---:|---|
| COMMON | 70% | Cá rô 15000; Cá sặc 20000; Cá trê 30000 |
| UNCOMMON | 24% | Cá chép 50000; Cá lóc 80000; Cá basa 100000 |
| RARE | 5% | Cá lăng 250000; Cá hô 500000 |
| EPIC | 0.9% | Koi đặc biệt 2000000 |
| LEGENDARY | 0.1% | Cá Rồng 10000000 |

Equal weights within each rarity for MVP. Expected gross value per successful catch = 80,316.67 Xu. Expected hourly margin = (3600 / duration) × (success probability × expected gross − bait cost). Assumes continuous casts without additional fees or delays.

| Rod | Cost Xu | Seconds | Success | Expected net Xu/h, rounded |
|---|---:|---:|---:|---:|
| Cần tre | 0 | 120 | 65% | 1266175 |
| Phổ thông | 5000000 | 110 | 70% | 1512709 |
| Carbon | 25000000 | 100 | 75% | 1808550 |
| Chuyên nghiệp | 100000000 | 90 | 80% | 2170133 |
| Cao cấp | 500000000 | 80 | 85% | 2622113 |
| Huyền thoại | 2000000000 | 75 | 90% | 2989680 |

Base bait 10000 Xu, specialized bait 25000, large fish bait 50000 (effects not implemented until balanced); public lake free, professional lake entry 200000, rod repair later. To meet baseline target use a standard 150-second total cycle for bamboo (120s cast + 30s interaction/recovery), reducing theoretical margin to ~1.01M/hour. Other rods retain listed cast durations plus 30s interaction/recovery. Fishing skill gates 1,2,4,6,8,10; rare fish availability by spot may be tuned later. Track actual attempts, completion and net earnings. Do not expose random result selection to client.

### 6.5 Jobs

Profession config: ID, level/skill prerequisite, task duration, reward, skill XP, cooldown, inputs, success criteria. Jobs require meaningful interaction and validated task completion. Target net hourly: basic farming 0.5M (active short crops), factory 0.8M, waiter 0.9M, fishing baseline 1M, delivery 1.2M, barista 1.5M, chef 1.8M, driver 2M, advanced fishing ~2M, expert jobs up to 3M. Proposed MVP job: delivery, 5-minute validated NPC-to-NPC route, 100000 Xu reward, no overlapping tasks, repeatable. Additional jobs later with data-driven minigames. Career progression: employee → skilled worker → manager → owner; skills required even when capital purchased.

### 6.6 Housing and vehicles

| Property | Price Xu |
|---|---:|
| Rental room | 5000000/month |
| Small rural house | 100000000 |
| Garden house | 300000000 |
| Apartment | 800000000 |
| Townhouse | 2000000000 |
| Villa (standard) | 10000000000 |
| Penthouse | 20000000000 |
| Luxury villa | 50000000000 |
| Private estate | 500000000000 |

Garden house, apartment and standard villa prices newly proposed to fill catalog gaps. Rental expiry returns player to free public spawn and preserves stored belongings. Furniture placement: owner permissions, grid/rotation, bounds and overlap validation, save layout, visit permissions. Resale appraisal proposed at 70% of base catalog value, configurable; avoid counting inventory and property twice. No eviction-driven loss of purchased items.

| Vehicle | Price Xu |
|---|---:|
| Bicycle | 2000000 |
| Motorbike | 25000000 |
| Scooter | 80000000 |
| Motorcycle | 300000000 |
| Standard car | 600000000 |
| Luxury car | 3000000000 |
| Ultra luxury car | 10000000000 |
| Supercar | 30000000000 |
| Hypercar | 100000000000 |
| Yacht | 200000000000 |
| Private jet | 500000000000 |

Original fictional brands; garage, ownership, equip/unequip, map restrictions, server validated movement. Initial speeds proposed: walk 120 units/s, bicycle 180, motorbike 240, car 280, all configurable and restricted by scene. Yacht/jet later cosmetic/travel features. No real brand assets without license.

### 6.7 Business and marketplace (post-MVP)

| Model | Capital Xu | Target daily profit Xu |
|---|---:|---:|
| Xe bán nước | 20000000 | 500000–1000000 |
| Quầy bánh mì | 50000000 | 1000000–2000000 |
| Quán ăn nhỏ | 100000000 | 2000000–3000000 |
| Tạp hóa | 200000000 | 3000000–5000000 |
| Quán cà phê | 500000000 | 5000000–10000000 |
| Shop thời trang | 1000000000 | 10000000–20000000 |
| Nhà hàng | 3000000000 | 20000000–40000000 |
| Siêu thị mini | 5000000000 | 30000000–60000000 |
| Khách sạn | 20000000000 | 100000000–200000000 |
| Khu nghỉ dưỡng | 100000000000 | 400000000–800000000 |
| Trung tâm thương mại | 500000000000 | 1500000000–3000000000 |

Profit = actual revenue − COGS − rent − wages − other operating costs. No guaranteed passive returns; require skill, inventory, production recipes, active management, limited NPC demand budgets and operating hours. NPC transactions must be bounded per server/region. Player purchases transfer existing money, not mint new money. Business equity excludes owner wallet and double-counted assets. Loans, hiring real players and large-scale trading deferred until abuse testing. Marketplace fixed-price listings, escrow, expiry, fees 3–5% (default 4%), atomic transfer and refund, seller permissions, price ranges, audit and anti-wash trading. No external trading or cash-out. Purchased Xu cannot be directly gifted or transferred in MVP; review indirect transfer abuse before market launch.

### 6.8 Currency sinks and progression

Food 10000–100000, bus 10000–30000, fuel 50000–500000, rent as catalog, vehicle registration 2%, asset listing fee 1%, event/party 1M–100M, seeds, feed, repair, furniture, fashion, marketplace fee. All configurable; MVP implements seeds, bait, NPC shop purchases and optional bus fare; free fallback transit/basic job when broke. No punitive survival meter. Track each sink independently.

Illustrative at 1M/hour, 2 hours/day, no costs: 25M motorbike ~13 days, 100M house ~50 days, 600M car ~300 days, 2B townhouse ~1000 days from zero; startup grant/reinvestment shorten these. Intended free player day-30 net worth 50–100M with active play and sensible progression, NOT verified. Paying player 100k VND receives 1B capital but must unlock skills for productive assets. Simulate before locking balance.

## 7. Monetization and payments

Free-to-play direct Xu purchases, optional cosmetics and monthly VIP. No randomized paid rewards, misleading offers, pressure timers, real-money gambling or cash-out. Clear purchase confirmation, history, localized store pricing, age-appropriate spending controls and support/refunds. No need to buy VIP to socialize. Proposed packs (nominal VND, base Xu, optional bonus percent):
```json
[[10000,100000000,0],[20000,200000000,0],[50000,500000000,2],[100000,1000000000,3],[200000,2000000000,5],[500000,5000000000,7],[1000000,10000000000,10],[2000000,20000000000,12],[5000000,50000000000,15],[10000000,100000000000,0]]
```
Bonus disabled by default until approved, high-value packs disabled pending review. Exact store products/pricing may differ by storefront; configure verified SKU entitlement, never calculate grant from client-entered VND. VIP Silver/Gold/Diamond: cosmetic badge, wardrobe capacity +20/50/100%, saved outfits 5/10/20 versus free 3, exclusive cosmetics, Gold/Diamond name effect and furniture, Diamond entrance effect. Price unset pending decision. No guaranteed income multiplier. Season pass later.

Payment abstraction MockPaymentProvider (development only), ApplePaymentProvider, GooglePaymentProvider. Use applicable native store billing and maintained compatible Godot plugins; verify SDK versions and platform rules before implementing. Flow: fetch store products → show actual price → user confirms → native payment → send purchase evidence → backend validates with store and account binding → unique transaction record → atomic grant → acknowledge/finish as platform requires. Handle pending, cancel, failure, duplicate callback, reinstall, restoration of applicable entitlements, subscription expiry, refund/revocation notifications. Consumable Xu not regranted on reinstall. Refund: reverse unspent grant where possible, record discrepancy and route to review; do not create negative spendable balance or double reverse. No live credentials or real payments until sandbox, store setup, legal review and security acceptance. Verify Vietnamese game licensing/virtual currency rules, privacy, age ratings and store requirements before launch; no legal compliance claimed.

## 8. Architecture and implementation contracts

Proposed stack: Godot 4 stable, GDScript client, Nakama server with TypeScript runtime, PostgreSQL, Docker Compose, Git, HTTPS/WSS. Verify installed Godot, SDK/runtime support and exact versions; pin dependencies. Do not assume modern JS features work in Nakama runtime. If exact ledger transactions cannot be safely implemented with available storage APIs, document and use a supported transactional backend component, not unsafe cross-store writes. Do not modify Nakama internal tables. iOS export requires appropriate Apple build tooling/signing; Android requires SDK/JDK and export templates. Document missing tools honestly.

Repository:
```
vietlife/
  client/{project.godot,scenes,scripts,assets,localization,tests}/
  server/{src,migrations,tests}/
  shared/{schemas,protocol,game_data}/
  infrastructure/
  tools/
  docs/
  docker-compose.yml
  README.md
  CLAUDE.md
```
Client modules: core, character, world, movement, networking, inventory, economy, farming, fishing, jobs, social, housing, vehicles, payments, UI. Server modules: auth, world, inventory, ledger, farming, fishing, jobs, social, moderation, housing, vehicles, business, market, payments, admin. Separate presentation from domain state. Use signals/events with bounded subscriptions, avoid global monolith. Resource cache and scene lifecycle cleanup. Store localization in keyed catalogs. Configuration schemas versioned and validated at startup; no UI hardcoded economy values. Client receives only public config, not secrets or server-only anti-abuse rules.

### 8.1 Networking

Server-authoritative room state, 30–50 concurrent users/room target, 10–15 Hz server tick target, 60 FPS render target (30 minimum on agreed low-end target). Client prediction and interpolation; monotonic input sequence, server reconciliation. Client sends direction/input and sequence, not authoritative position. Validate movement speed, collisions, map bounds, portal distance, equipped vehicle and action cooldown. Snapshot/delta messages include room ID, tick, player ID, position, direction, animation, outfit revision. Reject stale inputs, cap payload size and input rate. Chat independent of movement snapshots. Reconnect restores last valid location and authoritative inventory. On disconnect release room presence and timed activity locks safely. Do not save every movement tick to DB; periodic safe position save and on valid transition/disconnect. Persist economic events before acknowledging.

### 8.2 Data model

Logical records (select Nakama storage vs external transactional tables based on atomicity requirements): users, characters, wallets, wallet_ledger, item_definitions, inventory, equipment, maps, player_positions, friendships, chat_reports, professions, player_skills, farms, farm_plots, fishing_casts, properties, furniture, vehicles, businesses, market_listings, quests, player_quests, purchases, subscriptions, achievements, audit_logs. Use UUID IDs, timestamps UTC, ownership checks, optimistic versioning or row locking, unique constraints, indexed queries, explicit migrations and backups. Example fields:
- wallet: player_id, currency, amount, revision; ledger: tx_id, player_id, signed_delta, balance_after, reason, source_type, reference_id, idempotency_key, created_at.
- inventory: owner_id, item_id, instance_id or stack_key, quantity, bound flag, revision; definition: category, price, stack_limit, tradeable, equip_slot, asset_id, localized text key.
- purchase: provider, external_transaction_id UNIQUE per provider, player_id, product_id, status, grant_amount, verified_at, refunded_at; redact raw evidence in logs.
- plot: farm_id, slot_index UNIQUE, crop_id, ready_at, planted_at, revision, status.
- cast: cast_id, owner, spot, rod, bait, start, earliest_resolution, state, result_reference.
- property/vehicle: instance ID, catalog ID, owner, purchase transaction, condition/config; business: owner, capital/assets, stock, cash, revenue/expense ledger.

### 8.3 RPC and event contracts

Define versioned schemas with validation, authentication and structured error codes: INVALID_ARGUMENT, UNAUTHENTICATED, FORBIDDEN, NOT_FOUND, INSUFFICIENT_FUNDS, INVENTORY_FULL, COOLDOWN, NOT_READY, CONFLICT, RATE_LIMITED, INTERNAL. Each mutation accepts request_id and idempotency_key, returns authoritative state/revision and result reference; duplicate same request returns same result, conflicting reuse rejected. Never grant money from a client-supplied reward/price.

Core RPCs: character.create/get/update_appearance; world.join/transition; inventory.list/equip/unequip; shop.list/buy/sell; wallet.get/history; farm.get/plant/harvest/upgrade; fishing.start/resolve/cancel; job.start/complete; quest.list/claim; social.friend_request/accept/block/report; housing.buy/place_furniture/visit; vehicle.buy/equip; payment.products/verify; admin authorized operations. Validate actor and ownership for every request. Batch actions only if bounded and atomic or individually reported. Use authoritative UTC timestamps, no client clock for rewards. All state changes involving wallet and items must commit atomically; rollback on failure. Audit admin grants, revocations and unusual transactions. Rate limits, secure sessions, TLS, least privilege, secrets via environment or vault, no credentials in repository. Backup/restore drill before launch.

### 8.4 Content and operations

Quests data-driven: ID, prerequisites, objectives, counter source, rewards, repeat policy, reset rule. Starter quests one-time; optional daily tasks, no punitive streak. NPC dialog trees keyed to localization. Shop NPC inventory/catalog server-owned. Admin protected access for player search, moderation, map/items/catalog config, transaction investigation, events, server health and audited currency adjustment. Support role separation and immutable audit trail. Collect aggregate gameplay metrics with privacy controls: D1/D7/D30 retention, tutorial completion, income per job, balances, net worth distribution, currency sources/sinks, fraud flags, purchases/refunds, crash/latency. Do not use telemetry to target individual players with exploitative purchase pressure.

## 9. Economy validation and balancing gate

Create deterministic seeded simulator and report, at minimum 1,000 simulated profiles each of free casual, free active, business-focused and optional paying players; vary session lengths, skill unlocks, purchases, savings rates, offline crops/livestock and reinvestment. Evaluate at 7/30/90/180/365 days. Track median/P10/P90 net worth, time to asset milestones, sources/sinks, income per active hour and per calendar day, profit per invested capital, business market saturation and wealth concentration. Stress test bot/repetition, multi-account starter farming, arbitrage, parallel casts, duplicate harvest, market wash trades and overflow. Include sensitivity analysis for crop cycle, prices, plot count, bait, success odds, maintenance and business demand. Baseline goal: normal active labor around 1M/hour; calibrate early free progress and paid capital advantage while keeping practical attainable milestones. Report exceptions (especially durian/offline scaling and business compounding); propose config adjustments for owner approval before commercial launch. Do not claim simulation has already been performed.

## 10. Delivery roadmap and acceptance criteria

Phase 0 — repository inspection, environment/version verification, architecture, docs, Git setup, dev Docker backend and config schemas. Never overwrite unrelated existing files. If repository empty initialize; if existing preserve and document differences.

Phase 1 — mobile-oriented local playable prototype: rural and city scenes, one original or explicitly placeholder avatar, four-direction movement, camera, joystick/tap control, collisions, map portals, interactable NPC, basic HUD, asset layer architecture. Android export configuration. Acceptance: can run locally, move, collide, traverse both maps, interact, resize safe-area UI; tests/logs provided. No claim of finished art or multiplayer yet.

Phase 2 — account/login, character creation, Nakama integration, authoritative map rooms, two-player presence/movement, chat, emotes, friends, reconnect. Acceptance: two independent sessions on same room, appearance visible, no unauthorized teleport/speed, chat and block, reconnect safe state.

Phase 3 — server economy, ledger, inventory/equipment, NPC shops, delivery job, farm, fishing, skill/quest persistence. Acceptance: atomic buys/sells, plant/harvest once, catch/sell, earn/spend, inventory retained after restart; reject client tampering/duplicate concurrent requests. Basic economic class visible.

Phase 4 — housing, wardrobe, furniture, vehicles, optional wealth display. Acceptance: ownership, privacy, placement/collision, movement rules, class recalculation and persistence.

Phase 5 — mock/sandbox billing, premium store, VIP entitlements, admin, moderation, deletion/privacy, purchase history. Acceptance: duplicate verified transaction grants once; pending/failure no grant; refund/revocation and restoration where applicable; production payment disabled until approval.

Phase 6 — livestock, market/business, more jobs/maps, balance simulation and art production. Acceptance: demand constraints, no guaranteed passive revenue, atomic escrow, anti-abuse tests, approved economy and licensed consistent assets.

Phase 7 — device/performance/load/security testing, accessibility, signed release builds subject to available credentials, store/legal readiness. Acceptance: target devices and room load tests measured, no critical exploits, backups restored, platform sandbox approved, production configuration explicitly reviewed.

MVP = phases 0–3. Two independent players can register, create avatars, enter same room, see one another move, chat, travel rural/city, interact with NPC, buy/equip clothing, plant/harvest, catch/sell fish, do job, earn/spend Xu, view inventory and economic class, disconnect/reconnect with progress saved. No requirement to implement all expansion features in MVP. Prototype art may be placeholders, but release art must be approved HD cartoon. Full commercial release requires later phases.

Test suite: unit config validation, exact currency/formatting, rank boundaries, crop clock, fishing expected value, skill gates; integration wallet/item atomicity, simultaneous purchases/harvests, idempotency conflicts, restart persistence, account auth, unauthorized admin, movement/portal validation, invalid item ownership; UI/mobile controls, safe areas, Vietnamese glyphs; multiplayer two sessions and load; billing sandbox duplicate/pending/refund/restore; economy simulation. Record actual commands, results and skipped tests with reasons. Never fake passing tests or use silent mocks for real functionality.

## 11. Required deliverables and instructions to Claude Code

Create/update docs: GAME_DESIGN_DOCUMENT.md, ART_BIBLE.md, TECHNICAL_ARCHITECTURE.md, DATABASE_SCHEMA.md, NETWORK_PROTOCOL.md, ECONOMY_BALANCE.md, DEVELOPMENT_ROADMAP.md, TEST_PLAN.md, ASSET_MANIFEST.md, PROJECT_STATUS.md, README.md and concise CLAUDE.md with persistent coding rules. Keep this master spec unchanged as source of truth unless owner approves revisions. Data files: items.json, crops.json, livestock.json, fish.json, fishing_rods.json, farm_levels.json, professions.json, properties.json, vehicles.json, businesses.json, social_classes.json, quests.json, maps.json, npcs.json, premium_products.json, vip.json, currency_sinks.json, schema definitions and validator. Build simulator and automated tests in later phase.

Act as lead mobile game engineer, game designer, technical artist, multiplayer backend engineer and QA lead. Work in small reviewable changes. Inspect repository before modification; check actual installed tools, dependencies and compatibility. Document assumptions/blockers. Do not install untrusted plugins, expose credentials, deploy production or enable real payments without explicit approval. Use Vietnamese player-facing copy, English source identifiers. At each milestone: run actual available tests, fix failures, update PROJECT_STATUS with completed/partial/not-started items, changed files, commands, test output, limitations and next milestone. Prefer a running small game over many incomplete screens.

### FIRST EXECUTION TASK — START NOW

Implement Phase 0 and Phase 1 only. Read this document completely first. Inspect current project and existing files, preserve work. Create project structure, documentation, compatible Godot client and local Docker backend skeleton. Implement landscape playable prototype with rural and city scenes, avatar, four-direction movement, smooth camera, joystick and tap navigation, collision, map portals, NPC dialogue, basic HUD, replaceable assets. Mark temporary graphics as placeholders. Do not implement fake production payments, market or full economy yet. Run available project checks/tests, launch locally if environment permits, provide exact launch and Android debug-export instructions. If GUI/SDK is unavailable, report blocker and run headless checks where possible. Stop at milestone boundary with factual status and next steps for Phase 2.

## 12. Owner decisions and remaining approvals

Confirmed: mobile iOS/Android; Avatar-inspired updated non-pixel visuals; miniature Vietnam with countryside and city; economic stratification, real-money top-up, 1 VND = 10,000 Xu; earning via agriculture/fishing slower than buying capital. Proposed, not explicitly confirmed: VIETLIFE name, landscape, Godot/Nakama, character proportions, asset sizes, exact job/crop/asset prices, bonus/VIP rules, thresholds and technical architecture. Fishing expected-value correction and 30-second recovery are balancing decisions introduced in consolidation; simulate and approve before production. No real code, art assets, platform accounts, legal approval or playtesting supplied by this specification. Preserve core vision, surface conflicting assumptions for review, and do not overclaim completion.
