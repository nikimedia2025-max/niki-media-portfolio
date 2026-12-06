class_name NavGrid
extends RefCounted
## Grid navigation for tap-to-move, built from the same collision rects the physics uses
## (inflated by the player radius so paths never hug walls).

var grid := AStarGrid2D.new()
var cell := 32
var origin := Vector2.ZERO


func build(bounds: Rect2, solids: Array, cell_size: int, inflate: float) -> void:
	cell = cell_size
	origin = bounds.position
	grid.region = Rect2i(0, 0, int(ceil(bounds.size.x / cell)), int(ceil(bounds.size.y / cell)))
	grid.cell_size = Vector2(cell, cell)
	grid.offset = origin + Vector2(cell, cell) * 0.5
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	grid.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	grid.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	grid.update()
	for r in solids:
		var grown: Rect2 = (r as Rect2).grow(inflate)
		var c0 := world_to_cell(grown.position)
		var c1 := world_to_cell(grown.end)
		for y in range(c0.y, c1.y + 1):
			for x in range(c0.x, c1.x + 1):
				var c := Vector2i(x, y)
				if grid.is_in_boundsv(c):
					var cell_rect := Rect2(origin + Vector2(c) * cell, Vector2(cell, cell))
					if cell_rect.intersects(grown):
						grid.set_point_solid(c, true)
	# keep a one-cell margin at the map edge unwalkable
	for x in range(grid.region.size.x):
		grid.set_point_solid(Vector2i(x, 0), true)
		grid.set_point_solid(Vector2i(x, grid.region.size.y - 1), true)
	for y in range(grid.region.size.y):
		grid.set_point_solid(Vector2i(0, y), true)
		grid.set_point_solid(Vector2i(grid.region.size.x - 1, y), true)


func world_to_cell(p: Vector2) -> Vector2i:
	return Vector2i(floori((p.x - origin.x) / cell), floori((p.y - origin.y) / cell))


func cell_to_world(c: Vector2i) -> Vector2:
	return origin + (Vector2(c) + Vector2(0.5, 0.5)) * cell


func is_walkable(p: Vector2) -> bool:
	var c := world_to_cell(p)
	return grid.is_in_boundsv(c) and not grid.is_point_solid(c)


## Nearest walkable cell to `p` (spiral search), or (-1,-1) if none within max_radius cells.
func nearest_walkable_cell(p: Vector2, max_radius: int = 12) -> Vector2i:
	var c := world_to_cell(p)
	if grid.is_in_boundsv(c) and not grid.is_point_solid(c):
		return c
	var best := Vector2i(-1, -1)
	var best_d := INF
	for r in range(1, max_radius + 1):
		for y in range(c.y - r, c.y + r + 1):
			for x in range(c.x - r, c.x + r + 1):
				if abs(x - c.x) != r and abs(y - c.y) != r:
					continue
				var q := Vector2i(x, y)
				if grid.is_in_boundsv(q) and not grid.is_point_solid(q):
					var d := cell_to_world(q).distance_squared_to(p)
					if d < best_d:
						best_d = d
						best = q
		if best.x >= 0:
			return best
	return best


## World-space path from `from` to (nearest walkable point of) `to`. Empty if unreachable.
func find_path(from: Vector2, to: Vector2) -> PackedVector2Array:
	var a := nearest_walkable_cell(from, 3)
	var b := nearest_walkable_cell(to)
	if a.x < 0 or b.x < 0:
		return PackedVector2Array()
	var cells := grid.get_id_path(a, b)
	var out := PackedVector2Array()
	for i in range(1, cells.size()):
		out.append(cell_to_world(cells[i]))
	if out.size() > 0 and is_walkable(to) and b == world_to_cell(to):
		out[out.size() - 1] = to
	return _simplify(out)


## Drops collinear waypoints so movement looks smooth.
func _simplify(points: PackedVector2Array) -> PackedVector2Array:
	if points.size() < 3:
		return points
	var out := PackedVector2Array([points[0]])
	for i in range(1, points.size() - 1):
		var d1 := (points[i] - out[out.size() - 1]).normalized()
		var d2 := (points[i + 1] - points[i]).normalized()
		if d1.distance_to(d2) > 0.01:
			out.append(points[i])
	out.append(points[points.size() - 1])
	return out
