extends Node
## Local session state for the OFFLINE Phase 1 prototype (autoload "Session").
## Nothing here is authoritative: in Phase 2+ the Nakama server owns character, position and
## wallet. The wallet value is display-only and never mutated by gameplay in Phase 1.

var display_name := ""
var level := 1
var xp := 0
var reputation := 0
var wallet_xu_display := 0
var appearance: Dictionary = {}
var current_map := ""
var last_safe_spawn := {"map": "", "spawn": "default"}


func _ready() -> void:
	reset_from_config()


func reset_from_config() -> void:
	var profile: Dictionary = GameConfig.client.get("offline_prototype_profile", {})
	display_name = profile.get("display_name", "Player")
	level = int(profile.get("level", 1))
	xp = int(profile.get("xp", 0))
	reputation = int(profile.get("reputation", 0))
	var parsed := Money.parse_xu(str(profile.get("wallet_xu_display", "0")))
	wallet_xu_display = parsed.value if parsed.ok else 0
	appearance = profile.get("appearance", {}).duplicate(true)
	current_map = GameConfig.client.get("default_map", "")
	last_safe_spawn = {"map": current_map, "spawn": GameConfig.client.get("default_spawn", "default")}


## Spec XP curve: next level requirement = 100 + 50 * (level - 1); cap 50.
static func xp_to_next(lvl: int) -> int:
	if lvl >= 50:
		return 0
	return 100 + 50 * (lvl - 1)
