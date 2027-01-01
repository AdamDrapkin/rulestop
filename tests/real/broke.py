#!/usr/bin/env python3
"""The summary of one run of run.py on one tool: which version broke what. Reads results.json.

  python3 -B tests/real/broke.py TOOL OUTCOME      OUTCOME is the run step's own: success, failure, skipped"""
import json, os, platform, sys, time

HERE = os.path.dirname(os.path.realpath(__file__))
SYSTEM = {"Darwin": "Mac", "Linux": "Linux", "Windows": "Windows"}.get(platform.system(), platform.system())


def report(rows, tool, outcome, system, today):
    """The lines, from this run's rows only: the table also holds older rows of other runs."""
    rows = [r for r in rows if (r["tool"], r["system"], r["date"]) == (tool, system, today)]
    head = "### %s, Python %s" % (tool, platform.python_version())
    if not rows:
        return [head, "**Broke:** no check ran (the run step: %s). The tool may not have installed." % (outcome or "not run")]
    version = ", ".join(sorted({r["version"] for r in rows}))
    bad = [r for r in rows if r["result"] in ("not held", "stopped", "not tried")]
    if not bad and outcome == "success":
        return [head, "Version %s: all %d rows as expected." % (version, len(rows))]
    out = [head, "**Broke:** version %s (the run step: %s)." % (version, outcome)]
    return out + ["- %s, %s: %s %s" % (r["case"], r["kind"], r["result"], r["note"]) for r in bad]


def main(argv):
    with open(os.path.join(HERE, "results.json"), encoding="utf-8") as f:
        rows = json.load(f)
    rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
    print("\n".join(report(rows, argv[0], argv[1] if len(argv) > 1 else "", SYSTEM, time.strftime("%Y-%m-%d"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
