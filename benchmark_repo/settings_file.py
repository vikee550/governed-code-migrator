"""Reading and writing the settings of the label printer. Written for Python 2.7."""

import ConfigParser
import StringIO


def read_settings(text, section):
    """Return the settings in one section as a dict.

    A setting that is given twice keeps its last value.
    """
    parser = ConfigParser.ConfigParser()
    parser.readfp(StringIO.StringIO(text))
    if not parser.has_section(section):
        return {}
    return dict(parser.items(section))


def write_settings(settings, section):
    """Return the settings as text, in A to Z order."""
    output = StringIO.StringIO()
    print >>output, "[%s]" % section
    for name in sorted(settings.iterkeys()):
        print >>output, "%s = %s" % (name, settings[name])
    return output.getvalue()


def merge_settings(defaults, changes):
    """Return the default settings with the changes applied."""
    return dict(defaults.items() + changes.items())
