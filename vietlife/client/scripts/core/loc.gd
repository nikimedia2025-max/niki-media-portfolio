extends Node
## Keyed localization catalog (autoload "Loc"). Vietnamese is the default player-facing language.
## Usage: Loc.t("ui.level", {"level": 3})  -> "Cấp 3". Missing keys return the key itself
## (and are recorded in `missing` so tests can catch them).

const CATALOG_DIR := "res://localization/"
const DEFAULT_LOCALE := "vi"

var locale := DEFAULT_LOCALE
var strings: Dictionary = {}
var missing: Dictionary = {}


func _ready() -> void:
	load_locale(DEFAULT_LOCALE)


func load_locale(code: String) -> bool:
	var path := CATALOG_DIR + code + ".json"
	if not FileAccess.file_exists(path):
		push_error("[Loc] missing catalog " + path)
		return false
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(data) != TYPE_DICTIONARY or typeof(data.get("strings")) != TYPE_DICTIONARY:
		push_error("[Loc] invalid catalog " + path)
		return false
	locale = code
	strings = data.strings
	return true


func has(key: String) -> bool:
	return strings.has(key)


func t(key: String, params: Dictionary = {}) -> String:
	if not strings.has(key):
		missing[key] = true
		return key
	var s: String = strings[key]
	for k in params:
		s = s.replace("{" + str(k) + "}", str(params[k]))
	return s
