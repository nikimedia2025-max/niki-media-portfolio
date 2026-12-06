class_name SocialClass
extends RefCounted
## Economic class lookup from config thresholds (display only on the client; the server is
## authoritative for net worth once Phase 3 lands). Each tier ends immediately below the next.


## Parses social_classes entries into [{id, name_key, min}] sorted ascending. Appends problems to errors.
static func parse_table(entries: Array, errors: PackedStringArray) -> Array:
	var out: Array = []
	for e in entries:
		var parsed := Money.parse_xu(str(e.get("min_net_worth_xu", "")))
		if not parsed.ok:
			errors.append("social_classes %s: invalid min_net_worth_xu" % e.get("id", "?"))
			continue
		out.append({"id": e.id, "name_key": e.get("name_key", ""), "min": parsed.value})
	out.sort_custom(func(a, b): return a.min < b.min)
	if out.is_empty() or out[0].min != 0:
		errors.append("social_classes: lowest tier must start at 0")
	for i in range(1, out.size()):
		if out[i].min == out[i - 1].min:
			errors.append("social_classes: duplicate threshold %d" % out[i].min)
	return out


## Returns the tier dict for a net worth. Negative values clamp to the lowest tier.
static func rank_for(table: Array, net_worth: int) -> Dictionary:
	if table.is_empty():
		return {}
	var result: Dictionary = table[0]
	for tier in table:
		if net_worth >= tier.min:
			result = tier
		else:
			break
	return result
