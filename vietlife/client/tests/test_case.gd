class_name TestCase
extends Node
## Minimal in-repo test base (no third-party plugin). Methods named test_* are run in order;
## they may `await`. Use check()/check_eq(); failures are collected, never thrown.

var failures: PackedStringArray = []
var checks := 0
var current_test := ""


func check(cond: bool, msg: String) -> void:
	checks += 1
	if not cond:
		failures.append("%s: %s" % [current_test, msg])


func check_eq(actual, expected, msg: String = "") -> void:
	checks += 1
	if typeof(actual) != typeof(expected) or actual != expected:
		failures.append("%s: %s expected <%s> got <%s>" % [current_test, msg, str(expected), str(actual)])


func frames(n: int) -> void:
	for i in n:
		await get_tree().physics_frame
