#!/usr/bin/env python3
"""A note when work stands still: run by the person, in a terminal of their own or by their scheduler.

It looks at two things: when the session last did anything (.rulestop/state/session-record.jsonl) and whether a
ticket is open that does not wait for the person. After "idle_minutes" of the door pack (30 when none) it runs
that pack's command with one sentence; once it ended with 0, not again until the session has done something. A
command that failed is tried again after 1, 5, 15 and then every 15 minutes. It starts
nothing, stops nothing and sends nothing itself. With the night-watch pack on it also proves itself at its start
and once a day, and notes when it last looked.

  watch.py [--project FOLDER] [--once]
  watch.py [--project FOLDER] --prove     plant a fault and follow it to the end; your command gets a test sentence
"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, os, signal, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, packs  # noqa: E402

EVERY, DAY = 60, 86400         # both assumed
STOPPED = []                   # a Ctrl+C that was really sent


def on_ctrl_c(*_):
    STOPPED.append(True)
    raise KeyboardInterrupt


def stopped():
    """A pack's code turns whatever ends it into an error of that pack, Ctrl+C too, and the watch passes errors by.
    Asked after each step, so that the person's Ctrl+C still ends it. A pack that only raises the same thing does not."""
    if STOPPED:
        raise KeyboardInterrupt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", help="the project folder; without it, the one you are in")
    parser.add_argument("--once", action="store_true", help="look one time and end")
    parser.add_argument("--prove", action="store_true", help="test the watch to the end, then end")
    args = parser.parse_args(argv)
    if args.project:
        os.environ["CLAUDE_PROJECT_DIR"] = os.path.abspath(args.project)
    watch = packs.module("night-watch")
    if args.prove:
        results = watch.prove()
        print("\n".join(watch.told_lines(results)))
        if all(held for held, _ in results):
            print("Test passed. The record and what was told are unchanged. Look that the sentence reached you: "
                  "this cannot see that.")
            return 0
        print("The test did not pass.")
        return 1
    if not args.once and not lib.is_set_up():      # nothing would ever come of waiting
        print("%s So there is nothing to watch." % watch.look())
        return 1
    before, proved = None, 0.0
    del STOPPED[:]
    # only the running watch; where Ctrl+C is ignored (started with "&" from a script) it stays ignored
    if not args.once and signal.getsignal(signal.SIGINT) is signal.default_int_handler:
        signal.signal(signal.SIGINT, on_ctrl_c)
    try:
        try:
            if not args.once and lib.is_set_up() and watch.active():
                watch.beat(True, looked=False)      # a watch killed during its first look is named too
        except Exception as e:
            stopped()
            print("The watch could not note itself (%s)." % type(e).__name__, flush=True)
        while True:
            looked = True
            try:
                said = watch.look()
            except Exception as e:                      # a passing fault does not end the watch
                stopped()
                said, looked = "Could not look (%s)." % type(e).__name__, False
            if said != before:
                print(said, flush=True)
            before = said
            try:
                if lib.is_set_up() and watch.active():
                    if not args.once:                   # before the proof, which may throw or be killed
                        watch.beat(True, looked=looked)
                    if not args.once and time.time() - proved >= DAY:
                        proved = time.time()
                        for line in watch.self_proof():
                            print(line, flush=True)
                    if args.once and looked:
                        watch.beat(None)
            except Exception as e:
                stopped()
                print("The watch could not prove or note itself (%s)." % type(e).__name__, flush=True)
            if args.once:                               # a scheduler reads the code: a failed look or command is not 0
                return 1 if said.startswith(("Your command", "Could not look")) else 0
            stopped()
            time.sleep(EVERY)
    except KeyboardInterrupt:                           # the person stopped it: that is not a dead watch
        if not args.once and lib.is_set_up() and watch.active():
            watch.beat(False, looked=False)         # stopping is no look
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
# rulestop: whole
