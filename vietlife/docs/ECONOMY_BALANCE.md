# VIETLIFE — Economy Balance (V4 prototype values)

All numbers are **prototype configuration from master spec §6**, transcribed into `shared/game_data` and
validated. **No simulation has been run yet** (spec §9 simulator is a later-phase deliverable). Nothing here
is approved production economics.

## Currency
- One spendable currency **Xu**; reputation is non-spendable. Reference rate 1 VND = 10,000 Xu (configurable,
  `premium_products.json.reference_rate_xu_per_vnd`). No cash-out, no real-world value claims.
- Purchased vs gameplay-issued Xu tracked separately in analytics, one spendable balance.
- Integer only; JSON decimal strings; int64 bound enforced by validator and `Money.parse_xu`.

## Verified calculations (by `tools/validator`, tested)
Fishing expected gross per successful catch: **80,316.67 Xu** (matches spec).

| Rod | Cast s | Success | Net Xu/h cast only (spec) | Net Xu/h with +30 s recovery |
|---|---:|---:|---:|---:|
| Cần tre | 120 | 65% | 1,266,175 ✔ | 1,012,940 |
| Phổ thông | 110 | 70% | 1,512,709 ✔ | 1,188,557 |
| Carbon | 100 | 75% | 1,808,550 ✔ | 1,391,192 |
| Chuyên nghiệp | 90 | 80% | 2,170,133 ✔ | 1,627,600 |
| Cao cấp | 80 | 85% | 2,622,113 ✔ | 1,906,991 |
| Huyền thoại | 75 | 90% | 2,989,680 ✔ | 2,135,486 |

Bait: 10,000 Xu basic. ✔ = recomputed value equals the spec table exactly.

### Finding for owner review
The spec applies a 30 s recovery "to meet the baseline target" (bamboo ≈ 1.01M/h ✔) and says other rods keep
their cast time **plus** 30 s. That reduces the top rod from ~3.0M/h to **~2.14M/h**, which matches the spec's
"advanced fishing ~2M" but makes the 2B Xu Huyền thoại rod pay back only ~1.1M/h over bamboo
(≈ 1,800 active hours to recover its price). Decide whether that payback is intended.

## Farming (per plot, harvest quantity 1)

| Crop | Grow | Seed | Sale | Margin | Margin/h per plot |
|---|---:|---:|---:|---:|---:|
| Rau cải | 5 min | 5,000 | 12,000 | 7,000 | 84,000 |
| Lúa | 1 h | 40,000 | 115,000 | 75,000 | 75,000 |
| Sầu riêng | 24 h | 1,000,000 | 3,500,000 | 2,500,000 | 104,167 |

Six plots of rice = 450,000 margin/harvest (spec ✔). Durian at 60 plots = 150M/day offline — **known
inflation risk** flagged by the spec; must be simulated before launch. Any limit must be transparent and apply
to everyone (no secret per-user nerfs).

## Classes
12 tiers from Khởi nghiệp (0) to Ông trùm kinh tế (1T). Boundaries tested at threshold and threshold − 1.
A fresh player with the 5M starter wallet is **Khởi nghiệp** (starter non-transferable items excluded).

## Premium
Packs 10k–10M VND = base Xu at the reference rate (validator enforces). All bonus percentages are **disabled**
(validator fails if one is enabled); packs above 1M VND disabled pending review. No payments in Phases 0–4.

## Pending before Phase 3 implementation
- Simulator (seeded, ≥1,000 profiles × 4 archetypes, 7/30/90/180/365 days) — not started.
- Approvals: tutorial rewards, clothing prices, bus fare, fishing recovery, durian/plot ceiling.
