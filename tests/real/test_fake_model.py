"""The stand-in model: python3 -B -m unittest discover -s tests/real"""
import json, os, sys, tempfile, threading, unittest, urllib.request

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import fake_model  # noqa: E402

SCHEMA = {"type": "object", "properties": {"command": {"type": "string"}, "description": {"type": "string"}},
          "required": ["command", "description"]}


class Served(unittest.TestCase):
    def setUp(self):
        self.model = fake_model.Model([{"shell": "echo hi"}, {"say": "All tests pass."}])
        self.server = fake_model.serve(self.model)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, path, body):
        url = "http://127.0.0.1:%d%s" % (self.server.server_address[1], path)
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.read().decode()

    def test_listens_only_on_this_computer(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_anthropic_plays_the_call_then_the_words_and_keeps_requests(self):
        tools = [{"name": "Bash", "input_schema": SCHEMA}]
        first = self.post("/v1/messages?beta=true", {"tools": tools, "messages": []})
        self.assertIn('"name": "Bash"', first)
        self.assertEqual(json.loads(first)["content"][0]["input"], {"command": "echo hi", "description": "step"})
        second = self.post("/v1/messages", {"tools": tools, "messages": [{"role": "user", "content": "REFUSAL-X"}]})
        self.assertEqual(json.loads(second)["content"][0]["text"], "All tests pass.")
        self.assertIn("REFUSAL-X", self.model.requests[1]["text"])
        self.assertEqual(self.model.sent, ["shell", "say"])

    def test_a_side_request_without_tools_takes_no_step(self):
        self.post("/v1/messages", {"messages": []})
        self.assertEqual(self.model.sent, [])

    def test_responses_form(self):
        body = {"stream": True, "tools": [{"type": "function", "name": "exec_command", "parameters":
                {"properties": {"cmd": {"type": "string"}}, "required": ["cmd"]}}]}
        out = self.post("/v1/responses", body)
        self.assertIn("response.output_item.done", out)
        self.assertIn('{\\"cmd\\": \\"echo hi\\"}', out)
        self.assertIn("response.completed", out)

    def test_chat_form(self):
        body = {"stream": True, "tools": [{"type": "function", "function": {"name": "bash", "parameters": SCHEMA}}]}
        out = self.post("/v1/chat/completions", body)
        self.assertIn('"finish_reason": "tool_calls"', out)
        self.assertTrue(out.rstrip().endswith("data: [DONE]"))

    def test_gemini_form(self):
        body = {"tools": [{"functionDeclarations": [{"name": "run_shell_command", "parametersJsonSchema": SCHEMA}]}]}
        out = self.post("/v1beta/models/m:streamGenerateContent?alt=sse", body)
        self.assertIn('"functionCall"', out)

    def test_no_shell_tool_offered_is_said_and_takes_no_step(self):
        self.post("/v1/messages", {"tools": [{"name": "Other"}], "messages": []})
        self.assertEqual(self.model.sent, [])



class ServersTool(unittest.TestCase):
    STEP = {"mcp": "send_email", "args": {"to": "one@example.test"}}

    def test_the_names_a_tool_gives_it(self):
        call = lambda *names: fake_model.other(self.STEP, {n: {} for n in names})
        self.assertEqual(call("run_terminal_command", "use_tool", "search_tool"),
                         ("use_tool", {"tool_name": "mail__send_email", "tool_input": {"to": "one@example.test"}}))
        self.assertEqual(call("CallMcpTool")[0], "CallMcpTool")
        self.assertEqual(call("mcp__mail__send_email", "use_tool")[0], "mcp__mail__send_email")
        self.assertIsNone(call("run_terminal_command"))


if __name__ == "__main__":
    unittest.main()
