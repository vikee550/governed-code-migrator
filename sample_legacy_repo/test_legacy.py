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


@pytest.fixture
def legacy_billing():
    import legacy_billing

    return legacy_billing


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


class TestLegacyBilling:
    def test_round_price(self, legacy_billing):
        assert legacy_billing.round_price(2.4) == 2

    def test_round_price_half(self, legacy_billing):
        assert legacy_billing.round_price(2.5) == 3

    def test_round_price_half_refund(self, legacy_billing):
        assert legacy_billing.round_price(-2.5) == -3

    def test_split_bill(self, legacy_billing):
        assert legacy_billing.split_bill(100, 3) == [34, 33, 33]

    def test_split_bill_with_nobody(self, legacy_billing):
        with pytest.raises(ValueError, match="need at least one person"):
            legacy_billing.split_bill(100, 0)

    def test_sort_amounts(self, legacy_billing):
        assert legacy_billing.sort_amounts([30, 10, 20]) == [10, 20, 30]

    def test_sort_amounts_with_unpaid(self, legacy_billing):
        assert legacy_billing.sort_amounts([30, None, 10]) == [None, 10, 30]

    def test_sort_invoices(self, legacy_billing):
        ann_small = {"customer": "Ann", "total": 5}
        ann_large = {"customer": "Ann", "total": 9}
        bob = {"customer": "Bob", "total": 7}
        ordered = legacy_billing.sort_invoices([bob, ann_small, ann_large])
        assert ordered == [ann_large, ann_small, bob]

    def test_sort_invoices_with_unpaid(self, legacy_billing):
        ann_unpaid = {"customer": "Ann", "total": None}
        ann_paid = {"customer": "Ann", "total": 5}
        bob = {"customer": "Bob", "total": 7}
        ordered = legacy_billing.sort_invoices([bob, ann_unpaid, ann_paid])
        assert ordered == [ann_paid, ann_unpaid, bob]
