"""Packing calculations for the warehouse. Written for Python 2.7."""


def items_per_box(total_items, box_count):
    """Return how many items go in each box."""
    return total_items / box_count


def sum_of_squares(limit):
    """Return the sum of i * i for every i from 0 up to limit - 1."""
    total = 0
    for i in xrange(limit):
        total += i * i
    return total


def print_report(total_items, box_count):
    """Print a one-line packing summary."""
    print "Items per box:", items_per_box(total_items, box_count)
