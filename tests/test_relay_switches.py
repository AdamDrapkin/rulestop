"""The switches the relay knows that say yes in the person's place, one test each; ordinary lines of each tool pass."""
import os, shlex, subprocess, sys, unittest

from test_claims import S

sys.path.insert(0, S)
import relay  # noqa: E402

REFUSED = (
    "claude -p --dangerously-skip-permissions", "claude -p --allow-dangerously-skip-permissions",
    "claude -p --allowedTools Bash", "claude -p --allowedTools=Bash", "claude -p --allowed-tools Bash,Edit",
    "claude -p --permission-mode acceptEdits", "claude -p --permission-mode=acceptEdits",
    "claude -p --permission-mode auto", "claude -p --permission-mode=auto",
    "claude -p --permission-mode bypassPermissions", "claude -p --permission-mode=bypassPermissions",
    "claude -p --permission-prompt-tool mcp__x__yes",
    """claude -p --settings '{"permissions":{"defaultMode":"acceptEdits"}}'""",
    """claude -p --settings='{"permissions":{"allow":["Bash"]}}'""",
    "codex exec --sandbox danger-full-access", "codex exec --sandbox=danger-full-access", "codex exec -s danger-full-access",
    "codex exec -sdanger-full-access", "codex exec -a never", "codex exec -anever", "codex exec --ask-for-approval never",
    "codex exec --ask-for-approval=never", "codex exec -c approval_policy=never",
    """codex exec -c 'approval_policy="never"'""", """codex exec --config=sandbox_mode='"danger-full-access"'""",
    "codex exec --full-auto", "codex exec --yolo", "codex exec --dangerously-bypass-approvals-and-sandbox",
    "npx @openai/codex exec -a never",
    "gemini --yolo", "gemini -y", "gemini -yp hi", "gemini --approval-mode yolo", "gemini --approval-mode auto_edit",
    "gemini --approval-mode=auto_edit", "gemini --allowed-tools run_shell_command", "gemini --skip-trust",
    "copilot --allow-all", "copilot --allow-all-tools", "copilot --allow-all-paths", "copilot --allow-tool shell",
    "copilot --allow-tool=shell", "copilot --allow-url example.invalid",
    "cursor-agent -p --force", "cursor-agent -p -f", "cursor-agent -pf", "cursor-agent -p --approve-mcps",
    "cursor-agent -p --trust", "cursor-agent -p --sandbox disabled", "cursor-agent -p --sandbox=disabled",
    "agy -p --dangerously-skip-permissions", "grok -p --always-approve", "grok -p --permission-mode bypass",
    "opencode run --auto", "opencode run --dangerously-skip-permissions",
    "openclaw agent --elevated full", "openclaw agent --elevated=on",
    "hermes chat --yolo", "hermes chat --accept-hooks", "env HERMES_YOLO_MODE=1 hermes chat",
)
ORDINARY = (
    relay.TOOL, "claude -p --model sonnet --permission-mode plan", "claude -p --permission-mode=default --verbose",
    "claude -p --permission-mode dontAsk --disallowedTools Bash", "claude -p --add-dir ../site --max-turns 30",
    """claude -p --settings '{"model":"sonnet"}'""",
    "codex exec {prompt}", "codex exec --sandbox read-only -a on-request {prompt}",
    "codex exec -s workspace-write --ask-for-approval=untrusted", "codex exec -c model=o3 --json",
    "gemini -p {prompt}", "gemini --approval-mode default --sandbox -p {prompt}", "gemini --output-format stream-json",
    "copilot -p {prompt} --model gpt --log-level all", "copilot -p {prompt} --deny-tool shell",
    "cursor-agent -p --output-format text --model auto", "cursor-agent -p --sandbox enabled --mode plan",
    "agy -p {prompt} --model pro", "grok -p {prompt} --output-format streaming-json",
    "opencode run --model maker/model {prompt}", "openclaw agent --local --message {prompt}",
    "openclaw agent --elevated off --message {prompt}", "hermes chat -q {prompt} --max-turns 20",
)


class Switches(unittest.TestCase):
    def test_ordinary_lines_pass(self):
        for line in ORDINARY:
            with self.subTest(line):
                self.assertIsNone(relay.answering(shlex.split(line)))

    def test_the_command_line_says_no(self):
        with self.assertRaisesRegex(SystemExit, "answers the tool's permission questions"):
            relay.options(["a", "--tool", "claude -p --permission-mode acceptEdits"])

    def test_help_claims_only_what_it_knows(self):
        said = " ".join(relay.__doc__.split())
        self.assertIn("a switch it knows", said)
        self.assertNotIn("that switches such questions off is refused", said)


for number, line in enumerate(REFUSED):
    def one(self, line=line):
        self.assertIsNotNone(relay.answering(shlex.split(line)), line)
    setattr(Switches, "test_refused_%02d" % number, one)


if __name__ == "__main__":
    unittest.main()
