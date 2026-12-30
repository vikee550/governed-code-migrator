"""Stock level checks for the warehouse. Written for Python 2.7."""


def low_stock(stock, minimum):
    """Return the names of items with fewer than minimum units, in A to Z order."""
    names = stock.keys()
    names.sort()
    return filter(lambda name: stock[name] < minimum, names)


def total_units(stock):
    """Return the number of units of all items together."""
    return reduce(lambda total, count: total + count, stock.itervalues(), 0)


def fullest_item(stock):
    """Return (name, count) for the item with the most units, or None.

    A tie goes to the name that comes first in A to Z order.
    """
    if not stock:
        return None
    pairs = sorted(stock.iteritems())
    return max(pairs, key=lambda (name, count): count)


def split_into_cartons(units, per_carton):
    """Return the number of full cartons and the units left over."""
    if per_carton <= 0:
        raise ValueError, "per_carton must be positive"
    cartons = units / per_carton
    return cartons, units % per_carton
