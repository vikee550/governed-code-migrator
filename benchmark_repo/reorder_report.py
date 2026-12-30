"""Reorder suggestions built from stock levels. Written for Python 2.7."""

import string

import stock_levels


def cartons_to_order(stock, minimum, per_carton):
    """Return (name, cartons) for each low item, enough to reach the minimum."""
    orders = []
    for name in stock_levels.low_stock(stock, minimum):
        missing = minimum - stock[name]
        cartons = (missing + per_carton - 1) / per_carton
        orders.append((name, cartons))
    return orders


def order_codes(names):
    """Return a code such as "001-TAP" for each name, numbered from 1."""
    numbers = range(1, len(names) + 1)
    return map(lambda number, name: "%03d-%s" % (number, string.upper(name[:3])), numbers, names)


def most_urgent(stock, minimum, limit):
    """Return up to limit low item names, those with the fewest units first."""
    names = stock_levels.low_stock(stock, minimum)
    names.sort(lambda a, b: cmp(stock[a], stock[b]))
    return names[:limit]


def format_orders(orders):
    """Return the orders as text, one line for each."""
    lines = ["%s: %d" % (name, cartons) for name, cartons in orders]
    return string.join(lines, "\n")


def write_report(orders, stream):
    """Write the orders and the total number of cartons to a file-like object."""
    if orders <> []:
        print >>stream, format_orders(orders)
    print >>stream, "Total cartons:", sum(cartons for name, cartons in orders)
