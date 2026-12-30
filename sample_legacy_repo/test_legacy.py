"""Expected behavior of the legacy modules, written for Python 3 and pytest.

Every expected value is what the original code returns on Python 2.7.
The migration agent must never edit this file (SEC-01).
"""

import pytest


# The modules are imported inside fixtures, not at the top of the file, so the
# legacy_math tests can run while legacy_strings.py is still Python 2 code.
@pytest.fixture
def legacy_math():
    import legacy_math

    return legacy_math


@pytest.fixture
def legacy_strings():
    import legacy_strings

    return legacy_strings


class TestLegacyMath:
    def test_items_per_box_exact(self, legacy_math):
        assert legacy_math.items_per_box(20, 5) == 4

    def test_items_per_box_with_remainder(self, legacy_math):
        assert legacy_math.items_per_box(17, 5) == 3

    def test_sum_of_squares(self, legacy_math):
        assert legacy_math.sum_of_squares(4) == 14

    def test_sum_of_squares_of_zero(self, legacy_math):
        assert legacy_math.sum_of_squares(0) == 0

    def test_print_report(self, legacy_math, capsys):
        legacy_math.print_report(17, 5)
        assert capsys.readouterr().out == "Items per box: 3\n"


class TestLegacyStrings:
    def test_clean_names(self, legacy_strings):
        names = ["  anna   lee ", "BOB"]
        assert legacy_strings.clean_names(names) == ["Anna Lee", "Bob"]

    def test_count_words(self, legacy_strings):
        assert legacy_strings.count_words("red blue red") == {"red": 2, "blue": 1}

    def test_describe_quantity(self, legacy_strings):
        assert legacy_strings.describe_quantity("12") == "12 items"

    def test_describe_quantity_with_bad_input(self, legacy_strings):
        expected = "Bad quantity: invalid literal for int() with base 10: 'abc'"
        assert legacy_strings.describe_quantity("abc") == expected

    def test_box_label(self, legacy_strings):
        assert legacy_strings.box_label("bolts", 17, 5) == "BOLTS: 3 per box"
