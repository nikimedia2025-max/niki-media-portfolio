class_name WorldMap
extends Node2D
## Builds one scene (map) entirely from maps.json + props.json + asset_manifest.json.
## Layering: Ground (tiles + flat decals) < Entities (Y-sorted by foot anchor) .
## Collision footprints are separate from visible art and come from config.

var map_id := ""
var data: Dictionary = {}
var bounds := Rect2()
var entities: Node2D
var nav := NavGrid.new()
var solid_rects: Array = []      # Rect2, used by physics, nav and minimap
var npc_nodes: Array = []        # WorldNpc
var portals: Array = []          # {id, rect: Rect2, data}


func build(id: String) -> bool:
	map_id = id
	data = GameConfig.maps.get(id, {})
	if data.is_empty():
		push_error("[WorldMap] unknown map " + id)
		return false
	name = "Map_" + id
	var b: Array = data.bounds
	bounds = Rect2(b[0], b[1], b[2], b[3])
	_build_ground()
	entities = Node2D.new()
	entities.name = "Entities"
	entities.y_sort_enabled = true
	add_child(entities)
	_build_props()
	_build_collision()
	_build_npcs()
	_build_portals()
	nav.build(bounds, solid_rects, int(GameConfig.client.get("navigation", {}).get("cell_size", 32)),
		float(GameConfig.client.get("player_collision_radius", 14)))
	return true


func spawn_point(spawn_id: String) -> Vector2:
	for sp in data.get("spawn_points", []):
		if sp.id == spawn_id:
			return Vector2(sp.pos[0], sp.pos[1])
	var first: Array = data.spawn_points[0].pos
	return Vector2(first[0], first[1])


func portal_containing(p: Vector2) -> Dictionary:
	for portal in portals:
		if (portal.rect as Rect2).has_point(p):
			return portal
	return {}


func npc_at_point(p: Vector2) -> WorldNpc:
	for n in npc_nodes:
		if (n as WorldNpc).hit_rect().has_point(p):
			return n
	return null


## Nearest NPC whose interaction radius contains `p` (or null).
func nearest_npc_in_range(p: Vector2) -> WorldNpc:
	var best: WorldNpc = null
	var best_d := INF
	for n in npc_nodes:
		var d: float = (n as WorldNpc).position.distance_to(p)
		if d <= n.interaction_radius() and d < best_d:
			best = n
			best_d = d
	return best


func _tile_texture(tile: String) -> Texture2D:
	var meta := GameConfig.asset("ground." + tile)
	if meta.is_empty():
		push_warning("[WorldMap] missing ground tile " + tile)
		return null
	return load(meta.path)


func _region_sprite(tex: Texture2D, rect: Rect2) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tex
	s.centered = false
	s.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	s.region_enabled = true
	s.region_rect = Rect2(rect.position, rect.size)  # world-aligned so tiles line up across regions
	s.position = rect.position
	return s


func _build_ground() -> void:
	var ground := Node2D.new()
	ground.name = "Ground"
	ground.z_index = -10
	add_child(ground)
	var g: Dictionary = data.get("ground", {})
	ground.add_child(_region_sprite(_tile_texture(g.get("base", "grass")), bounds))
	for region in g.get("regions", []):
		var r: Array = region.rect
		ground.add_child(_region_sprite(_tile_texture(region.tile), Rect2(r[0], r[1], r[2], r[3])))
	# flat decals (farm plots, dock, crosswalks...) are drawn on the ground, centred on pos
	for placed in data.get("props", []):
		var pt: Dictionary = GameConfig.props.get(placed.type, {})
		if pt.get("layer") != "ground":
			continue
		var s := _prop_sprite(pt, placed)
		if s:
			ground.add_child(s)


func _prop_sprite(pt: Dictionary, placed: Dictionary) -> Sprite2D:
	var meta := GameConfig.asset(pt.get("asset_id", ""))
	if meta.is_empty():
		return null
	var s := Sprite2D.new()
	s.name = placed.get("id", pt.id)
	s.texture = load(meta.path)
	s.centered = false
	var anchor: Array = meta.get("anchor", [0, 0])
	s.offset = Vector2(-anchor[0], -anchor[1])
	s.position = Vector2(placed.pos[0], placed.pos[1])
	return s


func _build_props() -> void:
	for placed in data.get("props", []):
		var pt: Dictionary = GameConfig.props.get(placed.type, {})
		if pt.get("layer") != "object":
			continue
		var s := _prop_sprite(pt, placed)
		if s:
			entities.add_child(s)  # Y-sorted by foot anchor (node position)
		var fp = pt.get("footprint")
		if fp is Array and fp.size() == 4:
			solid_rects.append(Rect2(placed.pos[0] + fp[0], placed.pos[1] + fp[1], fp[2], fp[3]))


func _build_collision() -> void:
	for c in data.get("collision", []):
		var r: Array = c.rect
		solid_rects.append(Rect2(r[0], r[1], r[2], r[3]))
	var body := StaticBody2D.new()
	body.name = "Collision"
	add_child(body)
	for r in solid_rects:
		_add_rect_shape(body, r)
	# invisible walls just outside the bounds
	var t := 64.0
	for wall in [Rect2(bounds.position.x - t, bounds.position.y - t, bounds.size.x + 2 * t, t),
			Rect2(bounds.position.x - t, bounds.end.y, bounds.size.x + 2 * t, t),
			Rect2(bounds.position.x - t, bounds.position.y, t, bounds.size.y),
			Rect2(bounds.end.x, bounds.position.y, t, bounds.size.y)]:
		_add_rect_shape(body, wall)


func _add_rect_shape(body: StaticBody2D, r: Rect2) -> void:
	var cs := CollisionShape2D.new()
	var shape := RectangleShape2D.new()
	shape.size = r.size
	cs.shape = shape
	cs.position = r.get_center()
	body.add_child(cs)


func _build_npcs() -> void:
	for placed in data.get("npcs", []):
		var n := WorldNpc.new()
		entities.add_child(n)
		n.setup(placed)
		npc_nodes.append(n)
		solid_rects.append(Rect2(n.position - Vector2(14, 14), Vector2(28, 28)))


func _build_portals() -> void:
	for p in data.get("portals", []):
		var r: Array = p.rect
		portals.append({"id": p.id, "rect": Rect2(r[0], r[1], r[2], r[3]), "data": p})
