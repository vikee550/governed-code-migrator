"""Shift planning for the warehouse team. Written for Python 2.7."""


def parse_shift(text):
    """Turn a shift such as "22-6" into (22, 6), the start and end hour."""
    try:
        start, end = [int(part) for part in text.split("-", 1)]
    except ValueError, error:
        raise ValueError, "bad shift: %s" % error
    return start, end


def shift_hours((start, end)):
    """Return the length of a shift, which may run past midnight."""
    return (end - start) % 24


def average_hours(shifts):
    """Return the average shift length in whole hours, rounded down."""
    return sum(map(shift_hours, shifts)) / len(shifts)


def weekend_rota(names, weeks):
    """Return who works each weekend, taking turns in the order given."""
    return [names[week % len(names)] for week in xrange(weeks)]


def roll_call(names):
    """Return a numbered line for each name, then a line for who locks up.

    The last person on the list locks up.
    """
    lines = ["%d. %s" % (number, name) for number, name in enumerate(names, 1)]
    lines.append("locks up: %s" % name)
    return lines
