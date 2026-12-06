extends TestCase


func test_parse_valid() -> void:
	check_eq(Money.parse_xu("0").value, 0, "zero")
	check_eq(Money.parse_xu("5000000").value, 5000000, "5M")
	check_eq(Money.parse_xu("1000000000000").value, 1000000000000, "1T")
	check_eq(Money.parse_xu("9223372036854775807").value, 9223372036854775807, "int64 max")


func test_parse_rejects() -> void:
	for bad in ["", "-1", "01", "1.5", "1e6", " 5", "5 ", "abc", "+5"]:
		check(not Money.parse_xu(bad).ok, "should reject '%s'" % bad)
	check_eq(Money.parse_xu("9223372036854775808").error, "OVERFLOW", "int64 max + 1")
	check_eq(Money.parse_xu("99999999999999999999").error, "OVERFLOW", "20 digits")


func test_checked_arithmetic() -> void:
	check_eq(Money.checked_add(1, 2).value, 3, "add")
	check_eq(Money.checked_add(9223372036854775807, 1).error, "OVERFLOW", "add overflow")
	check_eq(Money.checked_sub(5, 3).value, 2, "sub")
	check_eq(Money.checked_sub(3, 5).error, "INSUFFICIENT_FUNDS", "no negative balance")
	check_eq(Money.checked_add(-1, 5).error, "NEGATIVE", "negative input")


func test_format_exact() -> void:
	check_eq(Money.format_exact(0), "0", "0")
	check_eq(Money.format_exact(999), "999", "999")
	check_eq(Money.format_exact(1000), "1.000", "1k")
	check_eq(Money.format_exact(5000000), "5.000.000", "5M")
	check_eq(Money.format_exact(1000000000000), "1.000.000.000.000", "1T")
	check_eq(Money.format_exact(-1234), "-1.234", "negative")
	check_eq(Money.format_exact(-9223372036854775807 - 1), "-9.223.372.036.854.775.808", "int64 min")


func test_format_short() -> void:
	check_eq(Money.format_short(999), "999", "below K")
	check_eq(Money.format_short(1000), "1K", "1K")
	check_eq(Money.format_short(999999), "999K", "truncates, never rounds up")
	check_eq(Money.format_short(1500000), "1,5M", "decimal comma")
	check_eq(Money.format_short(1999999), "1,9M", "truncate tenth")
	check_eq(Money.format_short(5000000), "5M", "5M")
	check_eq(Money.format_short(100000000), "100M", "100M")
	check_eq(Money.format_short(2500000000), "2,5B", "2.5B")
	check_eq(Money.format_short(1000000000000), "1T", "1T")
	check_eq(Money.format_short(5000000000000000), "5.000T", "beyond T stays T")
