"""Billing helpers for the warehouse. Written for Python 2.7."""


def round_price(amount):
    """Return the amount rounded to a whole number. Refunds are negative."""
    return int(round(amount))


def split_bill(total_cents, people):
    """Split a bill into whole cents. The first person pays what is left over."""
    if people < 1:
        raise ValueError, "need at least one person"
    share = total_cents / people
    first = total_cents - share * (people - 1)
    return [first] + [share] * (people - 1)


def sort_amounts(amounts):
    """Return the amounts in ascending order. An unpaid amount is None."""
    return sorted(amounts)


def compare_invoices(a, b):
    """Order by customer name, then by total with the largest first."""
    return cmp(a["customer"], b["customer"]) or cmp(b["total"], a["total"])


def sort_invoices(invoices):
    """Return the invoices in the order they are printed."""
    return sorted(invoices, cmp=compare_invoices)
