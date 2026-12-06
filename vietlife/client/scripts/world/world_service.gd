class_name LocalWorldService
extends RefCounted
## OFFLINE stand-in for the authoritative world server. It performs the same validations the
## Nakama `world.transition` / NPC interaction RPCs will perform in Phase 2 (proximity, existence,
## destination validity) and returns the structured error codes from shared/protocol.
## The client never trusts itself: UI calls go through this interface so the swap is mechanical.

const ERR_INVALID_ARGUMENT := "INVALID_ARGUMENT"
const ERR_NOT_FOUND := "NOT_FOUND"
const ERR_FORBIDDEN := "FORBIDDEN"


static func _ok(data: Dictionary) -> Dictionary:
	data["ok"] = true
	data["error"] = ""
	return data


static func _err(code: String) -> Dictionary:
	return {"ok": false, "error": code}


static func spawn_position(map_id: String, spawn_id: String) -> Dictionary:
	var m: Dictionary = GameConfig.maps.get(map_id, {})
	if m.is_empty():
		return _err(ERR_NOT_FOUND)
	for sp in m.get("spawn_points", []):
		if sp.id == spawn_id:
			return _ok({"map_id": map_id, "position": Vector2(sp.pos[0], sp.pos[1])})
	return _err(ERR_NOT_FOUND)


## Validates a portal use from `player_pos` on `map_id`. On success returns destination map + spawn position.
static func request_portal(map_id: String, portal_id: String, player_pos: Vector2) -> Dictionary:
	var m: Dictionary = GameConfig.maps.get(map_id, {})
	if m.is_empty():
		return _err(ERR_NOT_FOUND)
	var portal: Dictionary = {}
	for p in m.get("portals", []):
		if p.id == portal_id:
			portal = p
	if portal.is_empty():
		return _err(ERR_NOT_FOUND)
	var r: Array = portal.rect
	var rect := Rect2(r[0], r[1], r[2], r[3])
	if distance_to_rect(player_pos, rect) > float(portal.get("max_use_distance", 0)):
		return _err(ERR_FORBIDDEN)
	var dest := spawn_position(portal.destination_map, portal.destination_spawn)
	if not dest.ok:
		return _err(ERR_NOT_FOUND)
	return _ok({"map_id": portal.destination_map, "position": dest.position, "portal_id": portal_id})


## Validates that the player is close enough to talk to an NPC placed on this map.
static func request_npc_interact(map_id: String, npc_id: String, player_pos: Vector2) -> Dictionary:
	var m: Dictionary = GameConfig.maps.get(map_id, {})
	var npc_def: Dictionary = GameConfig.npcs.get(npc_id, {})
	if m.is_empty() or npc_def.is_empty():
		return _err(ERR_NOT_FOUND)
	for placed in m.get("npcs", []):
		if placed.npc_id == npc_id:
			var pos := Vector2(placed.pos[0], placed.pos[1])
			var limit := float(npc_def.get("interaction_radius", 100)) + float(GameConfig.client.get("interaction_tolerance", 0))
			if pos.distance_to(player_pos) > limit:
				return _err(ERR_FORBIDDEN)
			return _ok({"npc_id": npc_id})
	return _err(ERR_NOT_FOUND)


## Travel offered by an NPC (e.g. bus ticket seller). Valid only if the player is in range of that
## NPC on this map AND that NPC's dialogue actually offers this portal; the portal must exist here.
static func request_npc_travel(map_id: String, npc_id: String, portal_id: String, player_pos: Vector2) -> Dictionary:
	var near := request_npc_interact(map_id, npc_id, player_pos)
	if not near.ok:
		return near
	var offered := false
	for node in GameConfig.npcs[npc_id].get("dialogue", {}).values():
		for opt in node.get("options", []):
			var a: Dictionary = opt.get("action", {})
			if a.get("type") == "travel" and a.get("portal_id") == portal_id:
				offered = true
	if not offered:
		return _err(ERR_FORBIDDEN)
	for p in GameConfig.maps[map_id].get("portals", []):
		if p.id == portal_id:
			var dest := spawn_position(p.destination_map, p.destination_spawn)
			if dest.ok:
				return _ok({"map_id": p.destination_map, "position": dest.position, "portal_id": portal_id})
	return _err(ERR_NOT_FOUND)


static func distance_to_rect(p: Vector2, rect: Rect2) -> float:
	var cx := clampf(p.x, rect.position.x, rect.end.x)
	var cy := clampf(p.y, rect.position.y, rect.end.y)
	return p.distance_to(Vector2(cx, cy))
