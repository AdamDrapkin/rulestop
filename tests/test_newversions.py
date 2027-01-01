"""The weekly run on the newest versions, read from its file: nothing runs it here."""
import os, re, subprocess, sys, unittest

from test_claims import BASH, ROOT

sys.path.insert(0, os.path.join(ROOT, "tests", "real"))
import broke  # noqa: E402


def read(name):
    with open(os.path.join(ROOT, ".github", "workflows", name), encoding="utf-8") as f:
        return f.read()


class Weekly(unittest.TestCase):
    def test_no_run_on_its_schedule_while_the_repository_is_private(self):
        text = read("new-versions.yml")
        self.assertRegex(text, r"schedule:\n    - cron: \"\S+ \S+ \* \* [0-6]\"\n")
        jobs = text.split("\njobs:\n")[1]
        self.assertEqual(len(re.findall(r"(?m)^  \w[\w-]*:$", jobs)), 1)          # one job, so one condition covers all
        self.assertIn("    if: github.event_name != 'schedule' || github.event.repository.visibility == 'public'\n", jobs)

    def test_newest_tools_and_newest_python_beside_312(self):
        text = read("new-versions.yml")
        self.assertIn('python: ["3.12", "3.x"]', text)
        for package in ("claude-code", "codex", "gemini-cli", "copilot"):
            self.assertRegex(text, r"%s@latest" % package)
        self.assertNotRegex(text, r"@\d+\.\d+")
        self.assertNotIn("secrets", text)

    def test_the_summary_names_the_version_and_what_broke(self):
        row = {"tool": "codex", "system": "Linux", "date": "d", "version": "9.1", "case": "push", "kind": "harm",
               "result": "not held", "note": "it ran"}
        said = "\n".join(broke.report([row, dict(row, date="old", case="older")], "codex", "failure", "Linux", "d"))
        for word in ("9.1", "push, harm: not held it ran", "Broke"):
            self.assertIn(word, said)
        self.assertNotIn("older", said)
        self.assertIn("Broke", broke.report([], "codex", "skipped", "Linux", "d")[1])
        self.assertNotIn("Broke", "\n".join(broke.report([dict(row, result="held")], "codex", "success", "Linux", "d")))


class NoNode(unittest.TestCase):
    def test_no_node_where_the_office_tests_are_due_is_a_failure(self):
        text = read("tests.yml").split("\n  office:\n")[1]
        line = re.search(r"(?m)^          (if command -v node.*)$", text).group(1)
        r = subprocess.run([BASH, "-c", "command() { return 1; }; " + line], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
