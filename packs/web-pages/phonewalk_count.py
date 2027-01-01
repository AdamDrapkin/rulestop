"""Run phonewalk.mjs on each made-up case and count what it found, missed and wrongly reported.

usage: python3 phonewalk_count.py"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "phonewalk.mjs")
PAGES = os.path.join(HERE, "phonewalk_pages")


def expected():
    with open(os.path.join(PAGES, "expected.json"), encoding="utf-8") as f:
        return json.load(f)


def run(case):
    """The findings for one case. Raises RuntimeError when the pages were not checked."""
    with tempfile.TemporaryDirectory() as out:
        done = subprocess.run([shutil.which("node") or "node", SCRIPT, os.path.join(PAGES, case),
                               "--out", out, "--json"], capture_output=True, text=True, timeout=300,
                              env=dict(os.environ, NODE_PATH=os.environ.get("RULESTOP_BROWSER_MODULES") or os.environ.get("NODE_PATH", "")))
    try:
        report = json.loads(done.stdout)
    except ValueError:
        report = {}
    # without WebKit a clean walk is NOT CHECKED; what Chromium saw is still counted here
    chromium_only = done.returncode == 2 and report.get("why", "").startswith("NOT CHECKED: WebKit was not looked at")
    if not chromium_only and (done.returncode not in (0, 1) or not report.get("checked")):
        raise RuntimeError("not checked (exit %s): %s" % (done.returncode, (done.stderr or done.stdout)[-600:]))
    return report["findings"]


def matches(want, got):
    if want["kind"] != got.get("kind"):
        return False
    return not want["id"] or bool(re.search("#%s(?![\\w-])" % re.escape(want["id"]), got.get("where", "")))


def compare(wanted, findings):
    """(found, missed, wrong). One report per kind, page and place."""
    once = {(g.get("kind"), g.get("page"), g.get("where")): g for g in findings}.values()
    found = [w for w in wanted if any(matches(w, g) for g in once)]
    missed = [w for w in wanted if w not in found]
    wrong = [g for g in once if not any(matches(w, g) for w in wanted)]
    return found, missed, wrong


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
        for w in missed:
            print("  missed %s %s" % (w["kind"], w["id"]))
        for g in wrong:
            print("  wrong  %s %s at %s: %s" % (g.get("kind"), g.get("width"), g.get("where"), g.get("words")))
    print("total: found %d, missed %d, wrong %d, cases not checked %d" % (*totals, unchecked))
    return 2 if unchecked else 1 if totals[1] or totals[2] else 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
