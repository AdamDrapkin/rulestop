"""A page a PowerShell line wrote is looked at after it ran. The test writes the file the line would have."""
import json, os

from test_web import Web, page


class PsWeb(Web):
    def ran(self, cmd):
        def event(name):
            return self.run_py("guard.py", stdin=json.dumps({
                "hook_event_name": name, "session_id": "s1", "cwd": self.p, "tool_name": "PowerShell",
                "tool_use_id": "u1", "tool_input": {"command": cmd}}))
        event("PreToolUse")
        os.makedirs(os.path.join(self.p, "site"), exist_ok=True)
        self.put(os.path.join("site", "index.html"), page("<p>Lorem ipsum dolor sit amet.</p>"))
        return event("PostToolUse").stdout

    def test_a_page_written_by_set_content_is_looked_at(self):
        os.makedirs(os.path.join(self.p, "site"))
        for cmd in ("Set-Content site\\index.html $body", "$body | Out-File -FilePath site/index.html",
                    "Set-Location site; sc index.html $body"):
            with self.subTest(cmd):
                self.assertIn("This command wrote has a problem".split()[-1], self.ran(cmd))
                os.remove(os.path.join(self.p, "site", "index.html"))


for name in list(vars(Web)):
    if name.startswith("test_"):
        setattr(PsWeb, name, None)
# rulestop: whole
