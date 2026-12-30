"""Reading and summing price lists. Written for Python 2.7."""


def parse_price(line):
    """Turn "tape, 2.50" into ("tape", 250), with the price in pence.

    Half a penny rounds up.
    """
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError, "expected name,price but got %s" % `line`
    name, price = map(str.strip, parts)
    return name, int(round(float(price) * 100))


def load_prices(lines):
    """Return a dict of name to pence, skipping blank lines and # comments."""
    prices = {}
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#"):
            name, pence = parse_price(line)
            prices[name] = pence
    return prices


def average_price(prices):
    """Return the average price in whole pence, rounded down."""
    if not prices:
        return 0
    return sum(prices.values()) / len(prices)


def format_price(pence):
    """Return pence as text in pounds, such as "2.05"."""
    return "%d.%02d" % (pence / 100, pence % 100)


def describe_price(value):
    """Return a short description of a price given as text or as pence."""
    if isinstance(value, basestring):
        return "text " + `value`
    if isinstance(value, (int, long)):
        return "pence " + format_price(value)
    raise TypeError, "cannot describe %s" % type(value).__name__
