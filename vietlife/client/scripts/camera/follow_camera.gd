class_name FollowCamera
extends Camera2D
## Smooth follow camera clamped to map bounds, with adjustable zoom (buttons, wheel, pinch).

var target: Node2D
var zoom_level := 1.0
var zoom_min := 0.6
var zoom_max := 1.6
var zoom_step := 0.1
var _touches: Dictionary = {}   # index -> position (for pinch)
var _pinch_start_dist := 0.0
var _pinch_start_zoom := 1.0


func _ready() -> void:
	var cfg: Dictionary = GameConfig.client.get("camera", {})
	zoom_min = float(cfg.get("zoom_min", 0.6))
	zoom_max = float(cfg.get("zoom_max", 1.6))
	zoom_step = float(cfg.get("zoom_step", 0.1))
	position_smoothing_enabled = true
	position_smoothing_speed = float(cfg.get("smoothing_speed", 6.0))
	set_zoom_level(float(cfg.get("zoom_default", 1.0)))


func set_bounds(r: Rect2) -> void:
	limit_left = int(r.position.x)
	limit_top = int(r.position.y)
	limit_right = int(r.end.x)
	limit_bottom = int(r.end.y)


func snap_to_target() -> void:
	if target:
		global_position = target.global_position
		reset_smoothing()


func set_zoom_level(z: float) -> void:
	zoom_level = clampf(z, zoom_min, zoom_max)
	zoom = Vector2(zoom_level, zoom_level)


func zoom_by(steps: float) -> void:
	set_zoom_level(zoom_level + steps * zoom_step)


func _process(_delta: float) -> void:
	if target:
		global_position = target.global_position + Vector2(0, -40)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			zoom_by(1)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			zoom_by(-1)
	elif event is InputEventMagnifyGesture:
		set_zoom_level(zoom_level * event.factor)
	elif event is InputEventScreenTouch:
		if event.pressed:
			_touches[event.index] = event.position
		else:
			_touches.erase(event.index)
		if _touches.size() == 2:
			var pts: Array = _touches.values()
			_pinch_start_dist = (pts[0] as Vector2).distance_to(pts[1])
			_pinch_start_zoom = zoom_level
	elif event is InputEventScreenDrag and _touches.has(event.index):
		_touches[event.index] = event.position
		if _touches.size() == 2 and _pinch_start_dist > 10:
			var pts: Array = _touches.values()
			var dist := (pts[0] as Vector2).distance_to(pts[1])
			set_zoom_level(_pinch_start_zoom * dist / _pinch_start_dist)
