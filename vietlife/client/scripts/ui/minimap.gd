class_name Minimap
extends Control
## Vector minimap drawn from map config: ground regions, solids, portals, NPCs and the player.

const TILE_COLORS := {
	"grass": Color("#7fb35a"), "dirt": Color("#c9a575"), "paddy": Color("#86b8a0"), "water": Color("#4f9bc7"),
	"sidewalk": Color("#e6dcc8"), "asphalt": Color("#5b6066"), "plaza": Color("#d8c3a3"),
}

var world_map: WorldMap
var player: Node2D
var _accum := 0.0


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(220, 154)
	clip_contents = true


func _process(delta: float) -> void:
	_accum += delta
	if _accum > 0.1:
		_accum = 0.0
		queue_redraw()


func _to_mini(p: Vector2) -> Vector2:
	var b := world_map.bounds
	var s := minf(size.x / b.size.x, size.y / b.size.y)
	var off := (size - b.size * s) * 0.5
	return off + (p - b.position) * s


func _rect_to_mini(r: Rect2) -> Rect2:
	var a := _to_mini(r.position)
	var b := _to_mini(r.end)
	return Rect2(a, b - a)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.35))
	if world_map == null:
		return
	var g: Dictionary = world_map.data.get("ground", {})
	draw_rect(_rect_to_mini(world_map.bounds), TILE_COLORS.get(g.get("base", "grass"), Color.DIM_GRAY))
	for region in g.get("regions", []):
		var r: Array = region.rect
		draw_rect(_rect_to_mini(Rect2(r[0], r[1], r[2], r[3])), TILE_COLORS.get(region.tile, Color.GRAY))
	for r in world_map.solid_rects:
		draw_rect(_rect_to_mini(r), Color(0.25, 0.2, 0.18, 0.7))
	for p in world_map.portals:
		draw_rect(_rect_to_mini((p.rect as Rect2).grow(24)), Color(1, 0.85, 0.2, 0.95))
	for n in world_map.npc_nodes:
		draw_circle(_to_mini(n.position), 3.0, Color(0.95, 0.95, 1))
	if player:
		draw_circle(_to_mini(player.global_position), 4.5, Color(0.9, 0.15, 0.15))
		draw_arc(_to_mini(player.global_position), 6.0, 0, TAU, 20, Color.WHITE, 1.5, true)
	draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.7), false, 2.0)
