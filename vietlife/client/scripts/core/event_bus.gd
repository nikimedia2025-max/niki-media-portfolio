extends Node
## Small, explicit set of cross-module signals (autoload "EventBus").
## Prefer direct signals between parent/child; use this only for decoupled UI <-> world events.

signal map_loaded(map_id: String)
signal interaction_target_changed(target: Dictionary)   # {} when nothing in range
signal dialogue_requested(npc_id: String)
signal toast_requested(text: String)
signal travel_requested(portal_id: String)
