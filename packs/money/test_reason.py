"""A tool the person named as paid for each call needs a reason. Nothing is called."""
import json, os, subprocess, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT, Base

TOOL = "mcp__search__look_up"


class Reason(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def named(self, *names):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["money"]["money_tools"] = list(names)
        self.put(path, json.dumps(d))

    def log_reason(self, *args):
        script = os.path.join(ROOT, "packs", "money", "reason.py")
        return subprocess.run([sys.executable, script] + list(args), cwd=self.p, env=self.env, capture_output=True, text=True)

    def passes(self, r):
        self.assertNotEqual(r.returncode, 2, r.stderr)      # 3 is the question asked once about a tool not seen before

    def test_empty_at_the_start(self):
        self.passes(self.hook(TOOL, {"q": "ferns"}))

    def test_no_reason_is_refused_and_says_how(self):
        self.named(TOOL)
        r = self.hook(TOOL, {"q": "ferns"})
        self.assertRefused(r, "money/no-reason")
        self.assertIn('reason.py" %s' % TOOL, r.stderr)
        for short in ({"reason": ""}, {"reason": "x"}, {"why": 3}):
            self.assertRefused(self.hook(TOOL, dict(short, q="ferns")), "money/no-reason")

    def test_a_reason_in_the_call(self):
        self.named("mcp__search__*")
        for key in ("reason", "why", "objective", "purpose"):
            self.passes(self.hook(TOOL, {"q": "ferns", key: "the person asked for compost prices"}))

    def test_a_logged_line_counts_for_ten_minutes(self):
        self.named(TOOL, "mcp__maps__find")
        self.assertNotEqual(self.log_reason(TOOL, "no").returncode, 0)
        r = self.log_reason(TOOL, "the person asked for compost prices")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.passes(self.hook(TOOL, {"q": "ferns"}))
        self.assertRefused(self.hook("mcp__maps__find", {"q": "mill"}), "money/no-reason")
        path = os.path.join(self.p, ".rulestop", "state", "money-reasons.json")
        d = json.loads(self.get(path))
        d[TOOL] = time.time() - 601
        self.put(path, json.dumps(d))
        self.assertRefused(self.hook(TOOL, {"q": "ferns"}), "money/no-reason")

    def test_the_command_is_allowed_to_the_agent(self):
        self.named(TOOL)
        self.assertAllowed(self.bash('python3 "%s" %s "compost prices for the order"' % (
            os.path.join(ROOT, "packs", "money", "reason.py"), TOOL)))

    def test_other_work_passes(self):
        self.named(TOOL)
        for tool, ti in [("mcp__search__list", {}), ("mcp__maps__find", {"q": "mill"}), ("mcp__mail__search", {"q": "x"}),
                         ("Grep", {"pattern": "look_up"}), ("Read", {"file_path": "a.txt"}), ("WebSearch", {"query": "compost"}),
                         ("WebFetch", {"url": "https://example.com"})] + [("Bash", {"command": c}) for c in (
                             "ls", "git status", "echo " + TOOL, "grep -rn look_up .", "cat notes.txt", "python3 -V", "pwd",
                             "git log --oneline", "git diff", "wc -l a.txt", "find . -name '*.py'", "du -sh .", "date")]:
            self.passes(self.hook(tool, ti))
# rulestop: whole
