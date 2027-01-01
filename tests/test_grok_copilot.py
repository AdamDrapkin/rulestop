"""The shapes two live tries showed on 2026-12-22: Grok Build's read_file and list_dir, Copilot CLI's Edit (plain
text) and session_artifacts. Field names are the recorded ones. Commands are test data handed to the check."""
import json, os, unittest

from test_claims import Base
from test_adapters import Tools

PATCH = "*** Begin Patch\n*** Add File: %s\n+hello\n*** End Patch\n"


class Shapes(Tools, Base):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.p, "notes.txt"), "w") as f:
            f.write("a\n")

    def grok(self, name, ti):
        return self.answer(self.adapt("grok", "pre", {"hookEventName": "PreToolUse", "sessionId": "s1", "cwd": self.p,
                                                      "toolName": name, "toolInput": ti}), "grok")

    def copilot(self, name, ti):
        return self.answer(self.adapt("copilot", "pre", {"hook_event_name": "PreToolUse", "session_id": "s1",
                                                         "cwd": self.p, "tool_name": name, "tool_input": ti}), "copilot")


class Grok(Shapes):
    def test_its_reads_pass(self):
        self.assertIsNone(self.grok("read_file", {"target_file": "notes.txt"}))
        self.assertIsNone(self.grok("read_file", {"target_file": os.path.join(self.p, "RULES.md"), "limit": 20}))
        self.assertIsNone(self.grok("list_dir", {"target_directory": self.p, "pattern": "*"}))

    def test_a_check_on_reading_still_stops_a_read(self):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "no-private", "tool": "Read", "match": "private", "reason": "r.", "fix": "f.",
                        "mode": "block"}], f)
        self.assertIn("no-private", self.grok("read_file", {"target_file": "private.txt"}))

    def test_an_unknown_shape_is_still_refused(self):
        self.assertIsNotNone(self.grok("read_file", {"target_file": "notes.txt", "content": "x"}))
        self.assertIsNotNone(self.grok("read_file", {}))
        self.assertIsNotNone(self.grok("make_file", {"target_file": "notes.txt"}))

    def test_a_refusal_says_what_to_do_first(self):
        why = self.grok("run_command", {"command": "git push origin main"})
        self.assertTrue(why.startswith("What to do: Run:"), why)
        self.assertIn("Push stopped", why)


class Copilot(Shapes):
    def test_its_edit_as_plain_text_passes_for_an_ordinary_file(self):
        self.assertIsNone(self.copilot("Edit", PATCH % "notes2.txt"))
        self.assertIsNone(self.copilot("Edit", PATCH % os.path.join(self.p, "notes3.txt")))

    def test_a_helper_it_starts_is_seen_by_the_tickets_pack(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "tickets", "--mode", "stop").returncode, 0)
        self.assertIn("tickets/start", self.copilot("Agent", {"prompt": "Build the sign", "agent_type": "general-purpose"}))
        self.assertIsNone(self.copilot("Agent", {"prompt": "Find the price list", "agent_type": "explore"}))

    def test_the_same_for_a_protected_file_is_refused(self):
        self.assertIn("may not change", self.copilot("Edit", PATCH % ".rulestop/checks.json"))

    def test_plain_text_that_is_no_patch_is_refused(self):
        self.assertIsNotNone(self.copilot("Edit", "put hello in notes2.txt"))
        self.assertIsNotNone(self.copilot("Else", PATCH % "notes2.txt"))

    def test_its_session_notes_pass(self):
        self.assertIsNone(self.copilot("session_artifacts", {"operation": "write", "path": "notes2.txt",
                                                             "content": "hello\n"}))
        for bad in ({"operation": "write", "path": "/etc/x", "content": "x"},
                    {"operation": "write", "path": "../x", "content": "x"},
                    {"operation": "delete", "path": "x", "content": "x"},
                    {"operation": "write", "path": "x", "content": "x", "more": "y"}):
            self.assertIsNotNone(self.copilot("session_artifacts", bad), bad)

    def test_connect_says_it_skips_the_checks_until_the_folder_is_trusted(self):
        out = self.connect("copilot").stdout
        for words in ("skips", "until you trust", "trustedFolders"):
            self.assertIn(words, out)


if __name__ == "__main__":
    unittest.main()
