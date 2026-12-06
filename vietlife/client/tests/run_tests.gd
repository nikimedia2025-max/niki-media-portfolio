extends Node
## Test runner scene. Run headless:
##   godot --headless --path client --fixed-fps 60 res://tests/run_tests.tscn
## Exit code 0 = all passed, 1 = failures. Prints every failure.

const SUITES := [
	"res://tests/unit/test_money.gd",
	"res://tests/unit/test_social_class.gd",
	"res://tests/unit/test_config.gd",
	"res://tests/unit/test_avatar_and_world.gd",
	"res://tests/integration/test_gameplay.gd",
]


func _ready() -> void:
	var total_checks := 0
	var all_failures: PackedStringArray = []
	var tests_run := 0
	for path in SUITES:
		var suite: TestCase = load(path).new()
		add_child(suite)
		for m in suite.get_method_list():
			var mname: String = m.name
			if not mname.begins_with("test_"):
				continue
			suite.current_test = path.get_file() + "::" + mname
			var before := suite.failures.size()
			await suite.call(mname)
			tests_run += 1
			var status := "PASS" if suite.failures.size() == before else "FAIL"
			print("[%s] %s" % [status, suite.current_test])
		total_checks += suite.checks
		all_failures.append_array(suite.failures)
		suite.queue_free()
	if not Loc.missing.is_empty():
		all_failures.append("missing localization keys at runtime: %s" % ", ".join(Loc.missing.keys()))
	print("")
	for f in all_failures:
		print("FAILURE: ", f)
	print("RESULT: %d tests, %d checks, %d failures" % [tests_run, total_checks, all_failures.size()])
	get_tree().quit(0 if all_failures.is_empty() else 1)
