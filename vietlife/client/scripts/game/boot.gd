extends Control
## Splash / boot screen: verifies configuration then enters the game. Shows a clear error state
## instead of starting with broken data.

const GAME_SCENE := "res://scenes/game.tscn"


func _ready() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.13, 0.27, 0.22)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER)
	v.grow_horizontal = Control.GROW_DIRECTION_BOTH
	v.grow_vertical = Control.GROW_DIRECTION_BOTH
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(v)
	var title := Label.new()
	title.text = Loc.t("ui.app_title")
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 64)
	title.add_theme_color_override("font_color", Color(1, 0.9, 0.6))
	v.add_child(title)
	var status := Label.new()
	status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status.custom_minimum_size = Vector2(800, 0)
	status.add_theme_font_size_override("font_size", 20)
	v.add_child(status)
	if not GameConfig.is_valid:
		status.text = Loc.t("ui.error.config") + "\n" + "\n".join(GameConfig.errors.slice(0, 5))
		status.add_theme_color_override("font_color", Color(1, 0.6, 0.55))
		return
	status.text = Loc.t("ui.loading")
	await get_tree().create_timer(0.6).timeout
	get_tree().change_scene_to_file(GAME_SCENE)
