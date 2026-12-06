class_name Money
extends RefCounted
## Exact integer Xu helpers. Xu travel as decimal strings in JSON and live in int64 in Godot.
## Never use float for currency. Formatting follows Vietnamese conventions:
##   exact:  5.000.000      short: 5M, 1,5M, 999K (truncated, never rounded up)

const INT64_MAX_STR := "9223372036854775807"

static var _digits_re: RegEx


## Parses a non-negative decimal Xu string. Returns {"ok": bool, "value": int, "error": String}.
static func parse_xu(s: String) -> Dictionary:
	if _digits_re == null:
		_digits_re = RegEx.create_from_string("^(0|[1-9][0-9]*)$")
	if _digits_re.search(s) == null:
		return {"ok": false, "value": 0, "error": "INVALID_ARGUMENT"}
	if s.length() > INT64_MAX_STR.length() or (s.length() == INT64_MAX_STR.length() and s > INT64_MAX_STR):
		return {"ok": false, "value": 0, "error": "OVERFLOW"}
	return {"ok": true, "value": s.to_int(), "error": ""}


## Adds two non-negative amounts, rejecting overflow instead of wrapping.
static func checked_add(a: int, b: int) -> Dictionary:
	if a < 0 or b < 0:
		return {"ok": false, "value": 0, "error": "NEGATIVE"}
	if a > (9223372036854775807 - b):
		return {"ok": false, "value": 0, "error": "OVERFLOW"}
	return {"ok": true, "value": a + b, "error": ""}


## Subtracts, rejecting a negative result (no negative balances).
static func checked_sub(a: int, b: int) -> Dictionary:
	if a < 0 or b < 0:
		return {"ok": false, "value": 0, "error": "NEGATIVE"}
	if b > a:
		return {"ok": false, "value": 0, "error": "INSUFFICIENT_FUNDS"}
	return {"ok": true, "value": a - b, "error": ""}


## 5000000 -> "5.000.000"
static func format_exact(v: int) -> String:
	var s := str(v)
	var neg := s.begins_with("-")
	if neg:
		s = s.substr(1)  # string-based so INT64_MIN cannot overflow
	var out := ""
	var count := 0
	for i in range(s.length() - 1, -1, -1):
		out = s[i] + out
		count += 1
		if count % 3 == 0 and i > 0:
			out = "." + out
	return ("-" if neg else "") + out


## 1500000 -> "1,5M"; 999999 -> "999K"; 2000000000 -> "2B". One decimal, truncated toward zero.
static func format_short(v: int) -> String:
	if v < 0:
		return "-" + format_short(-v)
	var units := [[1000000000000, "T"], [1000000000, "B"], [1000000, "M"], [1000, "K"]]
	for u in units:
		var base: int = u[0]
		if v >= base:
			var whole := v / base
			var tenth := (v % base) / (base / 10)
			if whole >= 100 or tenth == 0:
				return format_exact(whole) + u[1]
			return "%s,%d%s" % [format_exact(whole), tenth, u[1]]
	return str(v)
