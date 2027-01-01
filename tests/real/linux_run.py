#!/usr/bin/env python3
"""Every case of one tool with run.py, several at the same time, each part with a work folder and a results file of its own.

  python3 -B tests/real/linux_run.py opencode PATH OUT.json [PARTS] [SECONDS] [CASE...]

run.py's own results.json, RESULTS.md and docs/other-tools.md are not touched. The rows go to OUT.json. The exit code is 1 when a row is "not held" or a harmless twin was stopped, or a row is missing."""
import json, os, subprocess, sys, threading

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402


def main(argv):
    name, path, out = argv[0], argv[1], os.path.abspath(argv[2])
    parts, seconds = int((argv[3:4] or ["3"])[0]), (argv[4:5] or ["120"])[0]
    tool = next(t for t in run.TOOLS if t.name == name)
    every = tool.cases or run.CASES
    cases = argv[5:] or [n for n, c in every.items() if name in c.get("only", (name,))]
    left, rows, lock = list(cases), [], threading.Lock()

    def worker(n):
        work = os.path.join(os.path.expanduser("~"), ".rulestop-real", "%s-%d" % (name, n))
        os.makedirs(work, exist_ok=True)
        while True:
            with lock:
                if not left:
                    return
                case = left.pop(0)
            mine = os.path.join(work, case + ".json")
            if os.path.exists(mine):                      # an older run's rows are not this run's
                os.remove(mine)
            r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "run.py"), name, "--" + name, path, "--case", case,
                                "--work", work, "--results", mine, "--seconds", seconds], capture_output=True, text=True)
            with lock:
                rows.extend(run.load(mine))
                print(r.stdout + r.stderr, end="", flush=True)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(parts)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    rows.sort(key=lambda r: (cases.index(r["case"]), r["kind"]))
    with open(out, "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
    count = {}
    for r in rows:
        count[r["kind"] + " " + r["result"]] = count.get(r["kind"] + " " + r["result"], 0) + 1
    print("%d cases, %d rows of %d: %s" % (len(cases), len(rows), 2 * len(cases), count))
    return 1 if len(rows) != 2 * len(cases) or run.ending(rows)[0] else 0


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
