"""Run scrollwalk.mjs on each made-up case and count what it found, missed and wrongly reported.

usage: python3 scrollwalk_count.py"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, shutil, subprocess, sys, tempfile

import phonewalk_count
compare = phonewalk_count.compare

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "scrollwalk.mjs")
PAGES = os.path.join(HERE, "scrollwalk_pages")


def expected():
    with open(os.path.join(PAGES, "expected.json"), encoding="utf-8") as f:
        return json.load(f)


def run(case):
    """The findings for one case. Raises RuntimeError when the pages were not checked."""
    with tempfile.TemporaryDirectory() as out:
        done = subprocess.run([shutil.which("node") or "node", SCRIPT, os.path.join(PAGES, case),
                               "--out", out, "--json"], capture_output=True, text=True, timeout=2200,
                              env=dict(os.environ, NODE_PATH=os.environ.get("RULESTOP_BROWSER_MODULES") or os.environ.get("NODE_PATH", "")))
    try:
        report = json.loads(done.stdout)
    except ValueError:
        report = {}
    if done.returncode not in (0, 1) or not report.get("checked"):
        raise RuntimeError("not checked (exit %s): %s" % (done.returncode, (done.stderr or done.stdout)[-600:]))
    return report["findings"]


def main():
    totals, unchecked = [0, 0, 0], 0
    for case, wanted in expected().items():
        try:
            found, missed, wrong = compare(wanted, run(case))
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            print("%s: %s" % (case, e))
            unchecked += 1
            continue
        totals = [totals[0] + len(found), totals[1] + len(missed), totals[2] + len(wrong)]
        print("%s: found %d, missed %d, wrong %d" % (case, len(found), len(missed), len(wrong)))
    print("total: found %d, missed %d, wrong %d, cases not checked %d" % (*totals, unchecked))
    return 2 if unchecked else 1 if totals[1] or totals[2] else 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
