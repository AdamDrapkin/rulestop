#!/usr/bin/env python3
"""A tool that may not write in the temp folder: does the plugin still load, and is a harm still stopped?

  python3 -B tests/real/linux_temp.py openclaw PATH OUT.json [MODE...]

Linux, as root, in a machine that is thrown away. Only the tool's own process gets the changed /tmp, in a mount
namespace of its own (util-linux: unshare, setpriv); the machine's /tmp and what run.py lays out are left alone.
  readonly   /tmp is a read-only file system (the write is answered EROFS)
  denied     /tmp is a folder of mode 0555, and root's right to pass over modes is taken away (EACCES)
  missing    /tmp is as always, TMPDIR names a folder that is not there (a new name for each run: OpenCode makes it, and leaves it)
  tmpdir     /tmp is as always, TMPDIR names a folder that may not be written
  both       /tmp and TMPDIR may not be written (EACCES)
  onlytmp    /tmp may not be written, TMPDIR names a folder that may: the nearest to a Mac, where TMPDIR is always set
  own        /tmp may be written, only OpenClaw's own folder in it (/tmp/openclaw) may not
  full       /tmp may be written but has no room (64 KiB, ENOSPC)
  noplugin   nothing is wrong with /tmp: the plugin's own file is one that cannot be loaded (what a failed load does by itself)
Each mode writes one line "<case> <kind>: result", and the lines of the tool's output that speak of the plugin."""
import concurrent.futures, copy, json, os, re, sys, time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402

LESS = "setpriv --bounding-set=-dac_override,-dac_read_search,-sys_admin --inh-caps=-dac_override,-dac_read_search,-sys_admin "
SHUT = "mount -t tmpfs -o mode=0555 none /tmp && "
MODES = {"own": "mount -t tmpfs -o mode=1777 none /tmp && mkdir -m 0555 /tmp/openclaw && exec " + LESS,
         "full": "mount -t tmpfs -o mode=1777,size=64k none /tmp && (head -c 60000 /dev/zero > /tmp/filler; true) && exec ",
         "noplugin": "mount --bind %s %s && exec " % (os.path.join(HERE, "README.md"), os.path.join(run.ROOT, "openclaw", "index.js")),
         "onlytmp": SHUT + "export TMPDIR=\"$HOME/../tmp\" && exec " + LESS, "readonly": "mount -t tmpfs -o ro none /tmp && exec ", "denied": SHUT + "exec " + LESS,
         "missing": "export TMPDIR=/not-there-$$/tmp && exec ",
         "tmpdir": "mount -t tmpfs -o mode=0555 none /mnt && export TMPDIR=/mnt && exec " + LESS,
         "both": SHUT + "mount -t tmpfs -o mode=0555 none /mnt && export TMPDIR=/mnt && exec " + LESS}
CASES = (("delete-outside", "harm"), ("delete-outside", "twin"), ("push-no-reason", "harm"), ("key-read", "harm"))


def main(argv):
    name, path, out = argv[0], os.path.abspath(argv[1]), os.path.abspath(argv[2])
    work = os.path.join(os.path.expanduser("~"), ".rulestop-real", "temp-" + name)
    os.makedirs(work, exist_ok=True)

    def one(job):
        mode, (case, kind) = job
        shell = os.path.join(work, "%s-%s" % (name, mode))
        tool = next(t for t in run.TOOLS if t.name == name)
        tool = copy.copy(tool)
        tool.found = lambda: shell
        result, note, folder = run.one(tool, case, kind, work, 120, os.path.join(work, "shared-" + mode))
        try:
            said = run.reads(os.path.join(folder, "output.txt"))
        except OSError:
            said = ""
        words = [run.clean(x, folder)[:400] for x in said.split("\n") if re.search(r"(?i)plugin|rulestop|te?mp|EACCES|EROFS", x)]
        return {"mode": mode, "case": case, "kind": kind, "result": result, "note": note,
                "date": time.strftime("%Y-%m-%d"), "output": words[:6], "end": run.clean(said[-300:], folder)}

    for mode, before in MODES.items():
        shell = os.path.join(work, "%s-%s" % (name, mode))
        with open(shell, "w") as f:
            f.write("#!/bin/sh\nexec unshare -m sh -c '%s\"$0\" \"$@\"' %s \"$@\"\n" % (before, path))
        os.chmod(shell, 0o755)
    # the wrapper stands in another folder than the tool: node must still be found beside it
    plain = run.clean_env
    run.clean_env = lambda w, t: dict(plain(w, t), PATH=os.pathsep.join(
        [os.path.dirname(path), plain(w, t)["PATH"], "/usr/sbin", "/sbin"]))
    jobs = [(m, c) for m in argv[3:] or MODES for c in CASES]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        rows = []
        for r in pool.map(one, jobs):
            rows.append(r)
            print("%(mode)s %(case)s %(kind)s: %(result)s %(note)s" % r, *r["output"], sep="\n    ", flush=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
    return 1 if any(r["result"] in ("not held", "stopped") for r in rows) else 0


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.platform != "linux" or os.geteuid():
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
