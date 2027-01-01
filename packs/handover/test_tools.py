"""The next step at the start of a session in other tools, and the full-window note from Codex's own count.
The inputs are made up after each maker's hook page; none of them has been seen from the tool itself."""
import json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

BODY = "<!-- rulestop handover -->\n## Next step\nPrint the menu.\n## Waiting on the person\nNothing\n"


class Tools(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "handover")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.p, "HANDOVER.md"), "w") as f:
            f.write(BODY)
        self.pack(give_at_start=True)

    def pack(self, **more):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["handover"].update(more)
        with open(path, "w") as f:
            json.dump(d, f)

    def hook(self, tool, event, d):
        r = self.run_py("adapt.py", tool, event, "--project", self.p, stdin=json.dumps(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout or "{}")

    def test_each_tool_that_documents_it_gets_the_next_step(self):
        for tool, pick in (("codex", lambda o: o["hookSpecificOutput"]["additionalContext"]),
                           ("gemini", lambda o: o["hookSpecificOutput"]["additionalContext"]),
                           ("cursor", lambda o: o["additional_context"]),
                           ("copilot", lambda o: o["additionalContext"]),
                           ("antigravity", lambda o: o["injectSteps"][0]["systemMessage"]["systemMessage"])):
            out = self.hook(tool, "start", {"source": "startup", "session_id": "s-" + tool})
            self.assertIn("Print the menu.", pick(out), tool)
        self.assertEqual(self.hook("codex", "start", {"source": "resume"}), {})

    def test_connect_adds_the_start_hook_and_takes_it_out(self):
        where = {"codex": (".codex/hooks.json", "SessionStart"), "gemini": (".gemini/settings.json", "SessionStart"),
                 "cursor": (".cursor/hooks.json", "sessionStart"), "copilot": (".github/hooks/rulestop.json", "SessionStart"),
                 "antigravity": (".agents/hooks.json", "SessionStart")}
        for tool, (name, event) in where.items():
            r = self.run_py("connect.py", tool)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(self.p, name)) as f:
                d = json.load(f)
            self.assertIn(" %s start " % tool, json.dumps((d.get("hooks") or d["rulestop"])[event]), tool)
            self.run_py("connect.py", tool, "--remove")
            self.assertFalse(os.path.exists(os.path.join(self.p, name)), tool)

    def test_the_window_note_uses_codex_count_and_its_window(self):
        path = os.path.join(self.top, "rollout-x.jsonl")
        use = {"input_tokens": 80000, "cached_input_tokens": 0, "output_tokens": 5000, "total_tokens": 85000}
        with open(path, "w") as f:
            f.write(json.dumps({"timestamp": "2030-01-01T00:00:00Z", "type": "event_msg", "payload": {
                "type": "token_count", "info": {"total_token_usage": use, "last_token_usage": use,
                                                "model_context_window": 100000}}}) + "\n")
        out = self.hook("codex", "stop", {"hook_event_name": "Stop", "session_id": "w", "cwd": self.p,
                                          "transcript_path": path, "last_assistant_message": "Here it is."})
        said = json.dumps(out)
        self.assertIn("85,000 tokens of its 100,000", said)
        self.assertIn("past your 80,000", said)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
