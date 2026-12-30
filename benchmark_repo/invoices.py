"""Invoices for warehouse customers. Written for Python 2.7."""

import price_list

VAT_PERCENT = 20


def total_with_vat(items, prices):
    """Return the total in whole pence with VAT added, rounded down.

    items maps each name to a quantity, and prices maps it to pence.
    """
    total = 0
    for name, quantity in items.iteritems():
        total += quantity * prices[name]
    return total * (100 + VAT_PERCENT) / 100


def names_without_price(items, prices):
    """Return the names that have no price, in A to Z order."""
    return filter(lambda name: not prices.has_key(name), sorted(items))


def print_invoice(customer, items, prices):
    """Print the invoice, with the item names on one line."""
    print "Invoice for", customer
    print "Items:",
    for name in sorted(items):
        print name,
    print
    print "Total: %s" % price_list.format_price(total_with_vat(items, prices))


def load_and_print(customer, items, lines):
    """Print an invoice from the lines of a price list, or what is missing."""
    prices = price_list.load_prices(lines)
    missing = names_without_price(items, prices)
    if missing:
        print "No price for: " + ", ".join(missing)
    else:
        print_invoice(customer, items, prices)
