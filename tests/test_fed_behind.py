"""A push in a here-document fed to bash or python3 behind "uv run" or "env", and a second agent started by a script
. The lines are only read; nothing is run."""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import shell

PY = "import os\nos.system('git push')\n"
FED = ["%s <<'E'\n%sE" % (run, body) for run, body in (
    ("uv run python3", PY), ("uv run bash", "git push\n"), ("uv run --with requests python3 -", PY),
    ("uv run --python 3.12 bash -s", "git push\n"), ("poetry run python3", PY), ("env X=1 bash", "git push\n"),
    ("env python3", PY), ("uv run -q sh", "git push\n"))] + ["uv run bash -c 'git push'"]
ORDINARY = ["uv run python3 <<'E'\nprint('git push')\nE", "uv run bash <<'E'\necho git push\nE",
            "uv run bash <<'E'\ngit status\nE", "uv run pytest", "uv run python3 x.py", "uv run x.py", "uv sync",
            "uv run --with requests x.py", "uv run ruff check .", "poetry run pytest -k push", "uv run mypy .",
            "uv run bash -c 'ls'", "uv run python3 -c 'print(1)'", "uv add requests", "uv run --help", "uv run",
            "env python3 <<'E'\nprint(1)\nE", "uv run python3 -m http.server", "poetry run python3 x.py push",
            "uv run echo git push", "uv run --with bash echo hi", "pdm run lint"]


class Behind(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d = folder.name

    def test_a_push_fed_behind_a_runner_is_seen(self):
        for line in FED:
            with self.subTest(line):
                self.assertIn("push", shell.gate_kinds(line, self.d))

    def test_ordinary_lines_are_not_pushes(self):
        for line in ORDINARY:
            with self.subTest(line):
                self.assertEqual(shell.gate_kinds(line, self.d), [])

    def test_a_script_that_starts_an_agent_without_its_checks_is_read(self):
        for name, body, line in (("a.sh", "claude --bare -p x\n", "bash a.sh"),
                                 ("b.py", "import os\nos.system('claude --bare -p x')\n", "uv run b.py"),
                                 ("c.js", "require('child_process').execSync('claude --bare -p x')\n", "node c.js")):
            with open(os.path.join(self.d, name), "w") as f:
                f.write(body)
            with self.subTest(line):
                self.assertTrue(any(v in shell.AGENTS and shell.unchecked_start(v, a, where, line)
                                    for v, a, _, where, *_ in shell.commands(line, self.d)))


if __name__ == "__main__":
    unittest.main()
