"""What the check stopped before a mend it still stops after it: one reason, one act; a name a blocking check holds;
a broken list. Commands are test data handed to the check: none of them is run."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S
from test_entry_holds import Holds

ASK = {"name": "ask-up", "match": "--set-upstream", "reason": "r", "fix": "f", "mode": "block", "ask": True}
ASKED = "git push --set-upstream origin main"
PLAIN = "git push origin other"


class Acts(Base):
    entries, hook, reason = Holds.entries, Holds.hook, Holds.reason


class OneReason(Acts):
    def event(self, cmd, use, event="PreToolUse", transcript=None):
        e = {"hook_event_name": event, "session_id": "s1", "cwd": self.p, "tool_name": "Bash", "tool_use_id": use,
             "tool_input": {"command": cmd}, "permission_mode": "default"}
        if transcript:
            e["transcript_path"] = transcript
        return json.dumps(e)

    def start(self, cmd, use):
        p = subprocess.Popen([sys.executable, "-B", os.path.join(S, "guard.py")], cwd=self.p, text=True,
                             env=dict(self.env, CLAUDE_PROJECT_DIR=self.p), stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        p.stdin.write(self.event(cmd, use))
        return p

    def said(self, code, out):
        if code == 2 or '"deny"' in out:
            return "stop"
        return "ask" if '"ask"' in out else "pass"

    def line(self, cmd, use, **kw):
        r = self.run_py("guard.py", stdin=self.event(cmd, use, **kw))
        return self.said(r.returncode, r.stdout)

    def test_a_one_reason_one_act_at_the_same_moment(self):
        for turn in range(3):
            with self.subTest(turn):
                self.reason("push")
                running = [self.start("git push origin t%d" % n, "u%d-%d" % (turn, n)) for n in range(6)]
                for p in running:
                    p.stdin.close()
                got = []
                for p in running:
                    out = p.stdout.read()
                    p.stderr.read()
                    got.append(self.said(p.wait(), out))
                    p.stdout.close()
                    p.stderr.close()
                self.assertEqual(got.count("pass"), 1, got)

    def result(self, use, error=True):
        path = os.path.join(self.top, "transcript.jsonl")
        with open(path, "a") as f:
            f.write(json.dumps({"type": "user", "message": {"role": "user", "content": [
                {"tool_use_id": use, "type": "tool_result", "content": "x", "is_error": error}]}}) + "\n")
        return path

    def test_c_a_waiting_act_holds_its_reason(self):
        self.entries(ASK)
        self.reason("push")
        self.assertEqual(self.line(ASKED, "one"), "ask")
        self.assertEqual(self.line(PLAIN, "two"), "stop")
        self.assertEqual(self.line(ASKED, "three"), "stop")
        self.line(ASKED, "one", event="PostToolUse")                        # yes: it ran
        self.assertEqual(self.line(PLAIN, "four"), "stop")

    def test_c_a_no_frees_the_reason(self):
        self.entries(ASK)
        self.reason("push")
        path = os.path.join(self.top, "transcript.jsonl")
        self.assertEqual(self.line(ASKED, "one", transcript=path), "ask")
        self.assertEqual(self.line(PLAIN, "two", transcript=path), "stop")
        self.result("one")                                                  # the person said no
        self.assertEqual(self.line(PLAIN, "three", transcript=path), "pass")
        self.assertEqual(self.line(PLAIN, "four", transcript=path), "stop")

    def test_c_an_act_that_ran_and_failed_has_used_it(self):
        self.entries(ASK)
        self.reason("push")
        path = os.path.join(self.top, "transcript.jsonl")
        self.assertEqual(self.line(ASKED, "one", transcript=path), "ask")
        self.line(ASKED, "one", event="PostToolUseFailure")
        self.result("one")
        self.assertEqual(self.line(PLAIN, "two", transcript=path), "stop")


class Names(Acts):
    def check(self, match, **more):
        self.entries(dict({"name": "held", "tool": "Write|Edit", "match": match, "reason": "r", "fix": "f",
                           "mode": "block"}, **more))

    def write(self, name, text="all done"):
        return self.hook("Write", {"file_path": os.path.join(self.p, name), "content": text})[0]

    def test_b_a_blocking_check_reads_the_name(self):
        for match, name in (("secrets", "secrets.yml"), ("secrets", "secrets/a.txt"),
                            ("package-lock", "package-lock.json"), ("node_modules", "node_modules/a/i.js"),
                            ("credentials", ".aws/credentials"), ("TODO|secrets", "secrets.txt")):
            with self.subTest(match=match, name=name):
                self.check(match)
                self.assertEqual(self.write(name), "stop")
                self.assertEqual(self.hook("Edit", {"file_path": os.path.join(self.p, name), "old_string": "a",
                                                    "new_string": "b"})[0], "stop")

    def test_b_a_marker_word_or_a_check_on_text_only_reads_no_name(self):
        for match, more in (("TODO", {}), (r"\bTODO\b|FIXME", {}), ("secrets", {"text_only": True})):
            with self.subTest(match):
                self.check(match, **more)
                self.assertEqual(self.write("TODO-FIXME-secrets.txt"), "pass")
                self.assertEqual(self.write("a.txt", "TODO secrets"), "stop")


CHANGING = ("get_move_item", "list_and_move", "get_rename_folder", "search_archive_thread", "fetch_merge_branch",
            "read_append_row", "find_insert_record", "view_modify_page", "check_put_object", "show_save_draft",
            "get_copy_file", "lookup_label_message", "count_mark_done", "query_apply_patch", "describe_commit_changes",
            "get_trash_email", "list_purge_queue", "read_erase_disk", "search_unlink_account", "fetch_destroy_stack",
            "get_post_status", "list_share_links", "view_upload_target", "get_editor", "list_removed")


class BrokenList(Acts):
    def test_d_a_changing_word_is_never_harmless(self):
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), "[")
        for name in CHANGING:
            with self.subTest(name):
                self.assertNotEqual(self.hook("mcp__x__" + name, {"id": "1"})[0], "pass")
        for name in ("get_page", "list_items", "search_threads"):
            with self.subTest(name):
                self.assertEqual(self.hook("mcp__x__" + name, {"id": "1"})[0], "pass")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
