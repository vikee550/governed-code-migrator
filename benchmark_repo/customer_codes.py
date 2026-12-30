"""Codes that identify customers on labels. Written for Python 2.7."""

import hashlib
import string

SWAP_DIGITS = string.maketrans("0123456789", "9876543210")


def clean_phone(phone):
    """Return a phone number without spaces, dashes and brackets."""
    return phone.translate(None, " -()")


def hide_digits(text):
    """Return the text with every digit swapped: 0 for 9, 1 for 8 and so on."""
    return text.translate(SWAP_DIGITS)


def customer_id(name):
    """Return the first 8 characters of the MD5 checksum of the name."""
    return hashlib.md5(name.lower()).hexdigest()[:8]


def to_barcode(name):
    """Return the name as hexadecimal digits, two for each letter."""
    return name.encode("hex")


def from_barcode(code):
    """Return the name that to_barcode turned into this code."""
    return code.decode("hex")


def check_digit(name):
    """Return one digit that helps to spot typing mistakes in the name."""
    return sum(map(ord, name)) % 10
