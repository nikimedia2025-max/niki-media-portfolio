extends TestCase

const EXPECTED := [
	["STARTER", 0], ["COMMON", 10000000], ["WORKING_CLASS", 50000000], ["MIDDLE_CLASS", 100000000],
	["AFFLUENT", 500000000], ["MILLIONAIRE", 1000000000], ["MAGNATE", 5000000000], ["ELITE", 10000000000],
	["BILLIONAIRE", 50000000000], ["OLIGARCH", 100000000000], ["TYCOON", 500000000000],
	["ECONOMIC_EMPEROR", 1000000000000],
]


func test_table_matches_spec() -> void:
	var t := GameConfig.social_classes
	check_eq(t.size(), EXPECTED.size(), "tier count")
	for i in mini(t.size(), EXPECTED.size()):
		check_eq(t[i].id, EXPECTED[i][0], "tier %d id" % i)
		check_eq(t[i].min, EXPECTED[i][1], "tier %d threshold" % i)


func test_boundaries() -> void:
	var t := GameConfig.social_classes
	for i in range(1, EXPECTED.size()):
		var threshold: int = EXPECTED[i][1]
		check_eq(SocialClass.rank_for(t, threshold).id, EXPECTED[i][0], "at threshold %d" % threshold)
		check_eq(SocialClass.rank_for(t, threshold - 1).id, EXPECTED[i - 1][0], "just below %d" % threshold)
	check_eq(SocialClass.rank_for(t, -5).id, "STARTER", "negative clamps to lowest")
	check_eq(SocialClass.rank_for(t, 9223372036854775807).id, "ECONOMIC_EMPEROR", "int64 max")


func test_rejects_bad_table() -> void:
	var errs: PackedStringArray = []
	SocialClass.parse_table([{"id": "A", "min_net_worth_xu": "5"}, {"id": "B", "min_net_worth_xu": "x"}], errs)
	check(errs.size() >= 2, "bad threshold and non-zero base reported")


func test_xp_curve() -> void:
	check_eq(Session.xp_to_next(1), 100, "level 1")
	check_eq(Session.xp_to_next(2), 150, "level 2")
	check_eq(Session.xp_to_next(49), 2500, "level 49")
	check_eq(Session.xp_to_next(50), 0, "cap 50")
