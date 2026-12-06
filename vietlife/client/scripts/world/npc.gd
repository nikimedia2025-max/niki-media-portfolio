class_name WorldNpc
extends Node2D
## A placed NPC: layered avatar + small foot collider + floating name. Origin = foot anchor.

var npc_id := ""
var definition: Dictionary = {}
var avatar: LayeredAvatar


func setup(placed: Dictionary) -> void:
	npc_id = placed.npc_id
	definition = GameConfig.npcs.get(npc_id, {})
	name = "npc_" + npc_id
	position = Vector2(placed.pos[0], placed.pos[1])
	avatar = LayeredAvatar.new()
	add_child(avatar)
	avatar.set_appearance(definition.get("appearance", {}))
	avatar.set_state("idle", placed.get("facing", "down"))

	var body := StaticBody2D.new()
	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 14
	shape.shape = circle
	body.add_child(shape)
	add_child(body)

	var label := Label.new()
	label.text = Loc.t(definition.get("name_key", npc_id))
	var ls := LabelSettings.new()
	ls.font_size = 16
	ls.font_color = Color(1, 0.97, 0.85)
	ls.outline_size = 5
	ls.outline_color = Color(0.15, 0.1, 0.08, 0.9)
	label.label_settings = ls
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.size = Vector2(220, 24)
	label.position = Vector2(-110, -_figure_height() - 30)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)


func interaction_radius() -> float:
	return float(definition.get("interaction_radius", 100))


## Rough clickable area around the visible body (for tap-to-talk).
func hit_rect() -> Rect2:
	var h := _figure_height()
	return Rect2(position + Vector2(-34, -h), Vector2(68, h + 8))


## Height of the drawn figure above the foot pivot (head top ~ 184 px in the 256 px frame, hat ~ 212).
func _figure_height() -> float:
	var scale_ := float(GameConfig.client.get("avatar_display_scale", 0.6))
	var has_hat: bool = definition.get("appearance", {}).get("equipment", {}).has("hat")
	return (212.0 if has_hat else 186.0) * scale_
