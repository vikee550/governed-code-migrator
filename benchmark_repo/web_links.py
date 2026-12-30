"""Links to the web shop. Written for Python 2.7."""

import urllib
import urlparse


def search_link(base, params):
    """Return a link with the parameters added in A to Z order."""
    return base + "?" + urllib.urlencode(sorted(params.iteritems()))


def product_link(base, name):
    """Return the link to the page of a product."""
    return urlparse.urljoin(base, "/products/" + urllib.quote(name))


def product_name(link):
    """Return the product name in a link made by product_link."""
    path = urlparse.urlparse(link).path
    return urllib.unquote(path.split("/")[-1])


def page_number(link):
    """Return the page number in a link, or 1 if it has none."""
    params = urlparse.parse_qs(urlparse.urlparse(link).query)
    if params.has_key("page"):
        return int(params["page"][0])
    return 1
