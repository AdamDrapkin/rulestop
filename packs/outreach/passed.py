"""passed.py <mark>: records a second pass on one waiting message, and shows the recipient and words it is for.
passed.py --show <mark>: only shows it, for the one who is to read it before passing it.
The mark is the one the refusal named. A changed word or recipient makes another mark, which has no pass."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import behind, lib  # noqa: E402


def main(argv):
    argv, elsewhere = behind.only_here(argv, lib.project())      # before the mark is looked at
    if elsewhere:
        print(elsewhere)
        return 2
    show = "--show" in argv
    marks = [a for a in argv if a != "--show"]
    if len(marks) != 1:
        print("usage: passed.py [--show] <mark from the refusal>")
        return 2
    mark = marks[0]
    with lib.State("outreach-waiting") as waiting:
        message = waiting.get(mark) if show else waiting.pop(mark, None)
        if message and show:
            message["shown"] = time.time()
    if not message:
        print("No message is waiting under %r. Send it once, and the refusal names its mark." % mark)
        return 1
    if not show:
        with lib.State("outreach-passed") as passed:
            passed[mark] = time.time()
    print("%s\nTo: %s\n\n%s" % ("Not passed yet, only shown." if show else "Passed, for this and nothing else.",
                                ", ".join(message["to"]) or "(not named in the call)", message["words"]))
    if message.get("call"):                      # a second reader's note covers every field, so every field is shown
        print("\nThe whole call:\n%s" % json.dumps(message["call"], indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
