"""A folder for a test's "outside" files that is never a temporary one. The home folder, unless the home folder
itself lies in the temporary folder (a clean room or a runner may set it so): a write there is allowed by design."""
import os, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def folder():
    temporary = [os.path.realpath(t) for t in (tempfile.gettempdir(), "/tmp", "/var/tmp")]   # as the checks name them
    for place in (os.path.expanduser("~"), os.path.dirname(ROOT)):        # else beside the checkout
        real = os.path.realpath(place)
        if os.access(real, os.W_OK) and not any(os.path.join(real, "").startswith(os.path.join(t, "")) for t in temporary):
            return real
    raise AssertionError("no folder outside the temporary folder can be written")
# rulestop: whole
