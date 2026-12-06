class_name VirtualJoystick
extends Control
## Multi-touch friendly virtual joystick (drawn as vector shapes, no textures).
## Tracks one touch index so another finger can tap buttons / the world at the same time.

signal vector_changed(v: Vector2)

var radius := 80.0
var knob_radius := 34.0
var dead_zone := 0.12
var value := Vector2.ZERO
var _touch_index := -1
var _knob := Vector2.ZERO


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP


func configure(r: float) -> void:
	radius = r
	knob_radius = r * 0.42
	custom_minimum_size = Vector2(r * 2 + 24, r * 2 + 24)
	size = custom_minimum_size


func _center() -> Vector2:
	return size * 0.5


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event is InputEventScreenTouch:
		var local: Vector2 = get_global_transform_with_canvas().affine_inverse() * event.position
		if event.pressed and _touch_index == -1 and local.distance_to(_center()) <= radius + 24:
			_touch_index = event.index
			_update(local)
			get_viewport().set_input_as_handled()
		elif not event.pressed and event.index == _touch_index:
			_touch_index = -1
			_set_value(Vector2.ZERO)
			_knob = Vector2.ZERO
			queue_redraw()
			get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag and event.index == _touch_index:
		_update(get_global_transform_with_canvas().affine_inverse() * event.position)
		get_viewport().set_input_as_handled()


func _update(local: Vector2) -> void:
	var off := (local - _center()).limit_length(radius)
	_knob = off
	var v := off / radius
	_set_value(Vector2.ZERO if v.length() < dead_zone else v)
	queue_redraw()


func _set_value(v: Vector2) -> void:
	if v != value:
		value = v
		vector_changed.emit(v)


func is_active() -> bool:
	return _touch_index != -1


func _draw() -> void:
	var c := _center()
	draw_circle(c, radius, Color(0.08, 0.1, 0.12, 0.28))
	draw_arc(c, radius, 0, TAU, 64, Color(1, 1, 1, 0.55), 3.0, true)
	draw_circle(c + _knob, knob_radius, Color(1, 0.98, 0.92, 0.85 if is_active() else 0.6))
	draw_arc(c + _knob, knob_radius, 0, TAU, 48, Color(0.25, 0.2, 0.15, 0.6), 2.0, true)
