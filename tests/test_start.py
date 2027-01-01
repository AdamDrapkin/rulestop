"""The one start command. Every project here is made up, in a temporary folder."""
import hashlib, json, os, shutil, subprocess, sys, unittest

from test_claims import Base, ROOT, rmtree

ANSWERS = ("--what", "a page for a shop", "--for", "people on the street", "--never",
           "never delete the records", "--never", "never send a wrong price", "--proof", "the owner reads it",
           "--cost", "20 dollars a month")


def files(folder):
    """{path: sha} of every file, git's own left out."""
    out = {}
    for top, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            path = os.path.join(top, n)
            with open(path, "rb") as f:
                out[os.path.relpath(path, folder).replace(os.sep, "/")] = hashlib.sha256(f.read()).hexdigest()
    return out


class Start(Base):
    setup_rules = False

    def setUp(self):
        super().setUp()
        self.env.update(HOME=os.path.join(self.top, "home"), CLAUDE_CONFIG_DIR=os.path.join(self.top, "home", ".claude"))

    def start(self, *args):
        r = self.run_py("start.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def body(self, rel):
        with open(os.path.join(self.p, *rel.split("/")), encoding="utf-8") as f:
            return f.read()

    def put(self, rel, text):
        path = os.path.join(self.p, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


class DecidedNever(Start):
    """A never that start chose for the person is a promise: the pack that keeps it stops."""

    def project(self):
        self.put("notes/list.txt", "one\n")
        for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@b.c", "commit", "-qm", "a"]):
            self.assertEqual(subprocess.run(["git"] + cmd, cwd=self.p, env=self.env).returncode, 0, cmd)
        self.put("notes/list.txt", "one\ntwo, in no copy\n")
        os.makedirs(os.path.join(self.top, "outside"), exist_ok=True)

    def safety(self):
        return json.loads(self.body(".rulestop/packs.json"))["safety"]

    def test_the_delete_never_decided_for_them_is_kept_by_a_stop(self):
        self.project()
        out = self.start("--what", "a sign-up page", "--decide")
        self.assertRefused(self.bash('rm -rf "%s"' % os.path.join(self.top, "outside").replace("\\", "/")))
        self.assertRefused(self.bash("rm -f notes/list.txt"))
        self.assertIn("The safety pack stops deleting outside the project", out)
        self.assertIn("and no copy is made", out)
        self.assertIn("Send, publish or spend without a yes:\n  Not held:", out)
        self.assertIn("safety: stops", out)
        self.assertNotIn("stop only where you said never", out)
        self.assertIn("| decided for you | your answer to start | not recorded | safety pack |", self.body("RULES.md"))

    def test_the_files_say_what_is_checked_and_what_is_only_asked(self):
        self.project()
        self.start("--what", "a sign-up page", "--decide")
        for name in ("CLAUDE.md", "tickets/01-first-step.md"):
            with self.subTest(name):
                text = self.body(name)
                self.assertIn("without keeping a copy (decided for you; a check holds part of this, the rest is asked "
                              "of the agent)", text)
                self.assertIn("without a yes (decided for you; no check holds this, it is asked of the agent)", text)

    def test_a_safety_pack_they_set_to_warn_stays_and_is_said(self):
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.assertEqual(self.run_py("setup.py", "--pack", "safety", "--mode", "warn").returncode, 0)
        out = self.start("--what", "a sign-up page", "--decide")
        self.assertEqual(self.safety()["mode"], "watch")
        self.assertIn("The safety pack only warns, so it does not stop:", out)

    def test_a_safety_pack_they_switched_off_stays_off_and_is_said(self):
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        self.assertEqual(self.run_py("setup.py", "--pack-off", "safety").returncode, 0)
        out = self.start("--what", "a sign-up page", "--decide")
        self.assertFalse(self.safety()["on"])
        self.assertIn("The safety pack is off, so it does not stop:", out)

    def test_their_own_never_changes_nothing(self):
        out = self.start("--what", "a sign-up page", "--never", "never send a wrong price", "--decide")
        self.assertEqual(self.safety()["mode"], "watch")
        self.assertIn("they stop only where you said never", out)
        self.assertNotIn("Not held:", out)


class Look(Start):
    def test_after_setup_in_an_empty_folder_the_first_task_names_what_to_make_in_their_words(self):
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.start("--what", "A sign-up page for my plant stall", "--proof", "I can sign up on my phone", "--decide")
        task = self.body("tickets/01-first-step.md")
        self.assertNotIn("already here", task)
        self.assertIn('Make the first small piece of this: "A sign-up page for my plant stall". '
                      'It is checked this way: "I can sign up on my phone".', task)

    def test_two_files_kept_are_spoken_of_as_two(self):
        self.put("CLAUDE.md", "mine\n")
        self.put("AGENTS.md", "mine\n")
        out = self.start("--what", "a sign-up page", "--decide")
        self.assertIn("CLAUDE.md and AGENTS.md were left as they are.", out)

    def test_after_setup_the_persons_never_is_written_into_the_rules_file(self):
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        out = self.start("--what", "a sign-up page", "--never", "Never delete the list of names", "--decide")
        self.assertNotIn("was left as it is", out)
        self.assertIn("Never delete the list of names", self.body("RULES.md"))

    def test_a_folder_that_holds_only_what_setup_made_gets_the_five_questions(self):
        # the README's own order: set up first, then start
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        out = self.start()
        self.assertNotIn("has material", out)
        self.assertIn("What are you making", out)
        self.put("RULES.md", self.body("RULES.md") + "a line of the person's own\n")
        self.assertIn("has material", self.start())

    def test_an_empty_folder_gets_the_five_questions_and_nothing_is_written(self):
        out = self.start()
        self.assertIn("This folder is empty", out)
        for words in ("What are you making", "For whom", "What must never happen", "How do you know it works",
                      "What may it cost", "decide for me"):
            self.assertIn(words, out)
        self.assertEqual(files(self.p), {})

    def test_a_full_folder_is_sent_to_the_organiser_first(self):
        self.put("notes/compost.md", "Order compost on Monday.\n")
        before = files(self.p)
        out = self.start()
        self.assertIn("has material", out)
        self.assertIn('organize.py" look', out)
        self.assertEqual(files(self.p), before)

    def test_some_answers_and_not_all_writes_nothing(self):
        r = self.run_py("start.py", "--what", "a shop")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--cost", r.stdout)
        self.assertEqual(files(self.p), {})

    def test_an_unknown_word_writes_nothing(self):
        r = self.run_py("start.py", "--wat", "x")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(files(self.p), {})


class Files(Start):
    def test_the_files_say_what_was_said(self):
        self.put("records/ferns.md", "compost\n")
        out = self.start(*ANSWERS)
        for rel in ("CLAUDE.md", "AGENTS.md"):
            for words in ("a page for a shop", "people on the street", "never delete the records", "the owner reads it",
                          "20 dollars a month"):
                self.assertIn(words, self.body(rel), rel)
        self.assertIn("tickets/01-first-step.md", self.body("NEXT.md"))
        ticket = self.body("tickets/01-first-step.md")
        for words in ("Status: open", "Limit:", "Blocked by:", "## Goal", "## Files", "## Done looks like", "## May not",
                      "## Thought through", "## Proof"):
            self.assertIn(words, ticket)
        self.assertIn("never send a wrong price", self.body("RULES.md"))
        self.assertTrue(os.path.isfile(os.path.join(self.p, "PROGRESS.md")))

    def test_a_never_gets_a_check_only_where_one_can_hold_it(self):
        self.put("records/ferns.md", "compost\n")
        out = self.start(*ANSWERS)
        checks = json.loads(self.body(".rulestop/checks.json"))
        self.assertEqual([(c.get("files"), c.get("never"), c["mode"]) for c in checks], [("records", "delete", "block")])
        self.assertRefused(self.bash("rm records/ferns.md"))
        self.assertEqual(self.bash("cat records/ferns.md").returncode, 0)
        self.assertRegex(out, r"never send a wrong price.*\n.*No check can hold")

    def test_a_folder_they_name_gets_a_check(self):
        """Seen live: "the orders folder" was told to name the folder, and "a quote" missed the folder quotes."""
        self.put("quotes/shop.md", "Price: 340")
        self.put("leases/signed/one.md", "Rent 900")
        self.put("leases/plan.md", "x")
        out = self.start("--never", "delete anything in the orders folder", "--never", "delete a quote",
                         "--never", "change anything in leases/signed", "--decide")
        self.assertNotIn("name the folder to have it checked", out)
        got = {(c.get("files"), c.get("never")) for c in json.loads(self.body(".rulestop/checks.json"))}
        self.assertEqual(got, {("orders", "delete"), ("quotes", "delete"), ("leases/signed", "edit")})
        self.assertRefused(self.bash("rm quotes/shop.md"), "You said")
        self.put("orders/one.md", "made after the start")
        self.assertRefused(self.bash("rm -r orders"), "You said")
        self.assertRefused(self.bash("echo x > leases/signed/one.md"), "You said")
        self.assertEqual(self.bash("echo x > leases/plan.md").returncode, 0)

    def test_a_folder_that_is_not_there_never_turns_the_safety_stop_off(self):
        """Seen by an outside checker: "the old folder" closed a folder nobody has and left git reset --hard open."""
        for say, closed in (("delete the old folder", ["old"]), ("delete a customer's folder", []),
                            ("delete the quote folder", ["quotes"]), ("delete anything in the orders folder", ["orders"])):
            rmtree(self.p); os.makedirs(self.p)
            self.put("quotes/shop.md", "Price: 340")
            out = self.start("--never", say, "--decide")
            path = os.path.join(self.p, ".rulestop", "checks.json")
            checks = json.loads(self.body(".rulestop/checks.json")) if os.path.isfile(path) else []
            self.assertEqual([c["files"] for c in checks if c.get("never") == "delete"], closed, say)
            there = closed == ["quotes"]
            self.assertEqual("There is no " in out, bool(closed) and not there, out)
            if there:
                self.assertRefused(self.bash("rm -r quotes"), "You said")
            else:
                self.assertIn("The safety pack stops", out)
                self.assertRefused(self.bash("rm -rf ~/Documents/thing"))

    def test_a_folder_inside_that_is_not_there_yet_closes_only_itself(self):
        """Seen by an outside checker: "leases/final" closed all of leases."""
        self.put("leases/plan.md", "x")
        out = self.start("--never", "change anything in leases/final", "--decide")
        self.assertEqual([c["files"] for c in json.loads(self.body(".rulestop/checks.json"))], ["leases/final"])
        self.assertIn("There is no leases/final here yet", out)
        self.assertEqual(self.bash("echo x > leases/plan.md").returncode, 0)
        self.put("leases/final/one.md", "Rent 900")
        self.assertRefused(self.bash("echo x > leases/final/one.md"), "You said")

    def test_a_folder_word_that_names_none_makes_no_check(self):
        for say in ("delete a folder", "delete the project folder", "delete my folder", "delete files in this folder"):
            rmtree(self.p); os.makedirs(self.p)
            self.start("--never", say, "--decide")
            self.assertEqual(json.loads(self.body(".rulestop/checks.json")), [], say)

    def test_the_first_ticket_cannot_be_closed_on_our_own_words(self):
        self.start("--decide")
        proof = self.body("tickets/01-first-step.md").split("## Proof")[1]
        self.assertTrue(proof.strip().startswith("<!--") and proof.strip().endswith("-->"), proof)
        self.assertIn("claimed", self.body("CLAUDE.md"))
        self.assertIn("resolved", self.body("CLAUDE.md"))

    def test_a_delete_with_no_folder_to_name_makes_safety_stop(self):
        self.start(*ANSWERS)
        self.assertEqual(json.loads(self.body(".rulestop/packs.json"))["safety"]["mode"], "block")

    def test_the_packs_that_fit_warn_and_stop_only_on_a_never(self):
        self.put("records/ferns.md", "compost\n")
        self.start(*ANSWERS)
        chosen = json.loads(self.body(".rulestop/packs.json"))
        on = {n: v.get("mode") for n, v in chosen.items() if v.get("on")}
        for name in ("safety", "handover", "money", "honest-reports", "web-pages", "door"):
            self.assertEqual(on.get(name), "watch", name)
        self.assertEqual(chosen["handover"]["notes_file"], "NEXT.md")

    def test_decide_for_me_invents_nothing(self):
        out = self.start("--decide")
        claude = self.body("CLAUDE.md")
        self.assertIn("Not said yet", claude)
        self.assertIn("decided for you", claude)
        self.assertIn("Write down what this project is", self.body("NEXT.md"))
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "budget.json")))

    def test_answers_from_a_file(self):
        path = os.path.join(self.top, "a.json")
        with open(path, "w") as f:
            json.dump({"what": "a tracker", "for": "me", "never": ["never push without me"], "proof": "tests pass",
                       "cost": "nothing"}, f)
        self.start("--answers", path)
        self.assertRefused(self.bash("git push origin main"))

    def test_their_files_are_left_as_they_are_and_what_to_add_is_said(self):
        self.put("CLAUDE.md", "# Mine\n\nRead docs/plan.md.\n")
        self.put("RULES.md", "# My rules\n\n- be kind\n")
        self.put("tickets/07-old.md", "Status: open\n")
        before = files(self.p)
        out = self.start(*ANSWERS)
        after = files(self.p)
        for rel, sha in before.items():
            self.assertEqual(after[rel], sha, rel)
        self.assertNotIn("tickets/01-first-step.md", after)
        self.assertIn("Read NEXT.md", out)
        self.assertIn("| D-", out)
        self.assertIn("Read CLAUDE.md first", self.body("AGENTS.md"))

    def test_a_second_run_changes_nothing(self):
        self.put("records/ferns.md", "compost\n")
        self.start(*ANSWERS)
        before = files(self.p)
        for args in (ANSWERS, ("--decide",)):
            self.assertIn("Nothing was changed", self.start(*args))
            self.assertEqual(files(self.p), before)
        self.assertIn("Nothing was changed", self.start())

    def test_a_setup_that_refuses_is_passed_on(self):
        self.put("sub/x.txt", "x\n")
        self.env.pop("CLAUDE_PROJECT_DIR")
        self.p = os.path.join(self.p, "sub")
        r = self.run_py("start.py", "--decide")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("inside the repository", r.stdout)
        self.assertEqual(files(self.p), {"x.txt": files(self.p)["x.txt"]})

    def test_everyday_actions_are_not_stopped(self):
        self.put("records/ferns.md", "compost\n")
        self.start("--what", "orders", "--for", "me", "--never", "never delete the records", "--never",
                   "never send an email without me", "--proof", "p", "--cost", "nothing")
        self.assertRefused(self.hook("mcp__gmail__send_message", {"to": "a@example.com", "body": "hi"}))
        self.assertRefused(self.hook("mcp__x__GMAIL_SEND_EMAIL", {"body": "hi"}))
        script = os.path.join(ROOT, "scripts", "start.py").replace("\\", "/")
        for cmd in ("cat records/ferns.md", "ls records", "grep compost records/ferns.md", "cp records/ferns.md copy.md",
                    "wc -l records/ferns.md", "git status", "echo note > notes.md", 'python3 "%s" --decide' % script):
            r = self.bash(cmd)
            self.assertEqual(r.returncode, 0, cmd + r.stderr)
        for tool, given in (("mcp__gmail__search_threads", {"q": "compost"}), ("mcp__gmail__get_reply_list", {"id": "1"}),
                            ("Write", {"file_path": os.path.join(self.p, "list.md"), "content": "send the list"})):
            self.assertEqual(self.hook(tool, given).returncode, 0, tool)


class Team(Start):
    def roles(self):
        folder = os.path.join(self.p, ".claude", "agents")
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def test_the_team_is_there_from_the_first_day(self):
        out = self.start("--decide")
        for name in ("lead.md", "money-keeper.md", "checker.md"):
            self.assertIn(name, self.roles())
        for words in ("Door keeper", "you approve", "you start each session"):
            self.assertIn(words, out)

    def test_a_job_their_own_agent_does_stays_with_it(self):
        self.put(".claude/agents/reviewer.md", "---\nname: reviewer\ndescription: Reviews every change.\n---\nx\n")
        self.put("app.py", "print(1)\n")
        out = self.start("--decide")
        self.assertNotIn("checker.md", self.roles())
        self.assertIn("lead.md", self.roles())
        self.assertIn("reviewer", out)


class Said(Start):
    def test_a_few_tools_for_the_kind_of_work_and_nothing_installed(self):
        out = self.start(*ANSWERS)
        part = out.split("Skills and tools for this kind of work")[1].split("Logs:")[0]
        entries = [l for l in part.split("\n") if l.startswith("- ")]
        self.assertTrue(3 <= len(entries) <= 5, part)
        for word in ("Maker:", "Licence:", "Price:", "https://github.com/", "used by us", "Nothing was installed"):
            self.assertIn(word, part)
        self.assertIn("landing-page-design", part)

    def test_what_was_never_used_is_called_so(self):
        out = self.start("--what", "a small app", "--decide")
        self.assertIn("pr-review-toolkit", out)
        self.assertIn("not used by us", out)

    def test_what_is_kept_is_said_and_the_end_names_the_line_to_type(self):
        out = self.start("--decide")
        logs = out.split("Logs:")[1]
        for word in (".rulestop/log/", "until you delete", "PROGRESS.md", "Customer data"):
            self.assertIn(word, logs)
        self.assertIn("First small task:", out)
        self.assertIn("connect.py TOOL --in ", out)
        self.assertTrue(out.rstrip().endswith("Type this: Read NEXT.md and do the step in it."), out[-300:])


class Skill(Start):
    def test_the_skill_names_the_script_and_its_options(self):
        with open(os.path.join(ROOT, "skills", "start", "SKILL.md"), encoding="utf-8") as f:
            body = f.read()
        self.assertTrue(body.startswith("---\nname: start\ndescription: "))
        for words in ("${CLAUDE_PLUGIN_ROOT}/scripts/start.py", "--what", "--for", "--never", "--proof", "--cost",
                      "--decide", "organize"):
            self.assertIn(words, body)


class NamedJob(Start):
    def test_budget_approve_is_named_only_when_the_job_is_there(self):
        self.assertIn("budget.py approve J-1", self.start(*ANSWERS))

    def test_with_no_sum_no_job_is_named(self):
        self.assertNotIn("J-1", self.start("--what", "a shop", "--decide"))


if __name__ == "__main__":
    unittest.main()
