"""reason.py <tool> "<why>": the reason for calls to a tool that costs money each time. It counts for that tool for
ten minutes. A reason is a record, not an approval."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import lib  # noqa: E402


def main(argv):
    if len(argv) != 2 or len(argv[1].strip()) < 10:
        print('usage: reason.py <tool> "<why, ten characters or more>"')
        return 2
    with lib.State("money-reasons") as logged:
        logged[argv[0]] = time.time()
    lib.log("money", "reason", "%s: %s" % (argv[0], lib.mask(" ".join(argv[1].split()))[:200]))
    print("Reason logged for %s. It covers calls to it for the next ten minutes." % argv[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
