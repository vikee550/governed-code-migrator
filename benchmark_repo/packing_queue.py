"""A queue of parcels waiting to be packed. Written for Python 2.7."""


class Parcel:
    """A parcel to pack. Parcels compare by priority number, then by name."""

    def __init__(self, name, priority):
        self.name = name
        self.priority = priority

    def __cmp__(self, other):
        return cmp((self.priority, self.name), (other.priority, other.name))


class PackingQueue:
    """Gives out parcels one at a time, lowest priority number first.

    A queue counts as true while parcels are waiting.
    """

    def __init__(self, parcels):
        self.waiting = list(parcels)

    def __nonzero__(self):
        return len(self.waiting) > 0

    def __iter__(self):
        return self

    def next(self):
        if not self.waiting:
            raise StopIteration
        parcel = min(self.waiting)
        self.waiting.remove(parcel)
        return parcel


def packing_order(parcels):
    """Return the parcel names in the order they will be packed."""
    return [parcel.name for parcel in PackingQueue(parcels)]


def describe_queue(queue):
    """Return a one-line summary of what is left to pack."""
    if queue:
        return "%d waiting, next is %s" % (len(queue.waiting), min(queue.waiting).name)
    return "nothing to pack"
