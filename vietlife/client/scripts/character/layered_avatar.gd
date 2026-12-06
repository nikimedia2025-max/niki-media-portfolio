class_name LayeredAvatar
extends Node2D
## Data-driven layered avatar. Node origin = foot pivot. Each slot is a Sprite2D sharing the
## same sheet layout (12 columns: idle 0-3, walk 4-11; rows per direction). Slot order and
## per-direction occlusion overrides come from data/avatar_layers.json; equipment -> layer assets
## and tint rules come from items.json + asset_manifest.json. Swapping art = swapping manifest paths.

const DIRS := ["down", "left", "right", "up"]
const TINT_SHADER := preload("res://shaders/avatar_tint.gdshader")

var direction := "down"
var animation := "idle"
var _frame := 0
var _frame_time := 0.0
var _slots: Dictionary = {}       # slot -> Sprite2D
var _anim_meta: Dictionary = {}   # anim -> {start, frames, fps}
var _order: Array = []


func _init() -> void:
	_order = GameConfig.avatar_layers.get("order", [])
	for slot in _order:
		var s := Sprite2D.new()
		s.name = slot
		s.centered = false
		s.visible = false
		add_child(s)
		_slots[slot] = s
	var display_scale := float(GameConfig.client.get("avatar_display_scale", 0.5))
	scale = Vector2(display_scale, display_scale)


## appearance = {skin_tone, equipment{slot: item_id}, dyes{equip_slot: "#hex"}}
func set_appearance(appearance: Dictionary) -> void:
	var assigned := {}  # layer slot -> {asset_id, tint}
	var defaults: Dictionary = GameConfig.avatar_layers.get("default_slot_assets", {})
	for slot in defaults:
		assigned[slot] = {"asset": defaults[slot], "color": null}
	var hidden := {}
	var skin := Color(appearance.get("skin_tone", "#e2b08a"))
	var dyes: Dictionary = appearance.get("dyes", {})
	var equipment: Dictionary = appearance.get("equipment", {})
	for equip_slot in equipment:
		var item: Dictionary = GameConfig.items.get(equipment[equip_slot], {})
		if item.is_empty():
			push_warning("[Avatar] unknown item %s" % equipment[equip_slot])
			continue
		for h in item.get("hides_slots", []):
			hidden[h] = true
		var layer_assets: Dictionary = item.get("layer_assets", {})
		for layer_slot in layer_assets:
			var aid: String = layer_assets[layer_slot]
			var meta := GameConfig.asset(aid)
			var color = null  # null = untinted layer (drawn as authored)
			match meta.get("tint"):
				"skin":
					color = skin
				"dye":
					color = Color(dyes.get(equip_slot, "#ffffff"))
			assigned[layer_slot] = {"asset": aid, "color": color}
	for slot in _slots:
		var sprite: Sprite2D = _slots[slot]
		if assigned.has(slot) and not hidden.has(slot):
			_apply_layer(sprite, assigned[slot].asset, assigned[slot].color)
		else:
			sprite.visible = false
			sprite.texture = null
	_apply_direction_order()
	_update_frame()


func _apply_layer(sprite: Sprite2D, asset_id: String, color) -> void:
	var meta := GameConfig.asset(asset_id)
	if meta.is_empty():
		push_warning("[Avatar] missing asset %s" % asset_id)
		sprite.visible = false
		return
	sprite.texture = load(meta.path)
	sprite.hframes = int(meta.get("hframes", 1))
	sprite.vframes = int(meta.get("vframes", 1))
	var anchor: Array = meta.get("anchor", [0, 0])
	sprite.offset = Vector2(-anchor[0], -anchor[1])
	if color == null:
		sprite.material = null
	else:
		var mat := sprite.material as ShaderMaterial
		if mat == null:
			mat = ShaderMaterial.new()
			mat.shader = TINT_SHADER
			sprite.material = mat
		mat.set_shader_parameter("tint", color)
		mat.set_shader_parameter("base_level", float(meta.get("tint_base_level", 1.0)))
	sprite.visible = true
	if _anim_meta.is_empty():
		_anim_meta = meta.get("animations", {})


func set_state(new_anim: String, new_direction: String) -> void:
	if new_direction != direction and new_direction in DIRS:
		direction = new_direction
		_apply_direction_order()
	if new_anim != animation:
		animation = new_anim
		_frame = 0
		_frame_time = 0.0
	_update_frame()


func _process(delta: float) -> void:
	var meta: Dictionary = _anim_meta.get(animation, {})
	if meta.is_empty():
		return
	_frame_time += delta
	var step := 1.0 / float(meta.get("fps", 8))
	if _frame_time >= step:
		_frame_time = fmod(_frame_time, step)
		_frame = (_frame + 1) % int(meta.get("frames", 1))
		_update_frame()


func _update_frame() -> void:
	var meta: Dictionary = _anim_meta.get(animation, {"start": 0, "frames": 1})
	var row := int(GameConfig.avatar_layers.get("direction_rows", {}).get(direction, 0))
	var col: int = int(meta.get("start", 0)) + (_frame % maxi(1, int(meta.get("frames", 1))))
	for slot in _slots:
		var sprite: Sprite2D = _slots[slot]
		if sprite.visible:
			sprite.frame_coords = Vector2i(col, row)


func _apply_direction_order() -> void:
	var order: Array = _order.duplicate()
	var overrides: Dictionary = GameConfig.avatar_layers.get("direction_overrides", {}).get(direction, {})
	for pair in overrides.get("move_after", []):
		var moving: String = pair[0]
		var anchor_slot: String = pair[1]
		if moving in order and anchor_slot in order:
			order.erase(moving)
			order.insert(order.find(anchor_slot) + 1, moving)
	for i in order.size():
		move_child(_slots[order[i]], i)


## Tint colour of a slot (null when the layer is drawn untinted).
func slot_tint(slot: String):
	var sprite: Sprite2D = _slots.get(slot)
	if sprite == null or sprite.material == null:
		return null
	return (sprite.material as ShaderMaterial).get_shader_parameter("tint")


## Debug/test helper: which slots are currently drawn, back-to-front.
func visible_slot_order() -> Array:
	var out := []
	for child in get_children():
		if child is Sprite2D and child.visible:
			out.append(String(child.name))
	return out
