"""What start, setup and the hooks say they do, tried on made-up projects."""
import json, os, shutil, subprocess, unittest

from test_start import Start, files
from test_claims import ROOT, BASH

SENDERS = ("send-message", "send-email", "send_email", "sendMessage", "sendEmail", "send-bulk-messages",
           "google_gmail_send_email", "gmail_send_email", "reply", "reply_to_thread", "replyAll", "forward",
           "forwardEmail", "bulk_send", "send_draft", "SendMail")
LOOKS = ("list_replies", "get_forwarding_rules", "search_sent", "create_draft", "update_draft", "create_reply_draft",
         "get_message", "read_thread", "search_threads", "get_reply_list", "list_send_as", "gmail_list_replies",
         "google_gmail_search_emails", "createDraft", "getForwardingRules", "draft_reply", "list-drafts")


class Sending(Start):
    def never(self, sentence):
        self.start("--what", "orders", "--for", "me", "--never", sentence, "--proof", "p", "--cost", "nothing")

    def check(self):
        for name in SENDERS:
            with self.subTest(name):
                self.assertRefused(self.hook("mcp__x__" + name, {"body": "hi"}))
        for name in LOOKS:
            with self.subTest(name):
                self.assertEqual(self.hook("mcp__x__" + name, {"q": "compost"}).returncode, 0)

    def test_every_tool_that_says_send_reply_or_forward_is_stopped(self):
        self.never("don't email customers without asking me")
        self.check()

    def test_a_name_that_looks_first_and_then_sends(self):
        self.never("never email anyone")
        for name in ("find_and_send", "create_draft_and_send", "draft-and-send-email", "getAndSend", "search_then_reply"):
            with self.subTest(name):
                self.assertRefused(self.hook("mcp__x__" + name, {"body": "hi"}))
        for name in ("get_brand_sender", "find_thousands", "list_and_sort"):
            with self.subTest(name):
                self.assertEqual(self.hook("mcp__x__" + name, {"q": "a"}).returncode, 0)

    def test_and_or_then_inside_a_word_is_not_a_word(self):
        self.never("never email customers")
        for name in ("get_brand_reply_guidelines", "get_demand_forward_report", "list_brand_forward_rules",
                     "get_command_send_log", "search_island_reply_messages", "getBrandReplyGuidelines", "list_strand_send_times"):
            with self.subTest(name):
                self.assertEqual(self.hook("mcp__x__" + name, {"q": "a"}).returncode, 0)
        for name in ("find_and_send", "getAndSend", "list-then-reply", "getThenForward", "FIND_AND_SEND", "getXMLAndSend"):
            with self.subTest(name):
                self.assertRefused(self.hook("mcp__x__" + name, {"body": "hi"}))

    def test_the_sentence_says_what_is_let_through(self):
        out = self.start("--what", "orders", "--for", "me", "--never", "never email customers", "--proof", "p",
                         "--cost", "nothing")
        self.assertIn("A check stops every connected tool whose name says send, reply or forward as a word of its own.", out)
        self.assertIn("Let through: a name that begins with the word get, list, search, read, fetch, find or draft, or has one "
                      "as its second or third word where the words are parted by _ or - and none before it begins with send; "
                      "also a reply or forward with draft later in its name; not when \"and\" or \"then\" stands right before "
                      "send, reply or forward.", out)
        for name in ("mcp__x__draft_send", "mcp__x__search_send_email", "mcp__x__forward_draft", "mcp__x__getSendLog",
                     "mcp__x__gmail_list_send_as", "mcp__x__shop_mail_get_send_log"):
            self.assertEqual(self.hook(name, {"body": "hi"}).returncode, 0, name)
        for name in ("mcp__x__send_draft", "mcp__x__send_get_receipt", "mcp__x__gmail.list_send_as",
                     "mcp__x__gmailListSendAs", "mcp__x__slackGetReplyCount", "mcp__x__a_b_c_get_send_log"):
            self.assertRefused(self.hook(name, {"body": "hi"}))

    def test_never_email_anyone(self):
        self.never("never email anyone")
        self.check()

    def test_never_contact_a_customer(self):
        self.never("Never contact a customer")
        self.check()


class Never(Start):
    def never(self, sentence, extra=()):
        return self.start("--what", "orders", "--for", "me", "--never", sentence, "--proof", "p", "--cost", "nothing")

    def test_a_never_delete_says_what_is_not_seen(self):
        self.put("orders/one.txt", "rose\n")
        out = self.never("never delete the orders")
        self.assertIn("A check stops removing or emptying orders by the agent's file tools and by plain shell commands "
                      "we know; a script, or a way we do not know, is not seen.", out)

    def test_never_edit_the_claude_settings_holds_the_settings(self):
        self.put("CLAUDE.md", "# Mine\n")
        self.put(".claude/settings.json", "{}\n")
        out = self.never("never edit the .claude settings")
        checks = json.loads(self.body(".rulestop/checks.json"))
        self.assertEqual([(c["files"], c["never"]) for c in checks], [(".claude/settings*.json", "edit")])
        self.assertIn(".claude/settings", out)
        edit = {"file_path": os.path.join(self.p, "CLAUDE.md"), "old_string": "Mine", "new_string": "Ours"}
        self.assertEqual(self.hook("Edit", edit).returncode, 0)
        edit = {"file_path": os.path.join(self.p, ".claude", "settings.json"), "old_string": "{}", "new_string": "{ }"}
        self.assertRefused(self.hook("Edit", edit))


class Odd(Start):
    def refused(self):
        before = files(self.p)
        r = self.run_py("start.py", "--decide")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn('Nothing was made: "tickets"', r.stdout)
        self.assertEqual(files(self.p), before)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop")))

    def test_tickets_is_a_file(self):
        self.put("tickets", "a list\n")
        self.refused()

    @unittest.skipIf(os.name == "nt", "links")
    def test_tickets_is_a_link_leading_out(self):
        out = os.path.join(self.top, "elsewhere")
        os.makedirs(out)
        os.symlink(out, os.path.join(self.p, "tickets"))
        self.refused()
        self.assertEqual(os.listdir(out), [])

    def test_the_money_sentence_names_only_what_the_money_pack_stops(self):
        out = self.start("--what", "orders", "--for", "me", "--never", "never spend money without me", "--proof", "p",
                         "--cost", "nothing")
        self.assertNotIn("paid tool", out)
        self.assertIn("claude -p", out)
        self.assertIn("generate_", out)
        self.assertRefused(self.hook("mcp__x__generate_video", {"q": "x"}))
        self.assertEqual(self.hook("mcp__x__creative_generate_video", {"q": "x"}).returncode, 0)


class SetupSays(Start):
    LINE = "No delete is stopped until the Safety pack is switched on"

    def setup(self, *args):
        r = self.run_py("setup.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_plain_setup_says_no_delete_is_stopped(self):
        out = self.setup()
        self.assertEqual(out.count(self.LINE), 1, out)
        self.assertIn("--pack safety", out)

    def test_it_is_not_said_when_safety_is_on_and_stops(self):
        self.assertNotIn(self.LINE, self.setup("--pack", "safety"))
        self.assertNotIn(self.LINE, self.setup())

    def test_safety_that_only_warns_is_said(self):
        self.setup("--pack", "safety", "--mode", "warn")
        self.assertIn("The Safety pack only warns, so it stops no delete", self.setup())


@unittest.skipUnless(shutil.which(BASH), "bash")
class SlipsAtStart(Start):
    """The command in hooks/hooks.json, run as Claude Code would run it."""

    def command(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]["SessionStart"]
        found = [h["command"] for group in hooks if group["matcher"] == "startup|clear" for h in group["hooks"]
                 if "packs/slips/checks.py" in h["command"]]
        self.assertEqual(len(found), 1, "no slips line at the start of a session")
        return found[0]

    def session(self):
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT)
        r = subprocess.run([BASH, "-c", self.command()], cwd=self.p, env=env, capture_output=True, text=True,
                           input=json.dumps({"hook_event_name": "SessionStart", "source": "startup", "cwd": self.p}))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return r.stdout

    def test_open_slips_are_told_and_nothing_otherwise(self):
        self.assertEqual(self.session(), "")                       # no .rulestop folder
        self.run_py("setup.py", "--pack", "slips")
        self.assertEqual(self.session(), "")                       # no slips
        self.put("tickets/slips.md", "- 2026-01-05 | sent the wrong list | open\n")
        self.assertIn("sent the wrong list", self.session())


class Page(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            self.page = f.read()
        with open(os.path.join(ROOT, "docs", "skills.md"), encoding="utf-8") as f:
            self.skills = f.read()

    def test_the_pack_table_and_its_heading_name_all_twelve(self):
        self.assertIn("Twelve packs", self.page)
        self.assertNotIn("Six packs", self.page)
        for name in sorted(os.listdir(os.path.join(ROOT, "packs"))):
            self.assertIn("](packs/%s/README.md) |" % name, self.page)

    def test_the_start_command_the_skills_and_the_tickets_habit_are_named(self):
        folder, his = os.path.join(ROOT, "skills"), 0
        for name in os.listdir(folder):                    # counted, so that a skill added later is told on the page too
            path = os.path.join(folder, name, "SKILL.md")
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as f:
                    his += "Pocock" in f.read()
        number = {9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}.get(his, str(his))
        for words in ("scripts/start.py", "think-and-plan", "%s of Matt Pocock's working skills" % number, "THIRD-PARTY.md",
                      "page-walk-review", "The ticket habit comes from"):
            self.assertIn(words, self.skills)


if __name__ == "__main__":
    unittest.main()
