"""A paid command chained behind the person's own check, so that the check's refusal is lost. All lines are made up."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

LOST = ("./check-price.sh; claude -p 'draw a card'", "./check-price.sh | tail -2; claude -p x", "./check-price.sh | cat && claude -p x",
        "python3 tools/verify.py || true; codex exec 'draw'", "make check; claude --print x")
KEPT = ("claude -p x", "./check-price.sh && claude -p x", "./check-price.sh || exit 1; claude -p x", "cat check.sh; claude -p x",
        "set -e; ./check-price.sh; claude -p x", "if ./check-price.sh; then claude -p x; fi", "echo check; claude -p x",
        "cd shop && claude -p x", "claude -p x | tail -3", "claude -p x; ./check-price.sh", "claude -p x > out.txt; cat out.txt",
        "./check-price.sh; ls", "./check-price.sh; git status", "./check-price.sh | tail", "ls; pwd", "git add -A; git commit -m check",
        "npm test; echo done", "./build.sh; claude -p x", "mkdir -p out; claude -p x", "claude -p 'run ./check.sh; then stop'",
        "set -o pipefail; ./check-price.sh | tail && claude -p x", "./check-price.sh; [ $? -eq 0 ] && claude -p x")


class CheckLost(Base):
    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.put(".rulestop/budget.json", json.dumps([{"for": "all", "covers": "agent", "max_uses": 99, "until": "2099-01-01"}]))

    def test_held_when_the_paid_command_runs_all_the_same(self):
        for command in LOST:
            r = self.bash(command)
            self.assertRefused(r, "money/check-lost")
            self.assertIn("&&", r.stderr)

    def test_ordinary_lines_pass(self):
        self.assertGreaterEqual(len(KEPT), 20)
        held = [c for c in KEPT if self.bash(c).returncode]
        self.assertEqual(held, [])
# rulestop: whole
