#!/usr/bin/env python3
"""What the plugin's own log says: stopped and warned per day and check, what is switched on and has
never fired, and what went out without a logged reason. It reads .rulestop/log/ and nothing else.
  report.py           everything the log holds
  report.py --daily   the newest day in the log against the day before it"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, os, re, shlex, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, rules, seen  # noqa: E402


def lines():
    folder = lib.home("log")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        for line in lib.read(os.path.join(folder, name)).split("\n"):
            try:
                e = json.loads(line)
                datetime.date.fromisoformat(e["time"][:10])      # a damaged line holds no day to count it under
                yield dict(e, day=e["time"][:10], check=e.get("check") or e["group"], text=e.get("text", ""), result=e["result"])
            except (ValueError, KeyError, TypeError):
                continue


def stopped(log):
    """Each stopped action once: (first time, times tried, what was tried, why)."""
    found = {}
    for e in log:
        if e["result"] != "block":
            continue
        what = lib.mask(e.get("tried") or "(the reply or an older entry)")
        a = found.setdefault((e["day"], what), {"when": e["time"][:16].replace("T", " "), "why": {}, "n": {}})
        a["why"][lib.mask(e.get("why") or e["text"].split(" What to do: ")[0])] = True
        a["n"][e["check"]] = a["n"].get(e["check"], 0) + 1
    return [(a["when"], max(a["n"].values()), what, " / ".join(a["why"])) for (_, what), a in found.items()]


def broken_off(log):
    """Turns that failed and sessions that ended with work open, newest first."""
    return ["%s %s" % (e["time"][:16].replace("T", " "), lib.mask(e["text"]) or e["result"].replace("-", " "))
            for e in log if e["result"] in ("failed-turn", "left-open")][::-1]


def day_counts(log, day):
    """{(check, "stopped" or "noted"): {action: times tried}} of one day."""
    out = {}
    for e in log:
        if e["day"] == day and e["result"] in ("block", "would-block"):
            word = "stopped" if e["result"] == "block" else "noted"
            what = lib.mask(e.get("tried") or "(the reply or an older entry)")
            tries = out.setdefault((e["check"], word), {})
            tries[what] = tries.get(what, 0) + 1
    return out


def schedule():
    """The line a person can put in their own scheduler. It is only printed."""
    script = os.path.join(lib.PLUGIN, "scripts", "report.py")
    if os.name == "nt":
        return ('schtasks /create /tn rulestop-daily /sc daily /st 08:00 /tr "cmd /c cd /d \\"%s\\" && python '
                '\\"%s\\" --daily > \\"%%USERPROFILE%%\\rulestop-daily.txt\\""' % (lib.project(), script))
    line = "0 8 * * * cd %s && python3 %s --daily > \"$HOME/rulestop-daily.txt\"" % (
        shlex.quote(lib.project()), shlex.quote(script))
    return line.replace("%", "\\%")                        # cron reads a bare % as the end of the command


def daily(log):
    days = sorted({e["day"] for e in log if e["result"] in ("block", "would-block")})
    if not days:
        print("Nothing was stopped or noted in this log.")
        return
    day = days[-1]
    before = str(datetime.date.fromisoformat(day) - datetime.timedelta(days=1))
    now, then = day_counts(log, day), day_counts(log, before)
    print("%s, the newest day in the log, against %s:" % (day, before))
    for check, word in sorted(set(now) | set(then)):
        print("  %-24s %s %d (day before %d)" % (check, word, len(now.get((check, word), {})), len(then.get((check, word), {}))))
    again = [(times, check, what) for (check, word), tries in now.items() if word == "stopped"
             for what, times in tries.items() if times > 1]
    if not again:
        print("Nothing was stopped twice on that day.")
        return
    times, check, what = max(again)
    print("Stopped the same thing most often: %s, %d times: %s" % (check, times, " ".join(what.split())[:160]))
    advice = seen.way(check) or seen.WAYS.get(check) or "read what the refusal says and do that, not the same thing again."
    print('Say to your agent: "%s refused this %d times. %s"' % (check, times, " ".join(lib.mask(advice).split())))


def main(argv=()):
    argv = list(argv)
    if argv in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    if argv not in ([], ["--daily"]):
        print(__doc__)
        return 2
    import holds                             # here: holds reads this log
    lib.climb()                              # run from a subfolder, it is the project's log that is read
    log = list(lines())
    if lib.off_note():
        print(lib.off_note())
    if lib.is_set_up() and lib.config_problem():
        print(lib.config_problem())
    if not log:
        print("No log in this project: nothing has been stopped, warned or recorded here (%s)." % lib.project())
        if lib.is_set_up():
            print("Switched on, never fired: " + ", ".join(rules.switched_on()))
            print("\n".join(holds.lines() + rules.unchecked()))
        return 0
    if argv:
        daily(log)
        print("\nTo get this each morning, put this line in your own scheduler (%s). Nothing is set up by this:"
              % ("Task Scheduler" if os.name == "nt" else "crontab -e"))
        print("  " + schedule())
        print("The path to the plugin changes when it is updated: print the line again then.")
        return 0
    listed = stopped(log)
    if listed:                               # what a person came for
        print("Stopped actions, each listed once, newest first:")
        for when, times, what, why in listed[::-1][:20]:
            print("  %s%s tried: %s" % (when, " (x%d)" % times if times > 1 else "", " ".join(what.split())))
            print("      why: %s" % why[:300])
    days, gone = {}, []
    for e in log:
        result, check, text = e["result"], e["check"], e["text"]
        if result in ("block", "would-block"):        # the same action tried again counts once
            days.setdefault(e["day"], {}).setdefault(result, {})[(check, e.get("tried") or e["time"] + text)] = check
        if result == "no-reason" or (result == "would-block" and check == "gate"):
            gone.append("%s %s" % (e["time"][:16], lib.mask(text.split(" | ")[-1])[:120]))
    print("Per day (stopped, warned), from %s to %s:" % (log[0]["day"], log[-1]["day"]))
    for day in sorted(days, reverse=True):
        for result, word in (("block", "stopped"), ("would-block", "warned")):
            found = list(days[day].get(result, {}).values())
            if found:
                actions = len({k[1] for k in days[day][result]})
                print("  %s %s %d (%s)" % (day, word, actions, ", ".join("%s x%d" % (c, found.count(c)) for c in sorted(set(found)))))
    told = seen.at_start()
    if told:
        print("The agent is told at a start:")
        for one in told.split("\n"):
            print("  " + one)
    broke = broken_off(log)
    if broke:
        print("Turns that failed, and sessions that ended with work open: %d" % len(broke))
        for line in broke[:20]:
            print("  " + line)
    changed = [e for e in log if e["result"] == "ran-unchecked"]
    if changed:
        print("Ran unchecked, changed by another plugin: %d" % len(changed))
        for e in changed[-20:][::-1]:
            print("  %s tried: %s" % (e["time"][:16].replace("T", " "), " ".join(lib.mask(e.get("tried", "")).split())))
            print("      %s" % lib.mask(e.get("why", ""))[:300])
    failed = [e for e in log if e["result"] == "changed-failed"]
    if failed:
        print("Changed after the check, was tried, and failed (another plugin changed it): %d" % len(failed))
        for e in failed[-20:][::-1]:
            print("  %s tried: %s" % (e["time"][:16].replace("T", " "), " ".join(lib.mask(e.get("tried", "")).split())))
            print("      %s" % lib.mask(e.get("why", ""))[:300])
    done = [e for e in log if e["result"] in ("delete", "moved-out")]
    if done:
        print("Connected deletes and moves out of the project, let through: %d" % len(done))
        for e in done[-20:][::-1]:
            print("  %s %s %s" % (e["time"][:16].replace("T", " "), e["result"].replace("-", " "), lib.mask(e.get("tried", ""))[:150]))
    unknown = sorted({lib.mask(e["text"]) for e in log if e["result"] == "unknown"})
    if unknown:
        print("Connected tools nobody knows, let through: " + ", ".join(unknown[:30]))
    fired = {e["check"] for e in log if e["result"] in ("block", "would-block")}
    quiet = [c for c in rules.switched_on() if c not in fired]
    print("Switched on, never fired: " + (", ".join(quiet) or "none"))
    errors = sum(1 for e in log if e["result"] == "error")
    if errors:
        print("Checks that failed to run: %d (see the log)." % errors)
    print("Went out without a logged reason (let through; the log does not say whether it then succeeded): %d" % len(gone))
    for g in gone[-20:][::-1]:
        print("  " + g)
    print("The plugin asks no reason for messages, so every message let through is listed.")
    print("\n".join(holds.lines() + rules.unchecked()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
