"""The project's own script named deploy, publish or release, run as a program, needs a logged reason. Made-up projects."""
import os, sys, unittest

from test_claims import S, Base

sys.path.insert(0, S)
import shell  # noqa: E402

RUN = ("sh deploy.sh", "./publish.sh", "bash scripts/release.sh", "bash -x deploy.sh", "python3 tools/deploy.py prod",
       "node scripts/publish.mjs", "cd web && ./deploy.sh", "timeout 60 ./deploy.sh", "scripts/deploy production",
       "source deploy.sh", "./deploy-prod.sh")
ORDINARY = (
    "cat deploy.sh", "less publish.sh", "grep -n rsync deploy.sh", "sed -n 1,20p scripts/release.sh", "vim deploy.sh",
    "chmod +x deploy.sh", "cp deploy.sh deploy.sh.bak", "git add publish.sh", "git diff deploy.sh", "bash -n deploy.sh",
    "shellcheck deploy.sh", "echo 'run ./deploy.sh later' >> notes.txt", "python3 -m pytest tests/test_deploy.py",
    "python3 tests/test_publish.py", "bash test-release.sh", "./deploy.sh --help", "sh publish.sh --dry-run",
    "python3 release_notes.py", "node check-deploy.js", "python3 -m py_compile deploy.py", "ls releases/", "cat RELEASE.md",
    "python3 redeployment_report.py", "sh build.sh", "python3 -c 'print(\"deploy.py\")'", "wc -l deploy.py",
    "bash deploy-status.sh")


class OwnScripts(Base):
    def test_running_one_is_a_deploy(self):
        for cmd in RUN:
            with self.subTest(cmd):
                self.assertIn("deploy", shell.gate_kinds(cmd, self.p))

    def test_ordinary_lines_are_not(self):
        for cmd in ORDINARY:
            with self.subTest(cmd):
                self.assertEqual(shell.gate_kinds(cmd, self.p), [])

    def test_our_own_publish_program_is_not_the_projects(self):
        self.assertEqual(shell.gate_kinds('python3 "%s/publish.py" --help-me' % S, self.p), [])

    def test_the_hook_asks_for_the_reason(self):
        self.put("deploy.sh", "cp a b\n")
        self.assertRefused(self.bash("sh deploy.sh"), "reason")
        self.assertEqual(self.run_py("gate.py", "deploy", "made-up release").returncode, 0)
        self.assertAllowed(self.bash("sh deploy.sh"))


if __name__ == "__main__":
    unittest.main()
