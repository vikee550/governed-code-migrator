"""Receipts for a small shop. Written for Python 2.7."""


def price_each(total_pence, items):
    """Return the price of one item in whole pence, rounded down."""
    return total_pence / items


def total_price(basket):
    """Return the total in pence. basket maps a name to (price, quantity)."""
    total = 0
    for price, quantity in basket.itervalues():
        total += price * quantity
    return total


def print_receipt(basket):
    """Print a line for each item in A to Z order, then the total."""
    for name in sorted(basket):
        price, quantity = basket[name]
        print "%s x%d: %d" % (name, quantity, price * quantity)
    print "Total:", total_price(basket)


if __name__ == "__main__":
    print_receipt({"tea": (250, 2), "cake": (price_each(1000, 3), 1)})
