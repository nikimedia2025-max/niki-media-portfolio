class_name DialogueBox
extends PanelContainer
## NPC dialogue panel. Content is keys only; text comes from the localization catalog.

signal option_chosen(option: Dictionary)
signal closed

var npc_id := ""
var _name_label: Label
var _text_label: Label
var _options: VBoxContainer


func _init() -> void:
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.99, 0.96, 0.89, 0.97)
	style.border_color = Color(0.55, 0.38, 0.22)
	style.set_border_width_all(3)
	style.set_corner_radius_all(16)
	style.content_margin_left = 22
	style.content_margin_right = 22
	style.content_margin_top = 14
	style.content_margin_bottom = 16
	style.shadow_color = Color(0, 0, 0, 0.25)
	style.shadow_size = 8
	add_theme_stylebox_override("panel", style)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	add_child(v)
	_name_label = Label.new()
	_name_label.add_theme_color_override("font_color", Color(0.55, 0.25, 0.12))
	_name_label.add_theme_font_size_override("font_size", 20)
	v.add_child(_name_label)
	_text_label = Label.new()
	_text_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text_label.add_theme_color_override("font_color", Color(0.18, 0.14, 0.1))
	_text_label.custom_minimum_size = Vector2(640, 0)
	v.add_child(_text_label)
	_options = VBoxContainer.new()
	_options.add_theme_constant_override("separation", 6)
	v.add_child(_options)


func open(id: String) -> void:
	npc_id = id
	var def: Dictionary = GameConfig.npcs.get(id, {})
	_name_label.text = Loc.t(def.get("name_key", id))
	show_node("start")
	visible = true


func show_node(node_id: String) -> void:
	var nodes: Dictionary = GameConfig.npcs.get(npc_id, {}).get("dialogue", {})
	var node: Dictionary = nodes.get(node_id, {})
	if node.is_empty():
		close()
		return
	_text_label.text = Loc.t(node.get("text_key", ""))
	for c in _options.get_children():
		c.queue_free()
	for opt in node.get("options", []):
		var b := Button.new()
		b.text = "▸ " + Loc.t(opt.get("text_key", ""))
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 48)  # touch target
		b.pressed.connect(_on_option.bind(opt))
		_options.add_child(b)


func _on_option(opt: Dictionary) -> void:
	if opt.has("next"):
		show_node(opt.next)
	else:
		option_chosen.emit(opt)
		if opt.get("end", false) or opt.has("action"):
			close()


func close() -> void:
	if visible:
		visible = false
		closed.emit()


func current_option_count() -> int:
	return _options.get_child_count()
