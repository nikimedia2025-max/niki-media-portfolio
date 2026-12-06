extends TestCase


func test_config_valid() -> void:
	check(GameConfig.is_valid, "GameConfig errors: %s" % ", ".join(GameConfig.errors))
	check(GameConfig.maps.has("rural_village"), "rural map present")
	check(GameConfig.maps.has("city_center"), "city map present")
	check_eq(GameConfig.walk_speed(), 120.0, "walk speed from vehicles.json")


func test_all_text_keys_localized() -> void:
	var keys := {}
	for src in [GameConfig.maps, GameConfig.map_catalog, GameConfig.npcs, GameConfig.items]:
		_collect_keys(src, keys)
	for k in keys:
		check(Loc.has(k), "missing localization key " + k)
	for k in ["ui.level", "ui.reputation", "ui.xu_short", "ui.xu_exact", "ui.action.talk", "ui.placeholder_watermark",
			"ui.coming_phase", "ui.error.generic", "ui.error.too_far", "ui.travel.arrived", "ui.loading"]:
		check(Loc.has(k), "missing UI key " + k)


func test_vietnamese_diacritics_preserved() -> void:
	check_eq(Loc.t("map.rural_village.name"), "Làng quê", "UTF-8 diacritics")
	check_eq(Loc.t("class.economic_emperor.name"), "Ông trùm kinh tế", "class label")
	check_eq(Loc.t("ui.level", {"level": 7}), "Cấp 7", "param substitution")
	check_eq(Loc.t("no.such.key"), "no.such.key", "missing key falls back to key")
	Loc.missing.erase("no.such.key")  # intentional miss; runner fails on any other runtime miss


func test_placeholder_assets_flagged() -> void:
	for id in GameConfig.assets:
		var a: Dictionary = GameConfig.assets[id]
		check(a.get("placeholder", false) == true, "asset %s must be flagged placeholder in Phase 1" % id)
		check(ResourceLoader.exists(a.path), "asset file exists: " + a.path)
		for f in ["id", "path", "license", "source", "width", "height", "anchor", "version"]:
			check(a.has(f), "asset %s has %s" % [id, f])


func test_spawns_are_walkable() -> void:
	for map_id in GameConfig.maps:
		var m := WorldMap.new()
		m.build(map_id)
		for sp in m.data.spawn_points:
			var p := Vector2(sp.pos[0], sp.pos[1])
			check(m.nav.is_walkable(p), "%s spawn %s walkable" % [map_id, sp.id])
			check(m.portal_containing(p).is_empty(), "%s spawn %s not inside a portal" % [map_id, sp.id])
		for n in m.data.npcs:
			var p := Vector2(n.pos[0], n.pos[1]) + Vector2(0, 40)
			check(m.nav.nearest_walkable_cell(p, 2).x >= 0, "%s npc %s reachable" % [map_id, n.npc_id])
		m.free()


func _collect_keys(o, out: Dictionary) -> void:
	if o is Dictionary:
		for k in o:
			if str(k).ends_with("_key") and o[k] is String:
				out[o[k]] = true
			_collect_keys(o[k], out)
	elif o is Array:
		for v in o:
			_collect_keys(v, out)
