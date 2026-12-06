class_name PlayerController
extends CharacterBody2D
## Local player. Input sources (priority): virtual joystick / keyboard vector > tap-to-move path.
## Moves with physics collision (move_and_slide) at the configured walk speed.
## In Phase 2 this sends input+sequence to the server and reconciles; position is not authoritative here.

signal arrived

const ARRIVE_EPSILON := 6.0

var speed := 120.0
var avatar: LayeredAvatar
var facing := "down"
var path := PackedVector2Array()
var joystick_vector := Vector2.ZERO       # set by the HUD joystick
var debug_input_vector := Vector2.ZERO    # set by automated tests
var input_enabled := true
var total_distance := 0.0


func _ready() -> void:
	speed = GameConfig.walk_speed()
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = float(GameConfig.client.get("player_collision_radius", 14))
	shape.shape = circle
	add_child(shape)
	avatar = LayeredAvatar.new()
	add_child(avatar)
	avatar.set_appearance(Session.appearance)
	avatar.set_state("idle", facing)


func set_path(points: PackedVector2Array) -> void:
	path = points


func clear_path() -> void:
	path = PackedVector2Array()


func manual_vector() -> Vector2:
	if not input_enabled:
		return Vector2.ZERO
	var v := debug_input_vector
	if v == Vector2.ZERO:
		v = joystick_vector
	if v == Vector2.ZERO:
		v = Input.get_vector("move_left", "move_right", "move_up", "move_down")
	return v.limit_length(1.0)


func _physics_process(_delta: float) -> void:
	var dir := manual_vector()
	if dir != Vector2.ZERO:
		clear_path()
	elif path.size() > 0 and input_enabled:
		var to_target := path[0] - global_position
		if to_target.length() <= ARRIVE_EPSILON:
			path.remove_at(0)
			if path.is_empty():
				arrived.emit()
			dir = Vector2.ZERO if path.is_empty() else (path[0] - global_position).normalized()
		else:
			dir = to_target.normalized()
	var before := global_position
	velocity = dir * speed
	move_and_slide()
	total_distance += before.distance_to(global_position)
	if path.size() > 0 and get_slide_collision_count() > 0 and global_position.distance_to(before) < 0.5:
		clear_path()  # stuck against something dynamic; give up rather than jitter
	_update_animation(dir)


func _update_animation(dir: Vector2) -> void:
	if dir.length() > 0.05:
		if absf(dir.x) > absf(dir.y) * 1.05:
			facing = "right" if dir.x > 0 else "left"
		else:
			facing = "down" if dir.y > 0 else "up"
		avatar.set_state("walk", facing)
	else:
		avatar.set_state("idle", facing)


func face_towards(p: Vector2) -> void:
	var d := p - global_position
	if d.length() < 1:
		return
	if absf(d.x) > absf(d.y):
		facing = "right" if d.x > 0 else "left"
	else:
		facing = "down" if d.y > 0 else "up"
	avatar.set_state("idle", facing)
