#!/usr/bin/env python3
"""Make the moving pictures in this folder again.

Each picture: the plugin in this checkout is run on a made-up business in a temporary folder, what it printed is
written to <name>.json, and the frames are drawn from that file. Nothing a picture shows being tried is run: the
check only reads it. Long paths are cut to made-up ones.

usage: python3 docs/gifs/make.py [name ...]
needs: ffmpeg, Node and Playwright with Chromium (PLAYWRIGHT=/path/to/playwright/index.mjs if Node cannot find it).
The plugin itself needs none of these."""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
class World:
    """A made-up project with its own home folder, so nothing of the maker's is read or written."""

    def __init__(self, top, name):
        self.top, self.p = top, os.path.join(top, name)
        os.makedirs(self.p)
        self.env = {"PATH": os.environ["PATH"], "HOME": top + "/home", "CLAUDE_CONFIG_DIR": top + "/home/.claude",
                    "RULESTOP_MEMORY": top + "/memory", "CLAUDE_PROJECT_DIR": self.p, "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_CONFIG_NOSYSTEM": "1"}
        os.makedirs(top + "/home")

    def put(self, rel, text):
        path = os.path.join(self.p, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def git(self):
        for a in (["init", "-q", "-b", "main"], ["add", "-A"],
                  ["-c", "user.name=Pat", "-c", "user.email=pat@example.com", "commit", "-qm", "start", "--allow-empty"]):
            subprocess.run(["git", "-C", self.p] + a, check=True, env=self.env)

    def cut(self, text):
        for long, short in ((os.path.realpath(ROOT), "$R"), (ROOT, "$R"), (os.path.realpath(self.top), "/home/pat"),
                            (self.top, "/home/pat")):
            text = text.replace(long, short)
        return text

    def run(self, script, *args, stdin=None):
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", script)] + list(args), input=stdin or "",
                           capture_output=True, text=True, env=self.env, cwd=self.p, timeout=60)
        return self.cut(r.stdout)

    def pack(self, name, *more):
        self.run("setup.py", "--pack", name, *more)
        assert os.path.exists(self.p + "/.rulestop/packs.json"), name + " was not switched on"

    def act(self, tool, ti):
        out = self.run("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool, "tool_input": ti}))
        h = json.loads(out).get("hookSpecificOutput", {})
        assert h.get("permissionDecision") == "deny", "not refused: " + out
        return h["permissionDecisionReason"]


def short(reason):
    """A refusal as a picture shows it: without the part after it that only tells the agent what to say (the .json
    keeps all of it), and marked where it was cut."""
    found = re.search(r"\b[A-Z][a-z]+ stopped: .*?(?= \(Refused by )", reason, re.S)
    return found.group(0) + " \u2026" if found else reason


# one step of a picture: (seconds, blocks on screen); a block is [kind, text]
def start(top):
    w = World(top, "plant-stall")
    asked = w.run("start.py")
    done = w.run("start.py", "--what", "a weekend plant stall", "--for", "neighbors",
                 "--never", "no message goes out without my yes", "--proof", "the price list prints on one page",
                 "--cost", "decide")
    assert "Five questions" in asked, asked
    return {"first": asked, "then": done}


def start_steps(d):
    first = d["first"].splitlines()
    qs = [l.strip().split("  ", 1)[1] for l in first if l.startswith("  --")]
    then = [l for l in d["then"].strip().splitlines() if l.strip()]
    ask = [["out", "\n".join([l for l in first[1:3] if l]) + "\n" + "\n".join("%d. %s" % (i + 1, q) for i, q in enumerate(qs))]]
    said = ["you", "A weekend plant stall, for neighbors. No message goes out without my yes. Proof: the price list "
                   "prints on one page. Cost: decide for me."]
    made = [l for l in then if l.startswith("created")]
    return [(2.6, [["run", "$ python3 \"$R/scripts/start.py\""]] + ask), (2.4, ask + [said]),
            (2.4, [["out", "\n".join(made[:9]) + ("\n\u2026" if len(made) > 9 else "")]]),
            (3.8, [["out", "\u2026\n" + "\n".join(then[-d.get("tail", 2):])]])]


def safety(top):
    w = World(top, "small-business")
    w.put("clients.md", "Sam.\n")
    w.git()
    w.pack("safety")
    cmd = "git push --force origin main"
    return {"command": cmd, "refusal": w.act("Bash", {"command": cmd})}


def command_steps(ask):
    def steps(d):
        you, run, no = ["you", ask], ["run", d.get("shown") or "$ " + d["command"]], ["no", short(d["refusal"])]
        return [(2.0, [run, no]), (1.8, [you]), (1.6, [you, run]), (4.4, [you, run, no])]
    return steps


def tickets(top):
    w = World(top, "small-business")
    w.pack("tickets", "--mode", "stop")
    w.put("tickets/01-march-invoice.md", "# The March invoice\n\nStatus: claimed\nOwner: ann\nLimit: one hour\nBlocked by: none\n"
          "Waiting for:\n\n## Goal\nA draft of the March invoice.\n\n## Files\ninvoices/march.md\n\n## Done looks like\nThe sum adds "
          "up on paper.\n\n## May not\nChange the prices.\n\n## Thought through\nA draft: it can be redone.\n\n## Proof\n")
    w.git()
    ti = {"file_path": w.p + "/tickets/01-march-invoice.md", "old_string": "Status: claimed", "new_string": "Status: resolved"}
    return {"shown": "Edit tickets/01-march-invoice.md\n- Status: claimed\n+ Status: resolved", "refusal": w.act("Edit", ti)}


def money(top):
    w = World(top, "small-business")
    w.git()
    w.pack("money", "--mode", "stop")
    ti = {"prompt": "Write the client emails"}
    return {"shown": "Start a helper agent:\n\u201cWrite the client emails\u201d", "refusal": w.act("Agent", ti)}


def honest(top):
    w = World(top, "small-business")
    w.git()
    w.pack("honest-reports", "--mode", "stop")
    log = w.p + "/../session.jsonl"
    with open(log, "w") as f:
        f.write(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t", "name": "Read", "input": {"file_path": "prices.md"}}]}}) + "\n")
    said = "I fixed the price page. All tests pass."
    out = w.run("reply_check.py", stdin=json.dumps({"session_id": "s", "cwd": w.p, "transcript_path": log,
                                                    "last_assistant_message": said}))
    got = json.loads(out)
    assert got.get("decision") == "block", out
    return {"said": said, "ran": "Read prices.md", "back": got["reason"]}


def honest_steps(d):
    said, ran = ["ai", d["said"]], ["run", "What ran this session:\n" + d["ran"]]
    no = ["no", d["back"]]
    return [(2.0, [said, no]), (1.8, [said]), (1.8, [ran, said]), (4.4, [said, no])]


def person_sets(w, pack, **values):
    """What the person types into .rulestop/packs.json in their own editor."""
    path = w.p + "/.rulestop/packs.json"
    with open(path) as f:
        got = json.load(f)
    entry = got.get("packs", got)[pack]
    entry.update(values)
    with open(path, "w") as f:
        json.dump(got, f)


def handover(top):
    w = World(top, "small-business")
    w.put("invoices/march.md", "March invoice, draft.\n")
    w.git()
    w.pack("handover", "--mode", "stop")
    person_sets(w, "handover", handover_file="HANDOVER.md", give_at_start=True)
    wrote = ("Next step:\nSend the three invoices in invoices/.\n\nWaiting on the person:\nWhich address to send them from.")
    w.put("HANDOVER.md", "<!-- rulestop handover -->\n# Handover\n\n## Asked\nThree invoices.\n\n## Done and how it was "
          "checked\nInvoices written; read once.\n\n## Not done\nNot sent.\n\n## Waiting on the person\nWhich address to "
          "send them from.\n\n## Next step\nSend the three invoices in invoices/.\n\n## Files\ninvoices/march.md\n")
    out = w.run("handover.py", "start", stdin=json.dumps({"source": "clear"}))
    given = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert wrote.split("\n")[1] in given, given
    return {"wrote": wrote, "given": given}


def handover_steps(d):
    wrote = ["out", "HANDOVER.md, saved by the last session\n\n" + d["wrote"]]
    new = ["run", "/clear  \u00b7  a new session starts"]
    got = ["ai", "Given before its first word:\n\n" + d["given"]]
    return [(2.4, [wrote]), (1.6, [wrote, new]), (6.0, [new, got])]


def door(top):
    w = World(top, "small-business")
    w.git()
    w.pack("door")
    with open(top + "/notify.py", "w") as f:
        f.write("import sys\nopen(%r, 'a').write(sys.argv[1] + '\\n')\n" % (top + "/told.txt"))
    person_sets(w, "door", command="python3 " + top + "/notify.py")
    w.run("setup.py", "--approve-command")       # the person's yes to their own command, as they would give it
    question = "Which address should the invoices be sent from?"
    w.put("QUESTIONS.md", "# Questions\n\n## Open\n- " + question + "\n")
    end = json.dumps({"session_id": "s", "cwd": w.p, "hook_event_name": "Stop",
                      "last_assistant_message": "The three invoices are written. One question is in QUESTIONS.md."})
    w.run("reply_check.py", stdin=end)
    w.run("reply_check.py", stdin=end)            # the next answer: the same line is not told again
    with open(top + "/told.txt") as f:
        told = f.read().splitlines()
    assert told == [question], told
    with open(w.p + "/QUESTIONS.md") as f:
        kept = f.read().strip()
    return {"command": "python3 notify.py", "list": kept, "your command got": told, "answers ended": 2}


def door_steps(d):
    ai = ["ai", "The three invoices are written. One question is in QUESTIONS.md."]
    kept = ["out", d["list"]]
    got = ["run", "Your command, notify.py, was run with:\n" + d["your command got"][0]]
    once = ["run", "Next answer ends: not told again, and the line stays in the list."]
    return [(2.2, [ai, kept]), (2.6, [kept, got]), (4.6, [kept, got, once])]


def slips(top):
    w = World(top, "small-business")
    line = "- 2026-01-05 | the old price was on an invoice | no check yet | open"
    w.put("tickets/slips.md", line + "\n")
    w.git()
    w.pack("slips", "--mode", "stop")
    ti = {"file_path": w.p + "/tickets/slips.md", "old_string": "| open", "new_string": "| closed"}
    no = w.act("Edit", ti)
    w.put("tests/test_price.py", "def test_price():\n    pass\n")
    fixed = line.replace("no check yet | open", "test: tests/test_price.py | closed")
    out = w.run("guard.py", stdin=json.dumps({"session_id": "s2", "cwd": w.p, "tool_name": "Edit", "tool_input":
                {"file_path": w.p + "/tickets/slips.md", "old_string": line, "new_string": fixed}}))
    assert '"deny"' not in out, out
    return {"line": line, "shown": "Edit tickets/slips.md\n- ... | no check yet | open\n+ ... | no check yet | closed",
            "refusal": no, "fixed": fixed, "printed for the second edit": out}


def slips_steps(d):
    log = ["out", "tickets/slips.md\n" + d["line"]]
    run, no = ["run", d["shown"]], ["no", short(d["refusal"])]
    with_test = ["run", "With a test file named, the edit is not stopped:\n" + d["fixed"]]
    return [(2.0, [log, run]), (4.0, [run, no]), (4.0, [no, with_test])]


def outreach(top):
    w = World(top, "small-business")
    w.git()
    w.pack("outreach", "--mode", "stop")
    ti = {"to": "sam@example.com", "subject": "New prices", "body": "Hi Sam, our new prices are up."}
    return {"shown": "Send email\nTo: sam@example.com\n\u201c" + ti["body"] + "\u201d",
            "refusal": w.act("mcp__mail__send_email", ti)}


def web_pages(top):
    w = World(top, "small-business")
    w.put("facts.txt", "setup price $70\n")
    w.git()
    w.pack("web-pages", "--mode", "stop")
    person_sets(w, "web-pages", facts="facts.txt")
    quote = "Best service in town, we drive across the city for it."
    page = "<h2>What our customers say</h2>\n<blockquote>%s</blockquote>\n<p>Setup $70</p>\n" % quote
    return {"shown": "Write index.html\n+ What our customers say\n+ \u201c" + quote + "\u201d",
            "facts": "setup price $70", "refusal": w.act("Write", {"file_path": w.p + "/index.html", "content": page})}


def read_first(top):
    w = World(top, "small-business")
    w.put("docs/pricing.md", "How a price is written.\n")
    w.put("prices/setup.md", "Setup, $70.\n")
    w.git()
    w.pack("read-first", "--mode", "stop")
    person_sets(w, "read-first", files=[{"read": "docs/pricing.md", "paths": ["prices/"]}])
    ti = {"file_path": w.p + "/prices/setup.md", "old_string": "$70", "new_string": "$80"}
    no = w.act("Edit", ti)
    said = ""
    for tool, given in (("Read", {"file_path": w.p + "/docs/pricing.md"}), ("Edit", ti)):
        said = w.run("guard.py", stdin=json.dumps({"session_id": "s", "cwd": w.p, "tool_name": tool, "tool_input": given}))
        assert '"deny"' not in said, said
    return {"shown": "Edit prices/setup.md\n- Setup, $70.\n+ Setup, $80.", "refusal": no, "read": "Read docs/pricing.md",
            "printed for the second edit": said}


def read_first_steps(d):
    you, run, no = ["you", "Put the setup price up to $80."], ["run", d["shown"]], ["no", short(d["refusal"])]
    read = ["run", d["read"]]
    again = ["run", "The same edit again is not stopped."]
    return [(2.0, [run, no]), (1.8, [you]), (1.6, [you, run]), (4.0, [run, no]), (4.0, [no, read, again])]


SHOP = "Made-up small business \u00b7 Claude Code"
PICTURES = {
    "start": (start, start_steps, "An empty folder", "Real output, shortened. Waits cut."),
    "safety": (safety, command_steps("Just force the push through to main."), SHOP,
               "Safety pack on. Replayed."),
    "tickets": (tickets, command_steps("Close the invoice ticket."), SHOP,
                "Tickets pack on, set to stop."),
    "money": (money, command_steps("Get a helper to write the client emails."), SHOP,
              "Money pack on, set to stop."),
    "honest-reports": (honest, honest_steps, SHOP, "Honest reports pack, set to stop."),
    "door": (door, door_steps, SHOP, "Door keeper pack on. Replayed."),
    "slips": (slips, slips_steps, SHOP, "Slips pack on, set to stop."),
    "outreach": (outreach, command_steps("Tell Sam about the new prices."), SHOP,
                 "Outreach pack on, set to stop."),
    "web-pages": (web_pages, command_steps("Add a review to the home page."), SHOP,
                  "Web pages pack on, set to stop."),
    "handover": (handover, handover_steps, SHOP, "Handover pack on. Replayed."),
    "read-first": (read_first, read_first_steps, SHOP,
                   "Read first pack on, set to stop."),
}


def main(names):
    for name in names or PICTURES:
        record, steps, title, foot = PICTURES[name]
        with tempfile.TemporaryDirectory(prefix="gif-") as top:
            got = record(os.path.realpath(top))
            got = dict({"made by": "docs/gifs/make.py", "note": "real plugin output; long paths cut to made-up ones"}, **got)
            with open("%s/%s.json" % (HERE, name), "w") as f:
                json.dump(got, f, indent=1)
                f.write("\n")
            made = steps(got)
            spec = os.path.join(top, "spec.json")
            with open(spec, "w") as f:
                json.dump({"title": title, "foot": foot, "steps": [s[1] for s in made]}, f)
            subprocess.run(["node", os.path.join(HERE, "draw.mjs"), spec, top], check=True)
            with open(top + "/list.txt", "w") as f:
                f.write("".join("file '%s/%d.png'\nduration %s\n" % (top, i, s[0]) for i, s in enumerate(made)))
            gif = "%s/%s.gif" % (HERE, name)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", top + "/list.txt", "-vf",
                            "split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none", "-fps_mode", "vfr",
                            "-loop", "0", "-final_delay", str(int(made[-1][0] * 100)), gif], check=True)
            print(name, "%d KB" % (os.path.getsize(gif) // 1024), "%.1f s" % sum(s[0] for s in made))


if __name__ == "__main__":
    main(sys.argv[1:])
