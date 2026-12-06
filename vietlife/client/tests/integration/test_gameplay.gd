extends TestCase
## Integration: runs the real game scene with physics (use --fixed-fps 60 for determinism).

var game: GameRoot


func _start() -> void:
	Session.reset_from_config()
	game = load("res://scenes/game.tscn").instantiate()
	add_child(game)
	await frames(5)


func _stop() -> void:
	game.queue_free()
	await frames(2)


func test_boot_state() -> void:
	await _start()
	check_eq(game.world_map.map_id, "rural_village", "starts in rural village")
	check(game.player.global_position.distance_to(game.world_map.spawn_point("default")) < 2, "at default spawn")
	check_eq(game.hud.xu_button.text, "5M Xu", "HUD shows formatted Xu")
	check_eq(game.hud.class_label.text, "Khởi nghiệp", "HUD shows class")
	check(game.camera.is_current(), "camera active")
	await _stop()


func test_walk_speed_and_animation() -> void:
	await _start()
	var start := game.player.global_position
	game.player.debug_input_vector = Vector2.UP
	await frames(60)
	var moved := game.player.global_position.distance_to(start)
	check(absf(moved - 120.0) < 6.0, "moves ~120 units in 1s (got %.1f)" % moved)
	check_eq(game.player.avatar.animation, "walk", "walk anim")
	check_eq(game.player.avatar.direction, "up", "faces up")
	game.player.debug_input_vector = Vector2.ZERO
	await frames(2)
	check_eq(game.player.avatar.animation, "idle", "idle when stopped")
	await _stop()


func test_collision_blocks_house() -> void:
	await _start()
	# house_cap4 at (5.5, 8.0) tiles, footprint y from -110..0 => bottom edge y = 512
	game.player.global_position = Vector2(5.5 * 64, 8.0 * 64 + 60)
	game.player.debug_input_vector = Vector2.UP
	await frames(90)
	game.player.debug_input_vector = Vector2.ZERO
	check(game.player.global_position.y >= 8.0 * 64 + 13, "stopped at house wall (y=%.1f)" % game.player.global_position.y)
	await _stop()


func test_bounds_block() -> void:
	await _start()
	game.player.global_position = Vector2(200, 30)
	game.player.debug_input_vector = Vector2.UP
	await frames(60)
	check(game.player.global_position.y >= 13, "cannot leave map top (y=%.1f)" % game.player.global_position.y)
	await _stop()


func test_portal_round_trip() -> void:
	await _start()
	game.player.global_position = Vector2(39.0 * 64, 14 * 64)
	await _walk_until_map(Vector2.RIGHT, "city_center", 120)
	await frames(40)
	check_eq(game.world_map.map_id, "city_center", "arrived in city")
	check_eq(Session.current_map, "city_center", "session map updated")
	var arrival := game.world_map.spawn_point("from_rural")
	check(game.player.global_position.distance_to(arrival) < 4, "at from_rural spawn")
	check(game.player.input_enabled, "input re-enabled after transition")
	await _walk_until_map(Vector2.LEFT, "rural_village", 120)
	await frames(40)
	check_eq(game.world_map.map_id, "rural_village", "back in rural village")
	check_eq(game.world_container.get_child_count(), 1, "old map freed")
	await _stop()


## Holds a direction until the map changes (or max_frames), then releases input.
func _walk_until_map(dir: Vector2, map_id: String, max_frames: int) -> void:
	game.player.debug_input_vector = dir
	for i in max_frames:
		await frames(1)
		if game.transitioning or game.world_map.map_id == map_id:
			break
	game.player.debug_input_vector = Vector2.ZERO


func test_npc_dialogue_and_bus_travel() -> void:
	await _start()
	game.player.global_position = Vector2(36.4 * 64, 13.4 * 64)
	await frames(3)
	check(game.hud.action_button.visible, "action button shown near ticket NPC")
	game._on_action_pressed()
	await frames(2)
	check(game.hud.dialogue.visible, "dialogue open")
	check(not game.hud.joystick.visible, "joystick hidden during dialogue")
	check(not game.player.input_enabled, "movement locked in dialogue")
	check_eq(game.hud.dialogue.current_option_count(), 2, "travel + bye options")
	game.hud.dialogue._on_option(GameConfig.npcs["anh_nam_ticket"].dialogue.start.options[0])
	await frames(40)
	check_eq(game.world_map.map_id, "city_center", "bus ticket travelled to city")
	check(game.hud.joystick.visible, "controls restored")
	await _stop()


func test_tap_to_move() -> void:
	await _start()
	var target := Vector2(13 * 64, 11 * 64)
	game.tap_world(target)
	check(game.player.path.size() > 0, "path assigned")
	await frames(60 * 12)
	check(game.player.global_position.distance_to(target) < 12, "reached tap target (%.1f away)" % game.player.global_position.distance_to(target))
	# tapping an NPC walks there and opens dialogue on arrival
	var npc: WorldNpc = game.world_map.npc_nodes[0]
	game.tap_world(npc.global_position + Vector2(0, -40))
	await frames(60 * 8)
	check(game.hud.dialogue.visible, "tap on NPC opened dialogue (%s)" % npc.npc_id)
	await _stop()


func test_joystick_overrides_path() -> void:
	await _start()
	game.tap_world(Vector2(30 * 64, 14 * 64))
	await frames(5)
	game.player.joystick_vector = Vector2.UP
	await frames(5)
	check_eq(game.player.path.size(), 0, "manual input cancels path")
	game.player.joystick_vector = Vector2.ZERO
	await _stop()


func test_camera_limits_and_zoom() -> void:
	await _start()
	var b := game.world_map.bounds
	check_eq(game.camera.limit_right, int(b.end.x), "camera right limit")
	check_eq(game.camera.limit_bottom, int(b.end.y), "camera bottom limit")
	game.camera.set_zoom_level(99)
	check_eq(game.camera.zoom_level, 1.6, "zoom clamped max")
	game.camera.set_zoom_level(0.01)
	check_eq(game.camera.zoom_level, 0.6, "zoom clamped min")
	await _stop()


func test_safe_area_margins() -> void:
	await _start()
	game.hud.simulated_insets = Vector4(44, 10, 44, 21)
	game.hud.apply_safe_area()
	check_eq(game.hud.root.get_theme_constant("margin_left"), 44, "left inset")
	check_eq(game.hud.root.get_theme_constant("margin_bottom"), 21, "bottom inset")
	await _stop()
