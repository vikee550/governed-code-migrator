"""Stock counts over time. Written for Python 2.7.

A count is None on days when nobody counted.
"""

import sys
from itertools import ifilter, izip


def pair_counts(before, after):
    """Return (before, after) pairs. The shorter list is filled up with None."""
    return map(None, before, after)


def daily_changes(counts):
    """Return the change from each day to the next, for lists without None."""
    return [later - earlier for earlier, later in izip(counts, counts[1:])]


def highest_count(counts):
    """Return the highest count, or None if nobody counted on any day."""
    return max(counts)


def lowest_count(counts):
    """Return the lowest count, or sys.maxint if nobody counted on any day."""
    lowest = sys.maxint
    for count in ifilter(lambda count: count is not None, counts):
        lowest = min(lowest, count)
    return lowest


def percent_change(first, last):
    """Return the change from first to last in whole percent, rounded down."""
    return (last - first) * 100 / first
