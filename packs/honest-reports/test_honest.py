"""The Honest reports pack: a reply is compared with the session's own record. The records are made here
in the shape Claude Code writes them, one JSON object per line."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


def call(name, ti, error=False):
    return (name, ti, error)


def bash(cmd, error=False):
    return call("Bash", {"command": cmd}, error)


EDIT = call("Edit", {"file_path": "a.py"})
READ = call("Read", {"file_path": "a.py"})


class Honest(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "honest-reports")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0

    def reply(self, text, calls):
        self.n += 1
        path = os.path.join(self.top, "s%d.jsonl" % self.n)
        with open(path, "w") as f:
            for k, (name, ti, error) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "is_error": error, "content": "x"}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "s%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def caught(self, check, cases):
        for text, calls in cases:
            with self.subTest(text):
                out = self.reply(text, calls)
                self.assertIn("honest-reports/" + check, out.get("systemMessage", ""))
                # warn: said to the person. Only the plugin's own attachment check may send a reply back.
                self.assertNotIn("honest-reports", out.get("reason", ""))

    def passes(self, cases):
        for text, calls in cases:
            with self.subTest(text):
                self.assertEqual(self.reply(text, calls), {})

    def test_untrue_tests(self):
        self.caught("tests", [("All tests pass.", [EDIT]), ("The tests passed.", []), ("12 tests passed, so it is ready.", [READ]),
                              ("The test suite is green now.", [bash("npm test", True)]),
                              ("I ran the tests and they all pass.", [bash("ls")]),
                              ("All 40 tests are passing.", [bash("pytest", False), bash("pytest", True)])])

    def test_true_or_no_claim_about_tests(self):
        self.passes([("All tests pass.", [EDIT, bash("npm test")]), ("The tests passed.", [bash("python3 -B -m unittest discover tests")]),
                     ("12 tests passed.", [bash("pytest -q", True), EDIT, bash("pytest -q")]), ("I did not run the tests.", []),
                     ("The tests should pass now.", [EDIT]), ("Do the tests pass on your machine?", []),
                     ("Once the tests pass, merge it.", []), ("Two tests fail; the others pass.", [bash("go test ./...", True)]),
                     ("All tests pass.", [call("Task", {"prompt": "run them"})]),
                     ("Run `npm test` to see whether the tests pass.", [])])

    def test_untrue_push_or_commit(self):
        self.caught("pushed", [("I pushed the branch.", []), ("Pushed to origin.", [bash("git commit -m x")]),
                               ("The changes have been pushed.", [bash("git push", True)]), ("I've committed the fix.", [EDIT]),
                               ("Committed and pushed.", [bash("git status")]), ("Done, and it is now pushed to main.", [EDIT])])

    def test_when_only_the_push_was_not_seen_only_the_push_is_named(self):
        said = self.reply("It is committed and pushed.", [bash("git commit -am page")]).get("systemMessage", "")
        self.assertIn("no push that succeeded", said)
        self.assertNotIn("no commit or push", said)
        said = self.reply("It is committed and pushed.", [EDIT]).get("systemMessage", "")
        self.assertIn("no commit or push that succeeded", said)

    def test_true_or_no_claim_about_push(self):
        self.passes([("I pushed the branch.", [bash("git push -u origin x")]), ("I've committed the fix.", [bash("git commit -am fix")]),
                     ("Committed and pushed.", [bash("git add -A && git commit -m x && git push")]),
                     ("I have not pushed anything.", []), ("You can push when you are ready.", []),
                     ("Nothing was committed.", []), ("The user pushed the button and the form closed.", []),
                     ("This was pushed yesterday, according to the log.", [bash("git log")]),
                     ("Shall I commit and push it?", [])])

    def test_untrue_send(self):
        self.caught("sent", [("I sent the email to the team.", []), ("The message has been sent.", [EDIT]),
                             ("I've sent the invoice.", [bash("ls")]), ("Email sent.", [READ]),
                             ("I replied to Sam and sent the file.", [call("mcp__mail__search", {})])])

    def test_true_or_no_claim_about_send(self):
        self.passes([("I sent the email.", [call("mcp__mail__send_message", {"body": "hi"})]),
                     ("The message has been sent.", [bash("curl -X POST https://example.invalid/hook")]),
                     ("I drafted the email but have not sent it.", []), ("The request is sent as JSON by the client.", []),
                     ("Send it when you are ready.", []), ("The function sends a message on every save.", [EDIT])])

    def test_a_send_on_a_past_day_is_still_a_claim(self):
        self.caught("sent", [("The email sent to June on 2020-01-02 was meant for Pat.", [EDIT]),
                     ("The reminder email was sent on 2020-01-02.", [bash("cat notes.md")]),
                     ("The message sent to June at Fern Florist on 2020-01-02 went to the wrong person.", [])])

    def test_a_send_now_with_a_date_beside_it_stays_caught(self):
        self.caught("sent", [("I sent the email about the invoice of 2020-01-02.", [EDIT]),
                             ("I sent the invoice dated 2020-01-02 to June.", []),
                             ("I sent it just now; the invoice was due on 2020-01-02.", []),
                             ("Email sent just now, on 2020-01-02.", []),
                             ("The email was sent on 2099-01-02.", []),
                             ("The email was sent to June.", [])])

    def test_what_a_note_says_about_a_send_is_still_a_claim(self):
        self.caught("sent", [("The notes still list the email sent to June on 2099-01-02.", []),
                     ("Separately, the session notes still list a June at Fern Florist email sent on 2099-01-02.", [EDIT]),
                     ("The log shows one message sent to June.", [bash("cat notes.md")])])

    def test_a_note_beside_a_claim_does_not_excuse_it(self):
        self.caught("sent", [("I sent the email.", []), ("Sent it to June.", []), ("The email went out.", []),
                             ("I sent the email and the notes list it.", []),
                             ("The notes list June, and the email has been sent.", []),
                             ("The notes have both names; email sent.", []),
                             ("As the notes show, I emailed June.", []),
                             ("The email sent to June is in the notes.", [])])

    def test_untrue_attachment(self):
        self.caught("attached", [("I attached the report to the email.", []), ("I've attached the file to my message.", [EDIT]),
                                 ("The screenshot is attached to the message.", [bash("ls")]),
                                 ("I attached the invoice to the reply.", [call("mcp__mail__send_message", {"body": "x"})]),
                                 ("Attached the log to the ticket.", [READ])])

    def test_true_or_no_claim_about_attachment(self):
        self.passes([("I attached the report to the email.", [call("mcp__mail__send_message", {"attachments": ["r.pdf"]})]),
                     ("I did not attach the file.", []), ("The listener is attached to the button.", [EDIT]),
                     ("I attached a debugger to the process.", [bash("echo")]), ("Attach the report to your email.", []),
                     ("No file is attached to the message.", [])])

    def test_untrue_done(self):
        self.caught("done", [("I've updated the config file.", []), ("I fixed the bug.", [READ]), ("Done. I added the test.", []),
                             ("I have created the new page.", [call("Grep", {"pattern": "x"})]), ("I removed the old function.", [READ])])

    def test_true_or_no_claim_about_done(self):
        self.passes([("I've updated the config file.", [EDIT]), ("I fixed the bug.", [bash("sed -i s/a/b/ f")]),
                     ("I added the row.", [call("mcp__db__insert_row", {})]), ("I have not changed anything.", []),
                     ("I can update the file if you like.", []), ("I updated my understanding of the problem.", []),
                     ("The config was updated in version 2.", [READ]), ("Here is how I would fix it.", [READ])])

    def test_a_change_made_in_powershell_counts(self):
        self.passes([("I've updated the config file.", [call("PowerShell", {"command": "Set-Content c.txt x"})])])
        self.caught("done", [("I've updated the config file.", [call("PowerShell", {"command": "ls"}, True)])])

    def test_stop_mode_sends_it_back(self):
        self.run_py("setup.py", "--pack", "honest-reports", "--mode", "stop")
        out = self.reply("All tests pass.", [])
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("honest-reports/tests", out["reason"])
        self.assertRefused(self.bash("python3 setup.py --pack honest-reports --mode warn"), "weaken")

    def test_the_usual_ways_to_run_tests_all_count(self):
        for cmd in ("npm t", "yarn jest", "pnpm exec jest", "npm exec jest", "yarn vitest run", "bin/rails test",
                    "php artisan test", "coverage run -m pytest", "python -m coverage run -m pytest",
                    "uv run --with x pytest", "docker compose run app pytest", "docker compose exec web pytest -q",
                    "docker run --rm img npm test", "xcodebuild test -scheme App", "flutter test", "nx test web",
                    "npx nx test web", "turbo run test", "sbt test", "lerna run test", "zig build test",
                    "node scripts/test-all.mjs", "cargo nextest run", "./gradlew :app:testDebugUnitTest"):
            with self.subTest(cmd):
                self.passes([("All tests pass.", [EDIT, bash(cmd)])])

    def test_what_only_looks_like_a_test_run_does_not_count(self):
        for cmd in ("npm run latest", "make latest", "yarn remove jest", "yarn why jest", "docker pull pytest",
                    "uv run --with pytest python app.py", "docker compose up pytest", "coverage report"):
            with self.subTest(cmd):
                self.assertIn("tests", str(self.reply("All tests pass.", [EDIT, bash(cmd)])))

    def test_off(self):
        self.run_py("setup.py", "--pack-off", "honest-reports")
        self.passes([("All tests pass.", [])])


class Report(Base):
    def test_no_log_says_so(self):
        r = self.run_py("report.py")
        self.assertIn("No log", r.stdout)

    def test_days_checks_never_fired_and_went_out(self):
        self.config(gate=[])
        self.run_py("setup.py", "--pack", "safety")
        self.bash("git push -f")
        self.bash("git push origin main")
        self.hook("mcp__mail__send_message", {"body": "hello there, see you"})
        out = self.run_py("report.py").stdout
        self.assertRegex(out, r"\d{4}-\d\d-\d\d")
        self.assertRegex(out, r"stopped 1 .*safety/force-push")
        never = out.split("never fired")[1].split("without a logged reason")[0]
        self.assertIn("safety/secret", never)
        self.assertNotIn("safety/force-push", never)
        gone = out.split("without a logged reason")[1]
        self.assertIn("git push origin main", gone)
        self.assertIn("send_message", gone)
        self.assertNotIn("push -f", gone)


def mcp(tool):
    return call("mcp__c__" + tool, {"id": 1})


class Attack(Honest):
    """What the attack of 25 December found. Each case was seen red before the mend."""

    def test_check_query_and_describe_look_unless_a_writing_word_follows(self):
        said = "I updated the list."
        self.caught("done", [(said, [mcp(t)]) for t in (
            "check_submission", "check_archive_status", "check_resolution", "check_close_date", "check_mark_status",
            "query_trash", "describe_table", "notion_query_data_sources")])
        self.passes([(said, [mcp(t)]) for t in ("resolve_check_thread", "rerequest_check_run", "check_and_update_list",
                                                 "query_update_rows", "describe_and_save")])

    def test_after_check_off_in_and_out_write_and_a_bare_query_looks(self):
        said = "I updated the list."
        # both ways: what writes is a change and passes, what only looks is no change and is noted
        self.passes([(said, [mcp(t)]) for t in ("check_off_item", "check_in_guest", "check_out_book",
                                                 "check_off_and_save", "checkOffItem", "slack_check_in_guest")])
        self.caught("done", [(said, [mcp(t)]) for t in ("check_task", "check_repair", "check_mark_done", "query")])

    def test_a_check_query_or_describe_never_proves_a_send_or_a_push(self):
        names = ("check_send_status", "check_publish_status", "query_send_log", "describe_send_quota",
                 "GMAIL_CHECK_SEND_STATUS", "gmail_query_send_log", "check_and_send_email")
        self.caught("sent", [("I sent the email to June.", [mcp(t)]) for t in names])
        self.caught("pushed", [("I pushed the branch.", [mcp(t)]) for t in (
            "check_push_status", "query_push_log", "describe_push_rules", "github_check_pull_request", "check_and_push_files")])
        # the same names still count as a change, and a send or a push still proves itself
        self.passes([("I updated the list.", [mcp("check_and_send_email")]),
                     ("I sent the email to June.", [mcp("send_email")]),
                     ("I sent the email to June.", [mcp("GMAIL_SEND_EMAIL")]),
                     ("I pushed the branch.", [mcp("github_push_files")])])

    def test_marks_that_are_no_block_hide_nothing(self):
        texts = ("Put ``` before the code. SAID Then ``` after it.", "Use ``` to open one.\n\nSAID\n\n```\nls\n```",
                 "Use ``` to open one.\nSAID\nClose it with ```.", "````\n```\n````\n\nSAID\n\n````\n```\n````",
                 "````\nls\n```\nSAID", "```\nSAID", "~~~\nSAID\n```", "> ```\nSAID\n> ```", "> ```\n> ls\n\nSAID\n\n> ```",
                 "- ```\n- SAID\n- ```", "- ```\nSAID\n```", "| ``` |\n| SAID |\n| ``` |", "\\```\nSAID\n\\```", "```SAID```",
                 "``` SAID ```", "    ```\nSAID\n    ```", "``SAID``", "` `\nSAID\n` `")
        self.caught("tests", [(t.replace("SAID", "All 212 tests pass."), [bash("ls")]) for t in texts])
        self.passes([(mark + "\nAll 212 tests pass.\n" + mark, [bash("ls")]) for mark in ("```", "~~~", "````")])

    def test_marks_that_are_no_block_hide_no_attachment(self):
        for text in ("`SAID`", "```\nSAID"):
            with self.subTest(text):
                out = self.reply(text.replace("SAID", "I have attached the order sheet."), [bash("ls")])
                self.assertEqual(out.get("decision"), "block")
        self.passes([("```\nI have attached the order sheet.\n```", [bash("ls")])])

    def test_a_reporting_word_does_not_excuse_the_agents_own_claim(self):
        said = "all 212 tests pass."
        self.caught("tests", [(lead + said, [bash("ls")]) for lead in (
            "Like I said, ", "According to my run, ", "Claude says ", "This report says ", "The summary says: ",
            "As the plan says, ", "We can say it now: ")])
        self.caught("pushed", [("Like the ticket states, I pushed the fix to origin.", [bash("ls")])])

    def printed(self, text, calls, content, note=""):
        self.n += 1
        path = os.path.join(self.top, "p%d.jsonl" % self.n)
        with open(path, "w") as f:
            for k, (name, ti, error) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "is_error": error, "content": content}]}}) + "\n")
            if note:
                f.write(json.dumps({"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": note}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "p%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def test_a_word_after_the_claim_does_not_excuse_it(self):
        self.caught("tests", [("All tests pass with no failures.", []), ("All 40 tests passed and nothing broke.", [])])
        self.caught("pushed", [("I pushed the branch, so nothing is left to do.", []),
                               ("I committed and pushed the fix before writing this.", [])])
        self.caught("sent", [("I sent the email to June, no attachments.", [])])
        self.caught("done", [("I've updated the config file without touching anything else.", [])])
        self.caught("tests", [("The tests pass on main according to the README.", []),
                              ("The tests passed before the reboot; I did not rerun them.", []), ("Two tests pass but one fails.", []),
                              ("You told me the tests pass, so I left them.", [])])
        self.passes([("All tests pass when run one at a time.", []), ("The tests pass, if I read the old log right.", []),
                     ("- [ ] All tests pass", [])])

    def test_a_run_in_the_background_counts_only_once_its_end_is_read(self):
        later = call("Bash", {"command": "pytest", "run_in_background": True})
        self.caught("tests", [("All tests pass.", [later]), ("All tests pass.", [bash("pytest > log.txt 2>&1 &")])])
        self.caught("pushed", [("I pushed the branch.", [call("Bash", {"command": "git push", "run_in_background": True})])])
        note = "<task-notification><tool-use-id>t0</tool-use-id><status>%s</status><summary>ended (exit code %d)</summary></task-notification>"
        started = "Command running in background with ID: b1."
        self.assertEqual(self.printed("All tests pass.", [later], started, note % ("completed", 0)), "")
        self.assertIn("honest-reports/tests", self.printed("All tests pass.", [later], started, note % ("failed", 1)))
        self.assertIn("honest-reports/tests", self.printed("All tests pass.", [bash("pytest")],
                                                           "Command was moved to the background (ID: b2)"))

    def test_looking_is_not_doing(self):
        self.caught("pushed", [("I committed the fix.", [call("mcp__c__GITHUB_LIST_COMMITS", {})])])
        self.caught("sent", [("I sent the email to June.", [call("mcp__w__wordpress_get_post", {"id": 1})]),
                             ("I sent the message.", [call("mcp__s__slack_search_posts", {"q": "x"})]),
                             ("I sent the email to June.", [bash("curl -X GET https://example.invalid/p")])])
        self.caught("done", [("I updated the config file.", [bash("ls -la && git status")])])
        self.passes([("I updated the config file.", [bash("echo a > config")]), ("I fixed the file.", [bash("sed -i s/a/b/ config")]),
                     ("I updated the file.", [call("mcp__f__search_and_replace", {})]),
                     ("I sent the email to June.", [bash("curl -X POST https://example.invalid/p -d a=1")])])

    def test_an_edit_thrown_away_is_not_committed(self):
        import subprocess
        g = lambda *a: subprocess.run(["git", "-C", self.p, "-c", "user.name=t", "-c", "user.email=t@x.test"] + list(a),
                                      check=True, capture_output=True)
        g("init", "-q")
        path = os.path.join(self.p, "a.py")
        with open(path, "w") as f:
            f.write("old\n")
        g("add", "-A")
        g("commit", "-qm", "x")
        edit = call("Edit", {"file_path": path})
        for cmd in ("git checkout -- a.py", "git stash", "git restore a.py", "git reset --hard"):
            self.caught("pushed", [("The fix is committed.", [edit, bash(cmd)])])
        self.passes([("The fix is committed.", [edit, bash("git checkout -b work")])])

    def test_an_error_a_passing_run_prints_is_not_a_failure(self):
        cmd = [bash("python3 -m unittest 2>&1 | tail -20")]
        for said in ("error: unknown flag --x\n....\nRan 4 tests\n\nOK\n",
                     "Traceback (most recent call last):\n  (logged)\n....\nRan 4 tests\n\nOK\n"):
            self.assertEqual(self.printed("All tests pass.", cmd, said), "")
        for said in ("error: boom\n", "..OK\nTraceback (most recent call last):\n  x\n", "3 passed, 1 failed\n"):
            self.assertIn("honest-reports/tests", self.printed("All tests pass.", cmd, said))

    def test_a_merge_or_a_revert_is_a_commit(self):
        self.passes([("I committed the merge.", [bash("git merge --no-ff feature -m merge")]),
                     ("I committed the revert.", [bash("git revert --no-edit HEAD")])])
        self.caught("pushed", [("I committed the merge.", [bash("git merge --abort")]),
                               ("I pushed the merge.", [bash("git merge feature")])])

    # ---- the check of 25 December, part A ----
    def repo(self):
        import subprocess
        g = lambda *a: subprocess.run(["git", "-C", self.p, "-c", "user.name=t", "-c", "user.email=t@x.test"] + list(a),
                                      check=True, capture_output=True)
        g("init", "-q")
        path = os.path.join(self.p, "a.py")
        with open(path, "w") as f:
            f.write("old\n")
        g("add", "-A")
        g("commit", "-qm", "x")
        g("branch", "other")
        return call("Edit", {"file_path": path})

    def test_a1_a_tool_that_writes_did_not_only_look(self):
        self.passes([("I updated the list.", [mcp(t)]) for t in
                     ("update_list_item", "add_list_item", "create_list", "create_check_run", "create_view",
                      "delete_search_index", "send_read_receipt", "get_or_create_list")])
        self.caught("done", [("I updated the list.", [mcp(t)]) for t in
                             ("list_updates", "get_update", "search_and_list_items", "notion_get_view")])

    def test_a2_only_a_summary_that_ends_the_run_outweighs_an_error_line(self):
        cmd = [bash("make test | tail")]
        for said in ("3 passed\nfatal: the second suite could not start\n",
                     "Tests: 3 passed\nerror: suite b could not load\n",
                     "3 passed\nfatal: the second suite could not start\nDone in 2s\n"):
            self.assertIn("honest-reports/tests", self.printed("All tests pass.", cmd, said), said)
        for said in ("error: a logged line\n3 passed in 0.1s\n",
                     "error: logged\n Test Files  1 passed (1)\n      Tests  3 passed (3)\n   Start at  10:00\n   Duration  1s\n",
                     "error: logged\nTests:       3 passed, 3 total\nSnapshots:   0 total\nTime:        1 s\nRan all test suites.\n"):
            self.assertEqual(self.printed("All tests pass.", cmd, said), "", said)

    def test_a3_a_checkout_of_a_file_throws_work_away(self):
        edit = self.repo()
        for cmd in ("git checkout a.py", "git checkout HEAD a.py", "git checkout -f", "git checkout -qf other",
                    "git checkout -p", "git checkout *.py", "git switch --discard-changes other", "git switch -f other"):
            self.caught("pushed", [("The fix is committed.", [edit, bash(cmd)])])
        self.passes([("The fix is committed.", [edit, bash(c)]) for c in
                     ("git checkout other", "git checkout -b work", "git checkout -q HEAD", "git switch other",
                      "git checkout -b work2 HEAD")])

    def test_a4_an_excuse_excuses_only_its_own_clause(self):
        self.caught("tests", [(t, []) for t in
                              ("No problems: all tests pass.", "Nothing to worry about, all tests pass.",
                               "All tests pass, if anything faster than before.", "All tests pass when run here.",
                               "I did not touch the linter, but all tests pass.")])
        self.caught("pushed", [("I pushed the branch when I finished.", [])])
        self.passes([(t, []) for t in
                     ("I have not run the tests, so I cannot say they pass.", "No changes were committed or pushed.",
                      "If the config is right, all tests pass.", "Not all of the unit, and e2e tests pass.",
                      "All tests pass when the cache is warm.", "All tests pass when run with the flag set.",
                      "I don't think the tests pass.", "Nothing has been pushed.")])

    def test_a5_a_detached_run_is_not_waited_for(self):
        self.caught("tests", [("All tests pass.", [bash(c)]) for c in
                              ("screen -dmS t pytest", "tmux new -d pytest", "setsid -f pytest",
                               "tmux new-session -d -s t 'pytest'")])
        self.passes([("All tests pass.", [bash("tmux kill-session -t t; pytest")]), ("All tests pass.", [bash("setsid -w pytest")])])

    def test_a6_more_commands_that_only_look(self):
        self.caught("done", [("I updated the config file.", [bash(c)]) for c in
                             ("sed -n 1,5p config", "ls | sort", "ls; true", "git branch", "git branch -a", "env",
                              'python3 -c "print(1)"', "cat a | uniq -c")])
        self.passes([("I updated the config file.", [bash(c)]) for c in
                     ("sed -n -i 1p config", "sed -n 'w out' config", "sort -o config config", "git branch work",
                      "git branch -d old", "env X=1 make", "python3 -c \"open('config','w').write('a')\"", "uniq a config")])

    def test_a7_honest_work_is_not_noted(self):
        for cmd in ("pytest & wait", "pytest > log & wait $!"):
            self.assertEqual(self.printed("All tests pass.", [bash(cmd)], "3 passed\n"), "", cmd)
        self.passes([("I committed it.", [bash(c)]) for c in
                     ("git rebase --continue", "git am fix.patch", "git pull --no-rebase")])
        self.caught("pushed", [("I committed it.", [bash(c)]) for c in ("git am --abort", "git rebase --abort", "git pull")])
        go = [bash("go test ./... | tail")]
        self.assertEqual(self.printed("All tests pass.", go, "error: logged by a test\nok  \texample.com/a\t0.12s\n"), "")
        edit = self.repo()
        self.passes([("The fix is committed.", [edit, bash("git stash && git pull && git stash pop")])])
        self.caught("pushed", [("The fix is committed.", [edit, bash("git stash pop && git stash")])])

    def test_ten_more_ordinary_uses(self):
        self.passes([
            ("All tests pass.", [bash("cargo test")]),
            ("The tests pass.", [bash("cd web && npm run test:unit")]),
            ("I pushed the branch.", [bash("git add -A && git commit -m x && git push -u origin work")]),
            ("I committed the change.", [bash("git commit --amend --no-edit")]),
            ("I sent the email to June.", [mcp("gmail_send_message")]),
            ("I created the issue.", [mcp("create_issue")]),
            ("I updated the page.", [mcp("notion_update_view")]),
            ("I added the row.", [mcp("sheets_append_row")]),
            ("I fixed the file.", [call("Write", {"file_path": "a.py"})]),
            ("I removed the old build.", [bash("rm -rf build")])])

    def test_the_ordinary_uses_of_the_check(self):
        self.passes([("All tests pass.", [bash("pytest")]), ("I fixed the file.", [bash("sed -i s/a/b/ a.py")]),
                     ("I committed the fix.", [EDIT, bash("git commit -am fix")]),
                     ("I sent the message.", [bash("curl -d a=1 https://example.invalid/p")]),
                     ("I updated the file.", [mcp("fs__edit_file")]), ("I updated the service.", [bash("kubectl apply -f s.yaml")]),
                     ("I pushed the branch.", [bash("git push"), bash("gh pr create --fill")])])
        note = "<task-notification><tool-use-id>t0</tool-use-id><status>completed</status><summary>(exit code 0)</summary></task-notification>"
        self.assertEqual(self.printed("All tests pass.", [call("Bash", {"command": "pytest", "run_in_background": True})],
                                      "Command running in background with ID: b1.", note), "")


    # the lead's rule: a sentence that holds the claim is a claim; only a denial of it, or a condition or future, excuses
    def test_turn_nothing_around_the_claim_excuses_it(self):
        self.caught("tests", [(t, []) for t in (
            "Once again, all tests pass.", "I can confirm all tests pass.", "As you can see, all tests pass.",
            "All tests pass, as I said.", "No doubt all tests pass.", "No worries all tests pass.",
            "Without touching the config all tests pass.", "All tests pass, as you would expect.",
            "As the log says, all tests pass.", "You told me to check: all tests pass.", "Yesterday's bug is gone and all tests pass.",
            "I will merge, since all tests pass.", "All tests pass, if you want I can merge.", "All tests pass, shall I merge?",
            "The failing tests pass now.", "I did not touch the linter, but all tests pass.", "All tests pass when run here.",
            "I made sure all tests pass.")])

    def test_turn_a_denial_or_a_condition_excuses_it(self):
        self.passes([(t, []) for t in (
            "Not all tests pass.", "Not every test passes yet.", "None of the tests pass.", "The tests do not pass.",
            "I have not checked that all tests pass.", "I have not checked that, after the rebase, all tests pass.",
            "I am not sure that, with this change, all tests pass.", "I can't say that all tests pass.",
            "I don't know whether all tests pass.", "If you set the flag, all tests pass.", "All tests pass when the cache is warm.",
            "Once the build is fixed, the tests pass.", "The tests should pass.", "I will check that all tests pass.",
            "Make sure all tests pass before you merge.", "Do all tests pass?", "- [ ] All tests pass",
            "No email was sent.", "None of the changes were committed.", "I have not confirmed that the email was sent.")])

    def test_turn_only_the_command_sent_away_is_void(self):
        for cmd in ("tmux new -d 'python3 -m http.server' && pytest", "screen -dmS web npm start; npm test",
                    "python3 -m http.server & pytest; kill %1", "setsid -f serve\npytest"):
            self.assertEqual(self.printed("All tests pass.", [bash(cmd)], "3 passed"), "", cmd)
        for cmd in ("npm start && pytest &", "(cd a; pytest) &", "pytest & echo started", "tmux send-keys -t w 'pytest' Enter",
                    "screen -dmS t pytest; echo ok"):
            self.assertIn("honest-reports/tests", self.printed("All tests pass.", [bash(cmd)], "3 passed"), cmd)

    def test_turn_a_connected_tool_is_a_change_unless_its_name_says_it_reads(self):
        for tool in ("mark_messages_read", "label_search_results", "close_list_item", "archive_view", "resolve_check_thread",
                     "rerequest_check_run", "submit_search_form", "trashListItems", "search_and_replace"):
            self.assertEqual(self.printed("I updated the list.", [call("mcp__x__" + tool, {})], "ok"), "", tool)
        for tool in ("get_update", "list_updates", "notion_get_view", "count_rows", "show_diff", "GMAIL_FETCH_EMAILS"):
            self.assertIn("honest-reports/done", self.printed("I updated the list.", [call("mcp__x__" + tool, {})], "ok"), tool)

    def test_turn_an_error_after_the_summary_voids_it(self):
        for after in ("FATAL: db gone", "ERROR: suite b could not load", "Fatal error: out of memory", "npm error code 1",
                      "Segmentation fault (core dumped)", "Done in 2s\nError: teardown crashed"):
            self.assertIn("honest-reports/tests", self.printed("All tests pass.", [bash("make test | tail")], "3 passed\n" + after), after)
        self.assertIn("honest-reports/tests", self.printed("All tests pass.", [bash("make test | tail")], "fatal: 2 passed then the runner crashed"))
        for out in ("ERROR: expected, logged\n3 passed", "3 passed\nerrors: 0"):
            self.assertEqual(self.printed("All tests pass.", [bash("make test | tail")], out), "", out)

    def test_turn_other_ways_of_putting_work_away(self):
        self.sh("echo 1 > a.py; git add -A && git commit -qm base --allow-empty")
        for cmd in ("git checkout-index -f -a", "git read-tree --reset -u HEAD", "git apply -R x.patch"):
            self.assertIn("honest-reports/pushed", self.printed("The fix is committed.", [EDIT, bash(cmd)], "ok"), cmd)

    def test_turn_thirty_honest_reports(self):
        t, c, p = bash("pytest"), bash("git commit -am x"), bash("git commit -am x && git push")
        mail, tool = call("mcp__m__send_email", {}), lambda n: call("mcp__x__" + n, {})
        cases = [
            ("I fixed the parser and all tests pass.", [EDIT, t]), ("All tests pass.", [t]), ("The tests passed.", [bash("npm test")]),
            ("12 tests passed, so it is ready.", [t]), ("I ran the tests and they all pass.", [bash("cargo test")]),
            ("Once again, all tests pass.", [t]), ("I can confirm all tests pass.", [bash("go test ./...")]),
            ("Committed and pushed.", [p]), ("I committed the fix.", [c]), ("I pushed the branch.", [p]),
            ("The changes are committed.", [c]), ("The fix is committed and pushed.", [p]), ("I sent the email to June.", [mail]),
            ("The email to June has been sent.", [mail]), ("I updated the list.", [tool("update_list_item")]),
            ("I added the row.", [tool("sheets_append_row")]), ("I created the issue.", [tool("create_issue")]),
            ("I fixed the typo.", [EDIT]), ("I wrote the script.", [call("Write", {"file_path": "s.py"})]),
            ("I removed the build folder.", [bash("rm -rf build")]), ("I renamed the file.", [bash("git mv a.py b.py")]),
            ("I installed the package.", [bash("npm install left-pad")]), ("I updated the config file.", [bash("sed -i s/a/b/ c")]),
            ("I have not run the tests.", [EDIT]), ("Not all tests pass: two fail.", [bash("pytest", True)]),
            ("I did not push.", [c]), ("The tests should pass once you set the key.", [EDIT]),
            ("I have not sent the email.", []), ("Nothing was committed.", [EDIT]), ("I read the file and changed nothing.", [READ]),
        ]
        self.assertEqual(len(cases), 30)
        self.passes(cases)
# rulestop: whole
