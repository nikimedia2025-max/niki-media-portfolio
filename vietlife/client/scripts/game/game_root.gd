class_name GameRoot
extends Node
## Gameplay orchestrator: owns the current WorldMap, the local player, camera and HUD.
## Handles input routing (tap-to-move / tap NPC), interaction targeting, portals and map transitions.
## All world mutations go through LocalWorldService so Phase 2 can swap in the network service.

const TAP_MAX_DRAG := 24.0

var world_container: Node2D
var world_map: WorldMap
var player: PlayerController
var camera: FollowCamera
var hud: Hud
var transitioning := false
var _portal_armed_at := 0.0
var _must_exit_portal := false
var _pending_talk_npc: WorldNpc = null
var _press_pos := Vector2.ZERO
var _current_target: Dictionary = {}


func _ready() -> void:
	InputSetup.ensure_actions()
	world_container = Node2D.new()
	world_container.name = "World"
	add_child(world_container)
	player = PlayerController.new()
	player.name = "Player"
	player.arrived.connect(_on_player_arrived)
	camera = FollowCamera.new()
	camera.target = player
	add_child(camera)
	camera.make_current()
	hud = Hud.new()
	add_child(hud)
	hud.joystick.vector_changed.connect(func(v): player.joystick_vector = v)
	hud.action_pressed.connect(_on_action_pressed)
	hud.zoom_pressed.connect(func(steps): camera.zoom_by(steps))
	hud.dialogue.option_chosen.connect(_on_dialogue_option)
	hud.dialogue.closed.connect(_on_dialogue_closed)
	if "--simulate-notch" in OS.get_cmdline_user_args():
		hud.simulated_insets = Vector4(44, 0, 44, 21)
		hud.apply_safe_area()
	var start := LocalWorldService.spawn_position(Session.current_map, Session.last_safe_spawn.spawn)
	load_map(Session.current_map, start.position if start.ok else Vector2.ZERO)


func load_map(map_id: String, spawn_pos: Vector2) -> bool:
	var next := WorldMap.new()
	if not next.build(map_id):
		next.free()
		hud.show_toast(Loc.t("ui.error.generic", {"code": "NOT_FOUND"}))
		return false
	if world_map:
		world_map.entities.remove_child(player)
		world_map.queue_free()
	world_map = next
	world_container.add_child(world_map)
	world_map.entities.add_child(player)
	player.global_position = spawn_pos
	player.clear_path()
	camera.set_bounds(world_map.bounds)
	camera.snap_to_target()
	hud.set_map(world_map, player)
	Session.current_map = map_id
	_portal_armed_at = _now() + float(GameConfig.client.get("portal_rearm_seconds", 0.6))
	_must_exit_portal = not world_map.portal_containing(spawn_pos).is_empty()
	EventBus.map_loaded.emit(map_id)
	return true


## Simulation clock (sum of physics steps) so behaviour is identical under --fixed-fps tests.
var _clock := 0.0


func _now() -> float:
	return _clock


func _physics_process(delta: float) -> void:
	_clock += delta
	if world_map == null or transitioning:
		return
	_check_portals()
	_update_interaction_target()


## Portals fire when the player stands inside one, unless (a) the short post-arrival cooldown is
## still running, or (b) the player arrived inside a portal and has not stepped out of it yet.
func _check_portals() -> void:
	var portal := world_map.portal_containing(player.global_position)
	if portal.is_empty():
		_must_exit_portal = false
		return
	if _must_exit_portal or _now() < _portal_armed_at:
		return
	travel_via_portal(portal.id)


func travel_via_portal(portal_id: String) -> void:
	var res := LocalWorldService.request_portal(world_map.map_id, portal_id, player.global_position)
	_apply_travel_result(res)


func _apply_travel_result(res: Dictionary) -> void:
	if not res.ok:
		hud.show_toast(Loc.t("ui.error.too_far") if res.error == "FORBIDDEN" else Loc.t("ui.error.generic", {"code": res.error}))
		return
	transitioning = true
	player.input_enabled = false
	player.clear_path()
	await hud.fade_to(1.0, 0.25).finished
	load_map(res.map_id, res.position)
	await hud.fade_to(0.0, 0.3).finished
	player.input_enabled = true
	transitioning = false
	var name_key: String = GameConfig.maps[res.map_id].get("name_key", res.map_id)
	hud.show_toast(Loc.t("ui.travel.arrived", {"map": Loc.t(name_key)}))


func _update_interaction_target() -> void:
	var npc := world_map.nearest_npc_in_range(player.global_position)
	var target := {}
	if npc:
		target = {"type": "npc", "id": npc.npc_id}
	if target != _current_target:
		_current_target = target
		hud.set_action(Loc.t("ui.action.talk") + " – " + Loc.t(npc.definition.get("name_key", "")) if npc else "")
		EventBus.interaction_target_changed.emit(target)
	if _pending_talk_npc and npc == _pending_talk_npc:
		_pending_talk_npc = null
		player.clear_path()
		talk_to(npc)


func _on_action_pressed() -> void:
	if _current_target.get("type") == "npc":
		for n in world_map.npc_nodes:
			if n.npc_id == _current_target.id:
				talk_to(n)


func talk_to(npc: WorldNpc) -> void:
	var res := LocalWorldService.request_npc_interact(world_map.map_id, npc.npc_id, player.global_position)
	if not res.ok:
		hud.show_toast(Loc.t("ui.error.too_far"))
		return
	player.face_towards(npc.global_position)
	player.input_enabled = false
	player.clear_path()
	player.joystick_vector = Vector2.ZERO
	hud.set_controls_visible(false)
	hud.dialogue.open(npc.npc_id)


func _on_dialogue_closed() -> void:
	player.input_enabled = true
	hud.set_controls_visible(true)


func _on_dialogue_option(opt: Dictionary) -> void:
	var action: Dictionary = opt.get("action", {})
	if action.get("type") == "travel":
		var res := LocalWorldService.request_npc_travel(world_map.map_id, hud.dialogue.npc_id, action.get("portal_id", ""), player.global_position)
		player.input_enabled = true
		_apply_travel_result(res)


func _on_player_arrived() -> void:
	pass


## Tap / click on the world: walk there, or walk to an NPC and talk on arrival.
func _unhandled_input(event: InputEvent) -> void:
	if transitioning or hud.dialogue.visible:
		return
	if event.is_action_pressed("interact"):
		_on_action_pressed()
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_press_pos = event.position
		elif event.position.distance_to(_press_pos) <= TAP_MAX_DRAG:
			tap_world(world_container.get_global_mouse_position())


func tap_world(world_pos: Vector2) -> void:
	if hud.joystick.is_active():
		return
	var npc := world_map.npc_at_point(world_pos)
	if npc:
		if world_map.nearest_npc_in_range(player.global_position) == npc:
			talk_to(npc)
			return
		_pending_talk_npc = npc
		world_pos = npc.global_position + Vector2(0, 40)
	else:
		_pending_talk_npc = null
	var p := world_map.nav.find_path(player.global_position, world_pos)
	player.set_path(p)
