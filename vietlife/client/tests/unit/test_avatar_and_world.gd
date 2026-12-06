extends TestCase


func test_layer_order_front_and_back() -> void:
	var a := LayeredAvatar.new()
	add_child(a)
	a.set_appearance({"skin_tone": "#e0ac82", "equipment": {"body": "body_base_a", "hair": "hair_long_01",
		"top": "top_tshirt_basic", "trousers": "trousers_long_basic", "shoes": "shoes_sandal"}, "dyes": {"top": "#ff0000"}})
	a.set_state("idle", "down")
	var front := a.visible_slot_order()
	check(front.find("rear_hair") < front.find("body"), "front view: rear hair behind body")
	check(front.find("top") > front.find("trousers"), "top over trousers")
	check(front.find("front_hair") > front.find("face"), "front hair over face")
	a.set_state("walk", "up")
	var back := a.visible_slot_order()
	check(back.find("rear_hair") > back.find("face"), "back view override: rear hair drawn over head")
	var top: Sprite2D = a.get_node("top")
	check(Color(a.slot_tint("top")).is_equal_approx(Color("#ff0000")), "dye applied to top")
	check(a.slot_tint("face") == null, "face layer is untinted")
	check_eq(top.frame_coords.y, 3, "up row")
	check_eq(top.frame_coords.x >= 4, true, "walk columns")
	a.queue_free()


func test_hat_layering_and_hidden_slots() -> void:
	var a := LayeredAvatar.new()
	add_child(a)
	a.set_appearance(GameConfig.npcs["bac_ba"].appearance)
	var order := a.visible_slot_order()
	check("hat" in order, "hat visible")
	check(order.find("hat") > order.find("front_hair"), "non la drawn over the hair")
	# hides_slots: an item may hide other layers (e.g. a full helmet hiding front hair)
	GameConfig.items["test_helmet"] = {"id": "test_helmet", "equip_slot": "hat",
		"layer_assets": {"hat": "avatar.hat_non_la"}, "hides_slots": ["front_hair"]}
	var look: Dictionary = GameConfig.npcs["bac_ba"].appearance.duplicate(true)
	look.equipment["hat"] = "test_helmet"
	a.set_appearance(look)
	check(not "front_hair" in a.visible_slot_order(), "hides_slots removes the hidden layer")
	GameConfig.items.erase("test_helmet")
	a.queue_free()


func test_portal_validation() -> void:
	var near := Vector2(39.2 * 64, 14 * 64)
	var ok := LocalWorldService.request_portal("rural_village", "rural_to_city", near)
	check(ok.ok, "near portal accepted")
	check_eq(ok.get("map_id", ""), "city_center", "destination")
	check_eq(LocalWorldService.request_portal("rural_village", "rural_to_city", Vector2(100, 100)).error, "FORBIDDEN", "far portal rejected")
	check_eq(LocalWorldService.request_portal("rural_village", "nope", near).error, "NOT_FOUND", "unknown portal")
	check_eq(LocalWorldService.request_portal("city_center", "rural_to_city", near).error, "NOT_FOUND", "portal from another map")


func test_npc_validation() -> void:
	var at_bac_ba := Vector2(13 * 64, 9.4 * 64)
	check(LocalWorldService.request_npc_interact("rural_village", "bac_ba", at_bac_ba).ok, "in range")
	check_eq(LocalWorldService.request_npc_interact("rural_village", "bac_ba", Vector2(2000, 1500)).error, "FORBIDDEN", "out of range")
	check_eq(LocalWorldService.request_npc_interact("city_center", "bac_ba", at_bac_ba).error, "NOT_FOUND", "npc not on this map")
	var at_ticket := Vector2(36.4 * 64, 13.4 * 64)
	check(LocalWorldService.request_npc_travel("rural_village", "anh_nam_ticket", "rural_to_city", at_ticket).ok, "ticket travel")
	check_eq(LocalWorldService.request_npc_travel("rural_village", "bac_ba", "rural_to_city", at_bac_ba).error, "FORBIDDEN",
		"npc that does not offer travel")
	check_eq(LocalWorldService.request_npc_travel("rural_village", "anh_nam_ticket", "rural_to_city", at_bac_ba).error, "FORBIDDEN",
		"ticket travel from afar")


func test_navigation() -> void:
	var m := WorldMap.new()
	m.build("rural_village")
	var from := m.spawn_point("default")
	var to := Vector2(13 * 64, 9.4 * 64)
	var path := m.nav.find_path(from, to)
	check(path.size() > 0, "path to farm exists")
	for p in path:
		check(m.nav.is_walkable(p), "waypoint walkable %s" % p)
	var into_pond := m.nav.find_path(from, Vector2(33 * 64, 23 * 64))
	check(into_pond.size() > 0, "target in water snaps to nearest shore")
	if into_pond.size() > 0:
		check(m.nav.is_walkable(into_pond[into_pond.size() - 1]), "snapped end walkable")
	check(not m.nav.is_walkable(Vector2(5.5 * 64, 7.5 * 64)), "house footprint blocked")
	m.free()
