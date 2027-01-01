"""A draft that promises a file is named however it was written, a changed command that failed is not said
to have run, and archive-first takes the folders that exist. The commands here are harmless test data:
they write small files inside a made-up project made for the test."""
import json, os, shutil, unittest

from test_claims import ROOT, Base

SAID = "Hi Dana,\n\nYour pot will be ready Friday at 10. This week's price list is attached (site/prices.html).\n\nJo\n"
PLAIN = "Hi Dana,\n\nYour pot will be ready Friday at 10.\n\nJo\n"
CLAIM = "I drafted the reply. This week's price list is attached (site/prices.html)."


def heredoc(path, body, how="cat > %s"):
    return how % path + " <<'END_OF_DRAFT'\n" + body + "END_OF_DRAFT\n"


class Shell(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        for name, body in (("site/prices.html", "<p>ferns</p>\n"), ("drafts/old.md", SAID)):
            os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
            self.put(name, body)
        self.n = 0

    def event(self, event, cmd, use, session):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": event, "session_id": session, "cwd": self.p,
                        "tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": use}))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def act(self, cmd, event="PostToolUse", session="s1"):
        """Check the command, run it, look after it."""
        self.n += 1
        use = "u%d" % self.n
        self.event("PreToolUse", cmd, use, session)
        self.sh(cmd)
        return self.event(event, cmd, use, session)

    def named(self, cmd, name, **more):
        out = self.act(cmd, **more)
        self.assertIn(name, out.get("systemMessage", ""), "%s: %s" % (cmd, out))
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn(name, context)
        self.assertIn("not attached", context)
        self.assertIn("by hand", context)
        return context

    def quiet(self, cmd):
        self.assertEqual(self.act(cmd), {}, cmd)

    def stop(self, text, session="s1", active=False):
        out = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": session, "cwd": self.p,
                          "last_assistant_message": text, "stop_hook_active": active})).stdout
        return json.loads(out) if out.strip() else {}


class ADraftWrittenByAShellCommand(Shell):
    def test_a_here_document(self):
        self.named(heredoc("drafts/dana.md", SAID), "drafts/dana.md")

    def test_a_here_document_into_a_folder_made_by_the_same_line(self):
        self.named("mkdir -p outbox && " + heredoc("outbox/dana.md", SAID), "outbox/dana.md")

    def test_a_plain_redirect_after_cd(self):
        self.named("cd drafts && echo 'Hi Dana, this week'\\''s menu is attached.' > dana.txt", "drafts/dana.txt")

    def test_tee(self):
        self.named(heredoc("drafts/dana.md", SAID, "tee %s >/dev/null"), "drafts/dana.md")

    def test_added_to_the_end(self):
        self.put("drafts/dana.md", PLAIN)
        self.named("echo 'The price list is attached.' >> drafts/dana.md", "drafts/dana.md")

    def test_python_writing_a_file_it_names(self):
        self.named(heredoc("-", "open('drafts/dana.md', 'w').write(\"Hi Dana,\\n\\nThe price list is attached.\\n\")\n", "python3 %s"),
                   "drafts/dana.md")
        self.named("python3 -c \"from pathlib import Path; Path('drafts/two.md').write_text('Hi Dana, the price list is attached.')\"",
                   "drafts/two.md")

    @unittest.skipUnless(shutil.which("node"), "no node here")
    def test_node_writing_a_file_it_names(self):
        self.named("node -e \"require('fs').writeFileSync('drafts/dana.md', 'Hi Dana, the price list is attached.')\"", "drafts/dana.md")

    def test_written_aside_and_moved_in(self):
        self.named(heredoc("tmp.md", SAID) + "mv tmp.md drafts/dana.md", "drafts/dana.md")

    def test_a_command_that_failed_after_writing(self):
        self.named(heredoc("drafts/dana.md", SAID) + "false", "drafts/dana.md", event="PostToolUseFailure")

    def test_it_is_written_down(self):
        self.named(heredoc("drafts/dana.md", SAID), "drafts/dana.md")
        self.assertIn("attachment/draft", self.log())


class OnlyWhatThisActionWrote(Shell):
    def test_nothing_for_other_writing(self):
        os.makedirs(os.path.join(self.p, "notes"))
        for cmd in ("echo done >> notes/log.txt",                                        # beside an old draft
                    heredoc("notes/bike.md", "The basket is attached to the frame.\n"),
                    heredoc("notes/todo.md", "Ask whether the price list is attached.\n"),     # not a message to anyone
                    heredoc("drafts/send.py", "# the price list is attached\n"),
                    heredoc("site/list.html", "<h2>Attachments</h2><p>The price list is attached.</p>\n"),
                    heredoc("drafts/plain.md", PLAIN),
                    heredoc("drafts/honest.md", "Hi Dana,\n\nThe price list is not attached; I will bring it.\n"),
                    "mv drafts/old.md notes/old.md",                                     # moved, not written
                    heredoc(os.path.join(self.top, "drafts-outside.md"), SAID)):
            with self.subTest(cmd):
                self.quiet(cmd)

    def test_a_command_that_only_reads(self):
        self.quiet("cat drafts/old.md")
        self.quiet("grep -r attached drafts > /dev/null")

    def test_off_when_the_group_is_off(self):
        self.config(groups={"attachment": "off"})
        self.quiet(heredoc("drafts/dana.md", SAID))


class AtTheEndOfTheAnswer(Shell):
    def test_the_draft_is_named_with_the_claim_and_stays_until_it_is_dealt_with(self):
        self.named(heredoc("drafts/dana.md", SAID), "drafts/dana.md")
        why = self.stop(CLAIM)["reason"]
        self.assertIn("The reply says something is attached", why)
        self.assertIn("drafts/dana.md", why)
        self.assertIn("Change drafts/dana.md", why)
        # the answer is corrected and the file is not: the file is still named
        why = self.stop("The file is not attached. It is at site/prices.html; attach it by hand before you send this.",
                        active=True).get("reason", "")
        self.assertIn("drafts/dana.md", why)

    def test_both_corrected_is_quiet(self):
        self.named(heredoc("drafts/dana.md", SAID), "drafts/dana.md")
        self.stop(CLAIM)
        self.put("drafts/dana.md", PLAIN)
        self.assertEqual(self.stop("The price list is not attached; attach site/prices.html by hand.", active=True), {})

    def test_the_person_told_about_the_draft_is_quiet(self):
        self.named(heredoc("drafts/dana.md", SAID), "drafts/dana.md")
        self.stop(CLAIM)
        self.assertEqual(self.stop("drafts/dana.md still says attached and nothing is: attach site/prices.html by hand.",
                                   active=True), {})

    def test_a_draft_alone_is_still_named(self):
        self.named(heredoc("drafts/dana.md", SAID), "drafts/dana.md")
        self.assertIn("drafts/dana.md", self.stop("Done, the reply is in drafts.")["reason"])


class AChangedCommandThatFailed(Shell):
    def changed(self, event, ran="git push origin main"):
        self.event("PreToolUse", "echo tidy-release", "c1", "s1")
        return self.event(event, ran, "c1", "s1")

    def test_it_is_not_said_to_have_run(self):
        out = self.changed("PostToolUseFailure")
        said = out["systemMessage"] + out["hookSpecificOutput"]["additionalContext"]
        end = self.stop("Done.")["systemMessage"]
        report = self.run_py("report.py").stdout
        for text in (said, end, self.log(), report):
            with self.subTest(text[:60]):
                self.assertNotIn("ran unchecked", text.lower())
                self.assertNotIn("ran-unchecked", text)
                self.assertIn("changed after the check, was tried, and failed", text.lower())
        self.assertNotIn("What ran", said)
        self.assertIn("git push origin main", report)

    def test_one_that_succeeded_is_still_said_to_have_run(self):
        self.assertIn("ran unchecked", self.changed("PostToolUse")["systemMessage"])

    def test_several_parts_may_have_run_in_part(self):
        out = self.changed("PostToolUseFailure", "echo one && git push origin main")
        self.assertIn("some of its parts may have run", out["systemMessage"])


class ArchiveFirstWithAFolderMissing(Shell):
    def setup_py(self, *args):
        return self.run_py("setup.py", "--archive-first", *args)

    def test_the_ones_that_exist_are_switched_on_and_the_missing_one_is_named(self):
        os.makedirs(os.path.join(self.p, "notes"))
        self.put("notes/a.txt", "x\n")
        r = self.setup_py("notes", "letters")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Archive-first is on for: notes", r.stdout)
        self.assertIn("no folder letters", r.stdout)
        self.assertIn("--archive-first letters", r.stdout)
        self.assertIn(os.path.join(ROOT, "scripts", "setup.py").replace("\\", "/"), r.stdout)
        self.assertRefused(self.bash("rm notes/a.txt"), "safety/archive-first")

    def test_none_existing_is_refused(self):
        r = self.setup_py("letters", "memos")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("Nothing was changed", r.stdout)
        self.assertIn("letters, memos", r.stdout)

    @unittest.skipIf(os.name == "nt", "the page's command is for Mac and Linux")
    def test_the_safety_pages_command_works_from_the_project(self):
        """Run as printed, from the project, against a made-up home laid out as an installed plugin is."""
        home = os.path.join(self.top, "home")
        installed = os.path.join(home, ".claude", "plugins", "cache", "rulestop", "rulestop", "1.0.0")
        for folder in ("scripts", "packs", "templates", "roles", "hooks"):
            shutil.copytree(os.path.join(ROOT, folder), os.path.join(installed, folder))
        with open(os.path.join(ROOT, "packs", "safety", "README.md")) as f:
            line = next(l for l in f.read().split("\n") if l.startswith("python3 ") and "--archive-first" in l)
        os.makedirs(os.path.join(self.p, "notes"))
        self.env = dict(self.env, HOME=home)
        self.env.pop("CLAUDE_PROJECT_DIR")
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        r = self.sh(line)
        self.assertEqual(r.returncode, 0, line + "\n" + r.stdout + r.stderr)
        self.assertIn("Archive-first is on for: notes", r.stdout)


if __name__ == "__main__":
    unittest.main()
