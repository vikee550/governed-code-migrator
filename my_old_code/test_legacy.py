"""Expected behavior of shop.py on Python 2.7, written for pytest."""

import pytest


@pytest.fixture
def shop():
    import shop

    return shop


class TestShop:
    def test_price_each(self, shop):
        assert shop.price_each(1000, 4) == 250

    def test_price_each_rounds_down(self, shop):
        assert shop.price_each(1000, 3) == 333

    def test_total_price(self, shop):
        assert shop.total_price({"tea": (250, 2), "cake": (333, 1)}) == 833

    def test_total_price_of_an_empty_basket(self, shop):
        assert shop.total_price({}) == 0

    def test_print_receipt(self, shop, capsys):
        shop.print_receipt({"tea": (250, 2), "cake": (333, 1)})
        assert capsys.readouterr().out == "cake x1: 333\ntea x2: 500\nTotal: 833\n"
