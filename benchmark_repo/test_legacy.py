"""Expected behavior of the benchmark modules, written for Python 3 and pytest.

Every expected value is what the original code returns on Python 2.7.
The migration agent must never edit this file (SEC-01).
"""

import io
import sys

import pytest


# The modules are imported inside fixtures, not at the top of the file, so one
# file can be tested while the others are still Python 2 code.
@pytest.fixture
def stock_levels():
    import stock_levels

    return stock_levels


@pytest.fixture
def reorder_report():
    import reorder_report

    return reorder_report


@pytest.fixture
def price_list():
    import price_list

    return price_list


@pytest.fixture
def packing_queue():
    import packing_queue

    return packing_queue


@pytest.fixture
def shift_rota():
    import shift_rota

    return shift_rota


@pytest.fixture
def customer_codes():
    import customer_codes

    return customer_codes


@pytest.fixture
def settings_file():
    import settings_file

    return settings_file


@pytest.fixture
def web_links():
    import web_links

    return web_links


@pytest.fixture
def invoices():
    import invoices

    return invoices


@pytest.fixture
def stock_history():
    import stock_history

    return stock_history


class TestStockLevels:
    def test_low_stock(self, stock_levels):
        stock = {"tape": 3, "box": 12, "glue": 3, "label": 5}
        assert stock_levels.low_stock(stock, 5) == ["glue", "tape"]

    def test_low_stock_with_no_stock(self, stock_levels):
        assert stock_levels.low_stock({}, 5) == []

    def test_total_units(self, stock_levels):
        assert stock_levels.total_units({"tape": 3, "box": 12}) == 15

    def test_total_units_with_no_stock(self, stock_levels):
        assert stock_levels.total_units({}) == 0

    def test_fullest_item(self, stock_levels):
        assert stock_levels.fullest_item({"tape": 3, "box": 12}) == ("box", 12)

    def test_fullest_item_with_a_tie(self, stock_levels):
        stock = {"label": 12, "tape": 3, "box": 12}
        assert stock_levels.fullest_item(stock) == ("box", 12)

    def test_fullest_item_with_no_stock(self, stock_levels):
        assert stock_levels.fullest_item({}) is None

    def test_split_into_cartons(self, stock_levels):
        assert stock_levels.split_into_cartons(17, 5) == (3, 2)

    def test_split_into_cartons_with_a_shortage(self, stock_levels):
        assert stock_levels.split_into_cartons(-7, 2) == (-4, 1)

    def test_split_into_cartons_with_no_room(self, stock_levels):
        with pytest.raises(ValueError, match="per_carton must be positive"):
            stock_levels.split_into_cartons(1, 0)


class TestReorderReport:
    def test_cartons_to_order(self, reorder_report):
        stock = {"tape": 3, "box": 1, "glue": 3, "label": 20}
        expected = [("box", 3), ("glue", 2), ("tape", 2)]
        assert reorder_report.cartons_to_order(stock, 10, 4) == expected

    def test_cartons_to_order_with_nothing_low(self, reorder_report):
        assert reorder_report.cartons_to_order({"tape": 30}, 10, 4) == []

    def test_order_codes(self, reorder_report):
        assert reorder_report.order_codes(["tape", "box"]) == ["001-TAP", "002-BOX"]

    def test_order_codes_with_no_names(self, reorder_report):
        assert reorder_report.order_codes([]) == []

    def test_most_urgent(self, reorder_report):
        stock = {"tape": 1, "box": 3, "glue": 3, "label": 20}
        assert reorder_report.most_urgent(stock, 10, 2) == ["tape", "box"]

    def test_most_urgent_with_a_high_limit(self, reorder_report):
        stock = {"tape": 1, "box": 3, "glue": 3, "label": 20}
        assert reorder_report.most_urgent(stock, 10, 9) == ["tape", "box", "glue"]

    def test_format_orders(self, reorder_report):
        orders = [("box", 3), ("glue", 2)]
        assert reorder_report.format_orders(orders) == "box: 3\nglue: 2"

    def test_write_report(self, reorder_report):
        stream = io.StringIO()
        reorder_report.write_report([("box", 3), ("glue", 2)], stream)
        assert stream.getvalue() == "box: 3\nglue: 2\nTotal cartons: 5\n"

    def test_write_report_with_no_orders(self, reorder_report):
        stream = io.StringIO()
        reorder_report.write_report([], stream)
        assert stream.getvalue() == "Total cartons: 0\n"


class TestPriceList:
    def test_parse_price(self, price_list):
        assert price_list.parse_price("tape, 2.50") == ("tape", 250)

    def test_parse_price_with_half_a_penny(self, price_list):
        assert price_list.parse_price("clip,0.125") == ("clip", 13)

    def test_parse_price_with_no_price(self, price_list):
        with pytest.raises(ValueError, match="expected name,price but got 'tape'"):
            price_list.parse_price("tape")

    def test_load_prices(self, price_list):
        lines = ["# prices", "", "  tape, 2.50 ", "box,1", "tape,3"]
        assert price_list.load_prices(lines) == {"tape": 300, "box": 100}

    def test_load_prices_with_no_lines(self, price_list):
        assert price_list.load_prices([]) == {}

    def test_average_price(self, price_list):
        assert price_list.average_price({"box": 100, "clip": 101, "tape": 101}) == 100

    def test_average_price_with_no_prices(self, price_list):
        assert price_list.average_price({}) == 0

    def test_format_price(self, price_list):
        assert price_list.format_price(1000) == "10.00"

    def test_format_price_under_a_pound(self, price_list):
        assert price_list.format_price(5) == "0.05"

    def test_describe_price_as_text(self, price_list):
        assert price_list.describe_price("2.50") == "text '2.50'"

    def test_describe_price_as_pence(self, price_list):
        assert price_list.describe_price(250) == "pence 2.50"

    def test_describe_price_of_another_type(self, price_list):
        with pytest.raises(TypeError, match="cannot describe float"):
            price_list.describe_price(2.5)


class TestPackingQueue:
    def test_packing_order(self, packing_queue):
        parcel = packing_queue.Parcel
        parcels = [parcel("tape", 2), parcel("vase", 1), parcel("lamp", 2)]
        assert packing_queue.packing_order(parcels) == ["vase", "lamp", "tape"]
        assert len(parcels) == 3

    def test_packing_order_with_no_parcels(self, packing_queue):
        assert packing_queue.packing_order([]) == []

    def test_next_parcel(self, packing_queue):
        parcel = packing_queue.Parcel
        queue = packing_queue.PackingQueue([parcel("tape", 2), parcel("vase", 1)])
        assert next(queue).name == "vase"
        assert [parcel.name for parcel in queue.waiting] == ["tape"]

    def test_next_parcel_of_an_empty_queue(self, packing_queue):
        with pytest.raises(StopIteration):
            next(packing_queue.PackingQueue([]))

    def test_queue_is_true_while_parcels_wait(self, packing_queue):
        assert packing_queue.PackingQueue([packing_queue.Parcel("tape", 2)])
        assert not packing_queue.PackingQueue([])

    def test_parcels_compare_by_priority_then_name(self, packing_queue):
        parcel = packing_queue.Parcel
        assert parcel("vase", 1) < parcel("lamp", 2)
        assert parcel("tape", 2) > parcel("lamp", 2)

    def test_equal_parcels(self, packing_queue):
        parcel = packing_queue.Parcel
        assert parcel("tape", 2) == parcel("tape", 2)
        assert parcel("tape", 2) != parcel("tape", 1)

    def test_equal_parcels_are_also_at_most_and_at_least(self, packing_queue):
        parcel = packing_queue.Parcel
        assert parcel("tape", 2) <= parcel("tape", 2)
        assert parcel("tape", 2) >= parcel("tape", 2)

    def test_describe_queue(self, packing_queue):
        parcel = packing_queue.Parcel
        queue = packing_queue.PackingQueue([parcel("tape", 2), parcel("vase", 1)])
        assert packing_queue.describe_queue(queue) == "2 waiting, next is vase"

    def test_describe_an_empty_queue(self, packing_queue):
        queue = packing_queue.PackingQueue([])
        assert packing_queue.describe_queue(queue) == "nothing to pack"


class TestShiftRota:
    def test_parse_shift(self, shift_rota):
        assert shift_rota.parse_shift("22-6") == (22, 6)

    def test_parse_shift_with_a_bad_hour(self, shift_rota):
        with pytest.raises(ValueError, match="bad shift: invalid literal .* 'x'"):
            shift_rota.parse_shift("9-x")

    def test_shift_hours(self, shift_rota):
        assert shift_rota.shift_hours((9, 17)) == 8

    def test_shift_hours_past_midnight(self, shift_rota):
        assert shift_rota.shift_hours((22, 6)) == 8

    def test_average_hours(self, shift_rota):
        assert shift_rota.average_hours([(9, 17), (9, 18), (9, 18)]) == 8

    def test_weekend_rota(self, shift_rota):
        assert shift_rota.weekend_rota(["Ann", "Bob"], 3) == ["Ann", "Bob", "Ann"]

    def test_roll_call(self, shift_rota):
        assert shift_rota.roll_call(["Ann", "Bob"]) == ["1. Ann", "2. Bob", "locks up: Bob"]


class TestCustomerCodes:
    def test_clean_phone(self, customer_codes):
        assert customer_codes.clean_phone("(020) 7946-0123") == "02079460123"

    def test_hide_digits(self, customer_codes):
        assert customer_codes.hide_digits("Unit 10, 29") == "Unit 89, 70"

    def test_customer_id(self, customer_codes):
        assert customer_codes.customer_id("Hello") == "5d41402a"

    def test_to_barcode(self, customer_codes):
        assert customer_codes.to_barcode("Ann") == "416e6e"

    def test_from_barcode(self, customer_codes):
        assert customer_codes.from_barcode("416e6e") == "Ann"

    def test_check_digit(self, customer_codes):
        assert customer_codes.check_digit("Ann") == 5


class TestSettingsFile:
    def test_read_settings(self, settings_file):
        text = "[printer]\nwidth = 40\nfont = small\n[other]\nwidth = 1\n"
        assert settings_file.read_settings(text, "printer") == {"width": "40", "font": "small"}

    def test_read_settings_given_twice(self, settings_file):
        text = "[printer]\nwidth = 40\nwidth = 60\n"
        assert settings_file.read_settings(text, "printer") == {"width": "60"}

    def test_read_settings_of_a_missing_section(self, settings_file):
        assert settings_file.read_settings("[other]\nwidth = 1\n", "printer") == {}

    def test_write_settings(self, settings_file):
        text = settings_file.write_settings({"width": 40, "font": "small"}, "printer")
        assert text == "[printer]\nfont = small\nwidth = 40\n"

    def test_merge_settings(self, settings_file):
        merged = settings_file.merge_settings({"width": 40, "font": "small"}, {"width": 60})
        assert merged == {"width": 60, "font": "small"}


class TestWebLinks:
    def test_search_link(self, web_links):
        link = web_links.search_link("http://shop.test/find", {"q": "blue tape", "page": 2})
        assert link == "http://shop.test/find?page=2&q=blue+tape"

    def test_product_link(self, web_links):
        link = web_links.product_link("http://shop.test/home", "blue tape")
        assert link == "http://shop.test/products/blue%20tape"

    def test_product_name(self, web_links):
        assert web_links.product_name("http://shop.test/products/blue%20tape") == "blue tape"

    def test_page_number(self, web_links):
        assert web_links.page_number("http://shop.test/find?q=tape&page=3") == 3

    def test_page_number_when_missing(self, web_links):
        assert web_links.page_number("http://shop.test/find?q=tape") == 1


class TestInvoices:
    def test_total_with_vat(self, invoices):
        assert invoices.total_with_vat({"tape": 3, "box": 1}, {"tape": 33, "box": 100}) == 238

    def test_names_without_price(self, invoices):
        items = {"tape": 1, "glue": 2, "box": 1}
        assert invoices.names_without_price(items, {"box": 100}) == ["glue", "tape"]

    def test_names_without_price_with_none_missing(self, invoices):
        assert invoices.names_without_price({"box": 1}, {"box": 100}) == []

    def test_print_invoice(self, invoices, capsys):
        invoices.print_invoice("Ann", {"tape": 3, "box": 1}, {"tape": 33, "box": 100})
        assert capsys.readouterr().out == "Invoice for Ann\nItems: box tape\nTotal: 2.38\n"

    def test_load_and_print(self, invoices, capsys):
        invoices.load_and_print("Ann", {"box": 2}, ["# prices", "box, 1.50"])
        assert capsys.readouterr().out == "Invoice for Ann\nItems: box\nTotal: 3.60\n"

    def test_load_and_print_with_a_missing_price(self, invoices, capsys):
        invoices.load_and_print("Ann", {"tape": 1, "glue": 1, "box": 2}, ["box, 1.50"])
        assert capsys.readouterr().out == "No price for: glue, tape\n"


class TestStockHistory:
    def test_pair_counts(self, stock_history):
        assert stock_history.pair_counts([5, 6], [7, 8]) == [(5, 7), (6, 8)]

    def test_pair_counts_of_different_lengths(self, stock_history):
        assert stock_history.pair_counts([5, 6], [7]) == [(5, 7), (6, None)]

    def test_daily_changes(self, stock_history):
        assert stock_history.daily_changes([10, 7, 12]) == [-3, 5]

    def test_highest_count(self, stock_history):
        assert stock_history.highest_count([4, None, 9]) == 9

    def test_highest_count_when_nobody_counted(self, stock_history):
        assert stock_history.highest_count([None, None]) is None

    def test_lowest_count(self, stock_history):
        assert stock_history.lowest_count([4, None, 9]) == 4

    def test_lowest_count_when_nobody_counted(self, stock_history):
        assert stock_history.lowest_count([None]) == sys.maxsize

    def test_percent_change(self, stock_history):
        assert stock_history.percent_change(30, 40) == 33

    def test_percent_change_when_falling(self, stock_history):
        assert stock_history.percent_change(30, 20) == -34
