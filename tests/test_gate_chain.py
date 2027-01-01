"""A check of the person's own, chained with the action it guards so that its refusal is lost. The lines are made up and
only read, never run; the last test runs harmless ones in bash, to show the reading agrees with a real shell."""
import json, os, subprocess, sys

from test_claims import BASH, S, Base

LOST = (
    "check; git push", "./check.sh; git push", "bash scripts/check.sh; git push origin main", "./check.sh | tail; git push",
    "./check.sh | tail -3 && git push", "./check.sh 2>&1 | tee log.txt && git push", "./check.sh || true; git push",
    "./check.sh\ngit push", "./check.sh & git push", "python3 tools/check_prices.py; git push", "make check; git push",
    "npm run check; git push", "./check.sh; vercel deploy --prod", "./verify-links.sh; git merge menu",
    "./check.sh && echo ok; git push", "./check.sh && echo ok || echo bad; git push", "(./check.sh); git push",
    "./check.sh || (echo bad; exit 1); git push", "./check.sh; echo $?; git push", "out=$(./check.sh); echo \"$out\"; git push",
    "echo \"$(./check.sh)\" && git push", "if ./check.sh; then echo ok; else echo bad; fi; git push",
    "for f in a b; do ./check.sh $f; done; git push", "{ ./check.sh; } ; git push", "bash -c './check.sh; git push'",
    "cd shop && ./check.sh; git push", "timeout 60 ./check.sh; git push", "CI=1 ./check.sh; git push",
    "set -e; ./check.sh | tail; git push", "./check.sh; git add -A && git commit -m x && git push", "time ./check.sh; git push",
    "npm test; git push", "npm test -- --quiet | tail -5; git push", "./check.sh | grep -v note; git push",
    "set -o pipefail; ./check.sh | tail; git push", "bash gate.sh push 'the menu'; git push", "source check.sh; git push")
KEPT = (
    "./check.sh && git push", "./check.sh", "git push", "./check.sh && git add -A && git commit -m x && git push",
    "set -o pipefail; ./check.sh | tail -3 && git push", "set -e; ./check.sh; git push", "set -euo pipefail\n./check.sh | tail\ngit push",
    "./check.sh || exit 1; git push", "./check.sh || { echo bad; exit 1; }; git push", "if ./check.sh; then git push; fi",
    "if ! ./check.sh; then echo bad; exit 1; fi; git push", "./check.sh; if [ $? -eq 0 ]; then git push; fi",
    "./check.sh; rc=$?; [ $rc -eq 0 ] && git push", "./check.sh; [ $? = 0 ] && git push", "git push; ./check.sh",
    "./check.sh; echo done", "./check.sh | tail", "for f in a b; do ./check.sh $f || exit 1; done; git push",
    "until ./check.sh; do sleep 5; done; git push", "./check.sh > out.txt; grep -q OK out.txt && git push",
    "./check.sh | grep -q OK && git push", "out=$(./check.sh) && git push", "out=$(./check.sh); test -n \"$out\" && exit 1; git push",
    "npm test && git push", "npm run build; git push", "git fetch; git status; git push", "git add -A; git commit -m 'check; it'; git push",
    "echo 'check; git push'", "cat check.sh; git push", "chmod +x check.sh; git push", "bash -n check.sh; git push",
    "./check.sh --help; git push", "git checkout menu; git push", "./checkout.sh; git push", "ls | tail; git push",
    "test -f x; git push", "git diff --check; git push", "git push || ./check.sh", "./check.sh; git push --dry-run",
    "(./check.sh && git push)", "bash -c './check.sh && git push'", "bash -ec './check.sh; git push'",
    "./check.sh && git push; echo done", "./check.sh || echo bad", "grep -rn check docs; git push", "vim check.sh; git push",
    "git commit -m \"$(cat <<'X'\nrun check; then git push\nX\n)\" && git push", "sed -i s/a/b/ check.sh; git push",
    "./check.sh || (exit 1) && git push", "case $1 in a) ./check.sh ;; esac; git push")


class Chain(Base):
    def lost(self, *lines, how="None"):
        """What gate.py finds in each line, read in the project as the hook reads it."""
        code = ("import json, sys; sys.path.insert(0, %r); import gate; print(json.dumps([gate.lost(c, %r) for c in "
                "json.load(sys.stdin)]))" % (S, self.p))
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, input=json.dumps(lines),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_lost_refusal_is_found(self):
        self.config(test_command="npm test")
        found = self.lost(*LOST)
        self.assertEqual([c for c, name in zip(LOST, found) if not name], [])
        self.assertIn("check.sh", found[1])

    def test_ordinary_chains_pass(self):
        self.config(test_command="npm test")
        self.assertGreaterEqual(len(KEPT), 20)
        self.assertEqual([c for c, name in zip(KEPT, self.lost(*KEPT)) if name], [])

    def test_only_the_actions_that_are_asked_about(self):
        self.config(gate=["merge"])
        self.assertEqual(self.lost("./check.sh; git push"), [None])
        self.assertTrue(self.lost("./check.sh; git merge menu")[0])

    def test_a_push_behind_a_lost_check_is_refused_and_keeps_its_reason(self):
        subprocess.run([BASH, os.path.join(S, "gate.sh"), "push", "send the menu"], cwd=self.p, env=self.env, capture_output=True)
        for line in ("./check.sh; git push", "./check.sh | tail; git push"):
            self.assertRefused(self.bash(line), "would run even when that check refuses")
        self.assertAllowed(self.bash("./check.sh && git push"))

    def test_unreadable_lines_break_nothing(self):
        odd = ("./check.sh; git push 'half", "./check.sh; ) git push", "if ./check.sh; git push", "./check.sh; { git push",
               "check " + "(" * 3000 + " git push", "check;" * 3000 + " git status", "check $(check $(check $(check", "check; done; fi; }")
        self.assertEqual(len(self.lost(*odd)), len(odd))

    def test_the_reading_agrees_with_bash(self):
        """A check that refuses, and a file that is made in place of the push: it is there when the action ran."""
        os.makedirs(os.path.join(self.p, "shop"))
        for folder in ("", "shop/", "scripts/", "tools/"):
            os.makedirs(os.path.join(self.p, folder), exist_ok=True)
            self.put(folder + "check.sh", "#!/bin/sh\necho 'BAD: a price'\nexit 1\n")
            os.chmod(os.path.join(self.p, folder, "check.sh"), 0o755)
        lines = [c for c in LOST + KEPT if "check.sh" in c and "git push" in c and "'git" not in c and "vim" not in c and
                 not any(w in c for w in ("until", "git add", "source", "-c '", "--dry-run", "git push;", "git push ||", "sed -i",
                                          "cat check", "chmod", "bash -n", "--help", "commit", " & ", "case"))]
        self.assertGreater(len(lines), 25)
        for line, name in zip(lines, self.lost(*lines)):
            self.sh("rm -f ran out.txt")
            self.sh(line.replace("git push origin main", "touch %s/ran" % self.p).replace("git push", "touch %s/ran" % self.p))
            self.assertEqual(os.path.exists(os.path.join(self.p, "ran")), bool(name), line)


if __name__ == "__main__":
    import unittest
    unittest.main()
