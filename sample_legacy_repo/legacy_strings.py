"""Label text for the warehouse. Written for Python 2.7."""

import string

import legacy_math


def clean_names(names):
    """Return the names with extra spaces removed and each word capitalized."""
    return map(string.capwords, names)


def count_words(text):
    """Return a dict of each word and how many times it appears."""
    counts = {}
    for word in text.split():
        if counts.has_key(word):
            counts[word] += 1
        else:
            counts[word] = 1
    return counts


def describe_quantity(text):
    """Return text such as "12 items", or a message if it is not a number."""
    try:
        return "%d items" % int(text)
    except ValueError, error:
        return "Bad quantity: %s" % error


def box_label(name, total_items, box_count):
    """Return the label printed on each box."""
    per_box = legacy_math.items_per_box(total_items, box_count)
    return "%s: %s per box" % (name.upper(), per_box)
