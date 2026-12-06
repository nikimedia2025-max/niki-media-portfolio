extends Node
## Visual check helper (not a test): boots the game, drives the player through a few states and
## saves screenshots. Needs a real renderer (e.g. `xvfb-run godot --rendering-driver opengl3 ...`).
## Usage: godot --path client res://tests/capture_screens.tscn -- --out=/abs/dir [--simulate-notch]

var out_dir := "user://screens"


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out_dir = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out_dir)
	var game: GameRoot = load("res://scenes/game.tscn").instantiate()
	add_child(game)
	await _frames(30)
	await _shot("01_rural_spawn")
	# walk west along the road, then up towards the farm
	game.player.debug_input_vector = Vector2.LEFT
	await _frames(90)
	game.player.debug_input_vector = Vector2.ZERO
	await _shot("02_rural_walk")
	# stand next to Bac Ba and open dialogue
	game.player.global_position = Vector2(13 * 64, 9.6 * 64)
	await _frames(10)
	game._on_action_pressed()
	await _frames(10)
	await _shot("03_dialogue")
	game.hud.dialogue.close()
	# fishing lake
	game.player.global_position = Vector2(25 * 64, 21 * 64)
	game.camera.snap_to_target()
	await _frames(20)
	await _shot("04_lake")
	# travel to city via the portal
	game.player.global_position = Vector2(39.3 * 64, 14 * 64)
	game.player.debug_input_vector = Vector2.RIGHT
	await _frames(70)
	game.player.debug_input_vector = Vector2.ZERO
	await _frames(40)
	await _shot("05_city_arrival")
	game.player.global_position = Vector2(24 * 64, 14.5 * 64)
	game.camera.snap_to_target()
	game.camera.set_zoom_level(0.7)
	await _frames(20)
	await _shot("06_city_zoomed_out")
	get_tree().quit(0)


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var path := out_dir.path_join(name + ".png")
	img.save_png(path)
	print("saved ", path)
