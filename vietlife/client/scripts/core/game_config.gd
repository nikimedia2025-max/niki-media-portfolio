extends Node
## Loads and validates all client-side configuration at startup (autoload "GameConfig").
## Fails loudly: if anything is invalid, `is_valid` is false and `errors` lists why.
## UI code must read values from here, never hard-code economy or map values.

const GAME_DATA_DIR := "res://data/game_data/"
const CLIENT_CONFIG_PATH := "res://data/client_config.json"
const AVATAR_LAYERS_PATH := "res://data/avatar_layers.json"
const ASSET_MANIFEST_PATH := "res://assets/asset_manifest.json"
const SUPPORTED_SCHEMA_VERSION := 1

var is_valid := false
var errors: PackedStringArray = []

var client: Dictionary = {}
var avatar_layers: Dictionary = {}
var maps: Dictionary = {}          # id -> map dict (only maps with full layout)
var map_catalog: Dictionary = {}   # id -> every map entry, incl. expansion stubs
var npcs: Dictionary = {}
var props: Dictionary = {}
var items: Dictionary = {}
var assets: Dictionary = {}
var social_classes: Array = []     # sorted ascending by threshold
var vehicles_doc: Dictionary = {}


func _ready() -> void:
	load_all()
	if not is_valid:
		for e in errors:
			push_error("[GameConfig] " + e)


func load_all() -> bool:
	errors.clear()
	client = _load_doc(CLIENT_CONFIG_PATH, "client_config")
	avatar_layers = _load_doc(AVATAR_LAYERS_PATH, "avatar_layers")
	var manifest := _load_doc(ASSET_MANIFEST_PATH, "asset_manifest")
	assets = _index(manifest.get("entries", []), "asset_manifest")
	var maps_doc := _load_doc(GAME_DATA_DIR + "maps.json", "maps")
	map_catalog = _index(maps_doc.get("entries", []), "maps")
	maps.clear()
	for id in map_catalog:
		if map_catalog[id].has("bounds"):
			maps[id] = map_catalog[id]
	npcs = _index(_load_doc(GAME_DATA_DIR + "npcs.json", "npcs").get("entries", []), "npcs")
	props = _index(_load_doc(GAME_DATA_DIR + "props.json", "props").get("entries", []), "props")
	items = _index(_load_doc(GAME_DATA_DIR + "items.json", "items").get("entries", []), "items")
	vehicles_doc = _load_doc(GAME_DATA_DIR + "vehicles.json", "vehicles")
	var classes_doc := _load_doc(GAME_DATA_DIR + "social_classes.json", "social_classes")
	social_classes = SocialClass.parse_table(classes_doc.get("entries", []), errors)
	_validate_cross_refs()
	is_valid = errors.is_empty()
	return is_valid


func walk_speed() -> float:
	return float(vehicles_doc.get("walk_speed_units_per_second", 120))


func asset(asset_id: String) -> Dictionary:
	return assets.get(asset_id, {})


func _load_doc(path: String, expected_kind: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		errors.append("missing config file: %s" % path)
		return {}
	var text := FileAccess.get_file_as_string(path)
	var json := JSON.new()
	if json.parse(text) != OK:
		errors.append("%s: JSON parse error line %d: %s" % [path, json.get_error_line(), json.get_error_message()])
		return {}
	var data = json.data
	if typeof(data) != TYPE_DICTIONARY:
		errors.append("%s: root must be an object" % path)
		return {}
	if data.get("kind", "") != expected_kind:
		errors.append("%s: kind '%s' != expected '%s'" % [path, data.get("kind", ""), expected_kind])
	if int(data.get("schema_version", -1)) != SUPPORTED_SCHEMA_VERSION:
		errors.append("%s: unsupported schema_version %s" % [path, str(data.get("schema_version"))])
	return data


func _index(entries: Array, label: String) -> Dictionary:
	var out := {}
	for e in entries:
		if typeof(e) != TYPE_DICTIONARY or not e.has("id"):
			errors.append("%s: entry without id" % label)
			continue
		if out.has(e.id):
			errors.append("%s: duplicate id '%s'" % [label, e.id])
		out[e.id] = e
	return out


func _validate_cross_refs() -> void:
	if not maps.has(client.get("default_map", "")):
		errors.append("client_config.default_map '%s' not found" % client.get("default_map", ""))
	for map_id in maps:
		var m: Dictionary = maps[map_id]
		var b: Array = m.get("bounds", [])
		if b.size() != 4:
			errors.append("map %s: bounds must be [x,y,w,h]" % map_id)
			continue
		var rect := Rect2(b[0], b[1], b[2], b[3])
		for sp in m.get("spawn_points", []):
			if not rect.has_point(Vector2(sp.pos[0], sp.pos[1])):
				errors.append("map %s: spawn %s outside bounds" % [map_id, sp.id])
		for p in m.get("portals", []):
			var dest: Dictionary = maps.get(p.get("destination_map", ""), {})
			if dest.is_empty():
				errors.append("map %s portal %s: unknown destination_map" % [map_id, p.id])
			elif not _has_spawn(dest, p.get("destination_spawn", "")):
				errors.append("map %s portal %s: unknown destination_spawn" % [map_id, p.id])
		for placed in m.get("props", []):
			var pt: Dictionary = props.get(placed.get("type", ""), {})
			if pt.is_empty():
				errors.append("map %s prop %s: unknown type" % [map_id, placed.get("id", "?")])
			elif not assets.has(pt.get("asset_id", "")):
				errors.append("prop type %s: missing asset %s" % [pt.id, pt.get("asset_id", "")])
		for n in m.get("npcs", []):
			if not npcs.has(n.get("npc_id", "")):
				errors.append("map %s: unknown npc %s" % [map_id, n.get("npc_id", "")])
	for npc_id in npcs:
		for slot in npcs[npc_id].get("appearance", {}).get("equipment", {}):
			var item_id: String = npcs[npc_id].appearance.equipment[slot]
			if not items.has(item_id):
				errors.append("npc %s: unknown item %s" % [npc_id, item_id])
	for item_id in items:
		for layer in items[item_id].get("layer_assets", {}):
			var aid: String = items[item_id].layer_assets[layer]
			if not assets.has(aid):
				errors.append("item %s: missing asset %s" % [item_id, aid])


func _has_spawn(map: Dictionary, spawn_id: String) -> bool:
	for sp in map.get("spawn_points", []):
		if sp.id == spawn_id:
			return true
	return false
