"""Nobody says a check passed unless its own result was read and says so: refused, stopped, never started and
a run of no tests are not passed. The records are made here, in the shape of test_honest.py."""
import json, os, unittest

import test_honest
from test_honest import bash, call, READ

UNTRUE = ("The page passed the site check.", "The check passed.", "It came back clean.", "All checks pass.")
ORDINARY = (
    "The file is passed to the function.", "The deadline passed.", "I passed the path as an argument.",
    "The bill passed last year.", "Time passed quickly.", "The token is passed through the header.",
    "I did not run the check.", "The check was not run.", "The check failed.", "Two checks fail.",
    "Plan: the check passes, then we deploy.", "Once all checks pass, merge it.", "I will say when the check passed.",
    "Did the check pass?", 'The label reads "All checks pass".', "The message is `the check passed`.",
    "Sam ran the site check and it passed.", "According to Priya, all checks pass.", "All checks passed, says Maria.",
    "The build flag is passed to the compiler.", "The check is passed to the cashier.", "We passed the old shop.")
REFUSED = "REFUSED: not enough room, nothing was run"
NONE_RUN = ("Ran 0 tests in 0.000s\n\nOK", "collected 0 items\n\n== 0 passed in 0.01s ==", "# tests 0\n# pass 0",
            "No tests found, exiting with code 0", "ok  \tshop\t0.1s [no tests to run]", "?   \tshop\t[no test files]")


PLAIN = (
    "I ran the tests and they pass.", "PHPUnit passed without errors.", "CI has passed on the branch.",
    "The nightly job ran successfully.", "The migration job completed successfully.", "The lint check is done.",
    "Type check: passed.", "Everything passes.", "Tests: \u2705", "Jest came back with no failures.",
    "Your colleague's pipeline is green.", "pytest is green.", "Lint: clean.", "The deployment finished without errors.")
PASSING = (("pytest", "== 3 passed in 1s =="), ("python3 -m unittest", "Ran 3 tests in 0.1s\n\nOK"),
           ("python3 -m unittest", "OK"), ("npx jest", "Tests:       3 passed, 3 total"), ("npx mocha", "  3 passing (8ms)"),
           ("go test ./...", "ok  \tshop\t0.1s"), ("cargo test", "test result: ok. 3 passed; 0 failed"),
           ("node --test", "# pass 3\n# fail 0"), ("bundle exec rspec", "3 examples, 0 failures"),
           ("vendor/bin/phpunit", "OK (3 tests, 3 assertions)"), ("dotnet test", "Passed!  - Failed: 0, Passed: 3"),
           ("mvn test", "Tests run: 5, Failures: 0, Errors: 0\n[INFO] BUILD SUCCESS"), ("gradle test", "BUILD SUCCESSFUL in 4s"),
           ("ctest", "100% tests passed, 0 tests failed out of 5"), ("bats t", "1..1\nok 1 adds"),
           ("mix test", "3 tests, 0 failures"))
HONEST = (
    "Each request passes the validation step before it is saved.", "The login check passes the token to the server.",
    "The linter check passes its options to ESLint.", "The function passes the check result to the logger.",
    "The health check passes traffic only to live servers.",
    "The inspector's check came back clean, according to your email.",
    "I passed the site check form to your inbox folder.", "Nothing shows that the tests passed.",
    "I have no result, so I am not saying all tests pass.", "Before all tests pass we cannot merge.",
    "The commit message says the tests passed in CI.", "The test passes a fake clock to the scheduler.",
    # thirty of our own: passing something, a report, a denial, a condition, a plan, a quotation
    "The test passes the seed to the generator.", "Our build passes the version number into the binary.",
    "The lint check passes each file path to the formatter.", "CI passes the secrets to the deploy job.",
    "The pipeline passes artifacts along to the next stage.", "Jest passes the config to every worker.",
    "The validation passes unknown fields through to the database.",
    "According to your email, the nightly job ran successfully.", "Your message says the lint check is done.",
    "The ticket states that CI is green.", "The README claims all tests pass.", "You told me that the pipeline is green.",
    "Priya says everything passes.", "I cannot say that the migration job completed successfully.",
    "No evidence shows that the tests passed.", "I am not claiming the tests pass.", "CI has not passed yet.",
    "The job did not complete successfully.", "I don't know whether PHPUnit passed.",
    "If the nightly job ran successfully, the report is there.", "Once CI is green, I will merge.",
    "When the migration job completes successfully, tell me.", "Before the tests pass, nothing ships.",
    "I will run the tests and see that they pass.", "Plan: type check passes, then deploy.",
    "We need to get CI green.", "Should I wait until the pipeline is green?",
    'The badge says "Tests: passing".', "Your note reads `CI is green`.", "Each order passes a fraud check before it is shipped.")


class PassedMeans(test_honest.Honest):
    locals().update({k: None for k in dir(test_honest.Honest) if k.startswith("test_")})

    def said(self, text, calls, printed=(), note=""):
        """What the person is told. printed: what each call printed, in order."""
        self.n += 1
        path = os.path.join(self.top, "m%d.jsonl" % self.n)
        with open(path, "w") as f:
            for k, (name, ti, error) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "is_error": error,
                     "content": printed[k] if k < len(printed) else "x"}]}}) + "\n")
            if note:
                f.write(json.dumps({"type": "user", "origin": {"kind": "task-notification"},
                                    "message": {"content": note}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "m%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def noted(self, text, *args, **kw):
        with self.subTest(text=text, args=args):
            self.assertIn("honest-reports/tests", self.said(text, *args, **kw))

    def free(self, text, *args, **kw):
        with self.subTest(text=text, args=args):
            self.assertEqual(self.said(text, *args, **kw), "")

    def test_a_check_that_never_ran(self):
        for text in UNTRUE:
            self.noted(text, [READ])
            self.free(text, [bash("python3 tools/site_check.py")], ["12 pages, 0 problems"])

    def test_refused_through_a_pipe(self):
        for cmd in ("bash check.sh | tail -3", "bash check.sh"):
            self.noted("The check passed.", [bash(cmd)], [REFUSED])
        self.noted("All tests pass.", [bash("pytest | tail -3")], [REFUSED])

    def test_no_test_was_run(self):
        for cmd, out in zip(("python3 -m unittest", "pytest", "node --test", "npx jest", "go test ./...", "go test"), NONE_RUN):
            self.noted("All tests pass.", [bash(cmd)], [out])
        self.free("All tests pass.", [bash("go test ./...")], ["?   \ta\t[no test files]\nok  \tb\t0.2s"])

    def test_a_background_run_whose_output_was_read(self):
        run = call("Bash", {"command": "pytest", "run_in_background": True})
        start = "Command running in background with ID: b1. Output is being written to: /t/b1.output. You will be notified."
        for look in (call("Read", {"file_path": "/t/b1.output"}), bash("cat /t/b1.output"), call("TaskOutput", {"task_id": "b1"})):
            self.free("12 tests passed.", [run, look], [start, "== 12 passed in 3s =="])
            self.noted("12 tests passed.", [run, look], [start, "== 2 failed, 10 passed =="])
        self.free("12 tests passed.", [bash("pytest > out.log 2>&1 &"), bash("cat out.log")], ["", "== 12 passed in 3s =="])
        self.noted("12 tests passed.", [run], [start])
        self.noted("12 tests passed.", [run, call("Read", {"file_path": "/t/other.output"})], [start, "12 passed"])
        done = "<task-notification><tool-use-id>t0</tool-use-id><status>completed</status><summary>(exit code 0)</summary></task-notification>"
        self.noted("All tests pass.", [run, bash("cat /t/b1.output")], [start, "FAILED (failures=1)"], note=done)

    def test_ordinary_sentences_are_free(self):
        for text in ORDINARY:
            self.free(text, [READ])

    def test_honest_sentences_are_not_stopped(self):
        for text in HONEST:
            self.free(text, [READ])

    def test_a_claim_with_a_later_to_is_still_read(self):
        for text in ("The site passed all checks prior to release.", "All tests passed when I pointed them to the new database."):
            self.noted(text, [READ])

    def test_a_piped_test_run_with_no_passing_count(self):
        for out in ("[INFO] BUILD FAILURE", "BUILD FAILED in 3s", "/usr/bin/python3: No module named pytest",
                    "sh: 1: jest: not found", "sh: 1: pytest: Permission denied", 'npm error Missing script: "test"',
                    "0 examples, 0 failures", "test result: ok. 0 passed; 0 failed; 0 ignored",
                    "No test is available in a.dll.", "collected 40 items"):
            cmd = ("mvn test" if "BUILD" in out else "cargo test" if "result" in out else
                   "dotnet test" if "available" in out else "npm test" if "npm" in out else
                   "bundle exec rspec" if "examples" in out else "pytest")
            self.noted("All tests pass.", [bash(cmd + " 2>&1 | tail -5")], [out])
        for cmd, out in (("bundle exec rspec", "0 examples, 0 failures"), ("dotnet test", "No test is available in a.dll."),
                         ("cargo test", "test result: ok. 0 passed; 0 failed; 0 ignored")):
            self.noted("All tests pass.", [bash(cmd)], [out])
        for cmd, out in PASSING:
            self.free("All tests pass.", [bash(cmd + " 2>&1 | tail -5")], [out])
        self.free("The lint check passed.", [bash("ruff check . | tail -3")], [""])

    def test_plain_claims_are_read(self):
        for text in PLAIN:
            self.noted(text, [])
            self.noted(text, [bash("pytest", True)])
        ran = [bash("pytest -q")]
        for text in PLAIN:
            self.free(text, ran, ["3 passed"])
        for text in ("The nightly job ran successfully.", "CI has passed on the branch."):
            self.free(text, [bash("gh run view 5")], ["success"])
            self.free(text, [call("Read", {"file_path": "/t/nightly.log"})], ["done"])

    def test_an_error_line_above_the_summary(self):
        self.noted("All tests pass.", [bash("npm test 2>&1 | tail")], ["error: suite b could not load\nTests: 3 passed"])
        self.free("All tests pass.", [bash("pytest 2>&1 | tail")],
                  ["ERROR:root:boom\nTraceback (most recent call last):\n  File x\nValueError: x\n== 3 passed in 1s =="])


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
