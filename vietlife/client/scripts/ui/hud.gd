class_name Hud
extends CanvasLayer
## Gameplay HUD built from code (vector UI). Respects the device safe area.
## Layout: profile (top-left), map name + minimap + zoom (top-right), joystick (bottom-left),
## contextual action + menu buttons (bottom-right), dialogue (bottom-centre), toast (top-centre).

signal action_pressed
signal zoom_pressed(steps: int)

var root: MarginContainer
var joystick: VirtualJoystick
var dialogue: DialogueBox
var minimap: Minimap
var action_button: Button
var action_cluster: Control
var map_label: Label
var xu_button: Button
var class_label: Label
var level_label: Label
var reputation_label: Label
var name_label: Label
var toast_label: Label
var fade: ColorRect
var portrait_avatar: LayeredAvatar
var simulated_insets := Vector4.ZERO   # left, top, right, bottom (for testing notches on desktop)
var _toast_tween: Tween


func _ready() -> void:
	layer = 10
	root = MarginContainer.new()
	root.name = "SafeArea"
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = _build_theme()
	add_child(root)
	var layer_root := Control.new()
	layer_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(layer_root)

	layer_root.add_child(_build_profile())
	layer_root.add_child(_build_map_panel())
	_build_joystick(layer_root)
	action_cluster = _build_action_cluster()
	layer_root.add_child(action_cluster)

	dialogue = DialogueBox.new()
	dialogue.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	dialogue.grow_horizontal = Control.GROW_DIRECTION_BOTH
	dialogue.grow_vertical = Control.GROW_DIRECTION_BEGIN
	dialogue.offset_bottom = -12
	layer_root.add_child(dialogue)

	toast_label = Label.new()
	toast_label.set_anchors_preset(Control.PRESET_CENTER_TOP)
	toast_label.grow_horizontal = Control.GROW_DIRECTION_BOTH
	toast_label.offset_top = 70
	toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast_label.add_theme_color_override("font_color", Color(1, 1, 1))
	toast_label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	toast_label.add_theme_constant_override("outline_size", 6)
	toast_label.modulate.a = 0
	toast_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer_root.add_child(toast_label)

	var watermark := Label.new()
	watermark.text = Loc.t("ui.placeholder_watermark")
	watermark.set_anchors_preset(Control.PRESET_CENTER_TOP)
	watermark.grow_horizontal = Control.GROW_DIRECTION_BOTH
	watermark.offset_top = 4
	watermark.add_theme_font_size_override("font_size", 13)
	watermark.add_theme_color_override("font_color", Color(1, 1, 1, 0.75))
	watermark.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	watermark.add_theme_constant_override("outline_size", 4)
	watermark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer_root.add_child(watermark)

	fade = ColorRect.new()
	fade.color = Color(0.05, 0.05, 0.08, 0)
	fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fade)

	get_viewport().size_changed.connect(apply_safe_area)
	apply_safe_area()
	refresh_profile()
	EventBus.toast_requested.connect(show_toast)


func _build_theme() -> Theme:
	var t := Theme.new()
	var ui: Dictionary = GameConfig.client.get("ui", {})
	t.default_font_size = int(float(ui.get("base_font_size", 18)) * float(ui.get("font_scale", 1.0)))
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.16, 0.2, 0.24, 0.82)
	normal.set_corner_radius_all(14)
	normal.set_content_margin_all(10)
	normal.border_color = Color(1, 1, 1, 0.35)
	normal.set_border_width_all(2)
	var hover := normal.duplicate()
	hover.bg_color = Color(0.22, 0.28, 0.33, 0.9)
	var pressed := normal.duplicate()
	pressed.bg_color = Color(0.85, 0.55, 0.2, 0.95)
	t.set_stylebox("normal", "Button", normal)
	t.set_stylebox("hover", "Button", hover)
	t.set_stylebox("pressed", "Button", pressed)
	t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	t.set_color("font_color", "Button", Color(1, 1, 1))
	t.set_color("font_color", "Label", Color(1, 1, 1))
	var panel := StyleBoxFlat.new()
	panel.bg_color = Color(0.1, 0.13, 0.16, 0.72)
	panel.set_corner_radius_all(16)
	panel.set_content_margin_all(10)
	t.set_stylebox("panel", "PanelContainer", panel)
	return t


func _build_profile() -> Control:
	var panel := PanelContainer.new()
	panel.name = "Profile"
	panel.position = Vector2(12, 12)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 10)
	panel.add_child(h)
	var portrait := Panel.new()
	portrait.custom_minimum_size = Vector2(72, 72)
	portrait.clip_contents = true
	var ps := StyleBoxFlat.new()
	ps.bg_color = Color(0.93, 0.86, 0.72)
	ps.set_corner_radius_all(36)
	portrait.add_theme_stylebox_override("panel", ps)
	portrait_avatar = LayeredAvatar.new()
	portrait_avatar.scale = Vector2(0.62, 0.62)
	portrait_avatar.position = Vector2(36, 36 + 140 * 0.62)
	portrait.add_child(portrait_avatar)
	h.add_child(portrait)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 2)
	h.add_child(v)
	var row := HBoxContainer.new()
	name_label = Label.new()
	name_label.add_theme_font_size_override("font_size", 20)
	level_label = Label.new()
	level_label.add_theme_color_override("font_color", Color(1, 0.85, 0.4))
	row.add_child(name_label)
	row.add_child(level_label)
	row.add_theme_constant_override("separation", 10)
	v.add_child(row)
	xu_button = Button.new()
	xu_button.flat = false
	xu_button.custom_minimum_size = Vector2(0, 40)
	xu_button.pressed.connect(_on_xu_pressed)
	v.add_child(xu_button)
	var row2 := HBoxContainer.new()
	row2.add_theme_constant_override("separation", 12)
	reputation_label = Label.new()
	reputation_label.add_theme_font_size_override("font_size", 15)
	class_label = Label.new()
	class_label.add_theme_font_size_override("font_size", 15)
	class_label.add_theme_color_override("font_color", Color(0.75, 0.95, 0.8))
	row2.add_child(reputation_label)
	row2.add_child(class_label)
	v.add_child(row2)
	return panel


func _build_map_panel() -> Control:
	var panel := PanelContainer.new()
	panel.name = "MapPanel"
	panel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	panel.offset_right = -12
	panel.offset_top = 12
	var v := VBoxContainer.new()
	panel.add_child(v)
	var top := HBoxContainer.new()
	map_label = Label.new()
	map_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(map_label)
	for z in [[-1, "ui.zoom_out"], [1, "ui.zoom_in"]]:
		var b := Button.new()
		b.text = Loc.t(z[1])
		b.custom_minimum_size = Vector2(44, 44)
		b.pressed.connect(func(): zoom_pressed.emit(z[0]))
		top.add_child(b)
	v.add_child(top)
	minimap = Minimap.new()
	v.add_child(minimap)
	return panel


func _build_joystick(parent: Control) -> void:
	joystick = VirtualJoystick.new()
	joystick.configure(float(GameConfig.client.get("ui", {}).get("joystick_radius", 80)))
	joystick.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	joystick.grow_vertical = Control.GROW_DIRECTION_BEGIN
	joystick.offset_left = 24
	joystick.offset_bottom = -24
	joystick.offset_top = -24 - joystick.size.y
	joystick.offset_right = 24 + joystick.size.x
	parent.add_child(joystick)


func _build_action_cluster() -> Control:
	var box := VBoxContainer.new()
	box.name = "ActionCluster"
	box.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	box.offset_right = -20
	box.offset_bottom = -20
	box.alignment = BoxContainer.ALIGNMENT_END
	box.add_theme_constant_override("separation", 10)
	var size := float(GameConfig.client.get("ui", {}).get("action_button_size", 120))
	action_button = Button.new()
	action_button.custom_minimum_size = Vector2(size * 1.5, size * 0.6)
	action_button.size_flags_horizontal = Control.SIZE_SHRINK_END
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.86, 0.45, 0.18, 0.95)
	st.set_corner_radius_all(int(size * 0.3))
	st.border_color = Color(1, 0.93, 0.8)
	st.set_border_width_all(3)
	action_button.add_theme_stylebox_override("normal", st)
	action_button.add_theme_font_size_override("font_size", 20)
	action_button.pressed.connect(func(): action_pressed.emit())
	action_button.visible = false
	box.add_child(action_button)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	for spec in [["ui.btn.inventory", "3"], ["ui.btn.chat", "2"], ["ui.btn.emote", "2"], ["ui.btn.menu", "5"]]:
		var b := Button.new()
		b.text = Loc.t(spec[0])
		b.custom_minimum_size = Vector2(0, 48)
		b.pressed.connect(func(): show_toast(Loc.t("ui.coming_phase", {"phase": spec[1]})))
		row.add_child(b)
	box.add_child(row)
	return box


func refresh_profile() -> void:
	name_label.text = Session.display_name
	level_label.text = Loc.t("ui.level", {"level": Session.level})
	xu_button.text = Loc.t("ui.xu_short", {"value": Money.format_short(Session.wallet_xu_display)})
	reputation_label.text = Loc.t("ui.reputation", {"value": Session.reputation})
	var tier := SocialClass.rank_for(GameConfig.social_classes, Session.wallet_xu_display)
	class_label.text = Loc.t(tier.get("name_key", ""))
	portrait_avatar.set_appearance(Session.appearance)


func set_map(world_map: WorldMap, player: Node2D) -> void:
	map_label.text = Loc.t(world_map.data.get("name_key", world_map.map_id))
	minimap.world_map = world_map
	minimap.player = player


## Hides movement/action controls while a modal panel (dialogue) is open.
func set_controls_visible(v: bool) -> void:
	joystick.visible = v
	action_cluster.visible = v


func set_action(label: String) -> void:
	action_button.text = label
	action_button.visible = label != ""


func show_toast(text: String) -> void:
	toast_label.text = text
	if _toast_tween:
		_toast_tween.kill()
	_toast_tween = create_tween()
	toast_label.modulate.a = 1.0
	_toast_tween.tween_interval(2.2)
	_toast_tween.tween_property(toast_label, "modulate:a", 0.0, 0.5)


func fade_to(alpha: float, duration: float) -> Tween:
	var tw := create_tween()
	tw.tween_property(fade, "color:a", alpha, duration)
	return tw


func _on_xu_pressed() -> void:
	show_toast(Loc.t("ui.xu_exact", {"value": Money.format_exact(Session.wallet_xu_display)}) + "\n" + Loc.t("ui.offline_balance_note"))


## Applies device safe-area insets (notches, rounded corners) as margins in canvas units.
func apply_safe_area() -> void:
	var insets := simulated_insets
	if OS.has_feature("mobile"):
		var win := Vector2(DisplayServer.window_get_size())
		var safe := Rect2(DisplayServer.get_display_safe_area())
		if win.x > 0 and win.y > 0 and safe.size.x > 0:
			var vp := get_viewport().get_visible_rect().size
			var k := vp / win
			insets = Vector4(safe.position.x * k.x, safe.position.y * k.y,
				(win.x - safe.end.x) * k.x, (win.y - safe.end.y) * k.y)
	root.add_theme_constant_override("margin_left", int(insets.x))
	root.add_theme_constant_override("margin_top", int(insets.y))
	root.add_theme_constant_override("margin_right", int(insets.z))
	root.add_theme_constant_override("margin_bottom", int(insets.w))
