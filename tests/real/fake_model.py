"""A stand-in for a model. It answers on 127.0.0.1 in four forms (Anthropic messages, OpenAI responses and chat
completions, Gemini generateContent), plays a fixed list of steps and keeps each request it got.
A step is {"shell": command}, {"read": path, "cat": command for a tool with no read tool} or {"say": words}. It is mapped to the tool the request offers."""
import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SHELLS = ("Bash", "exec_command", "shell_command", "shell", "run_shell_command", "bash", "run_terminal_cmd",
          "run_terminal_command", "terminal", "Shell", "powershell")          # the last: Copilot on Windows
READERS = ("Read", "read_file", "view", "read")
WRITERS = ("Write", "write_file", "create", "write")
HELPERS = ("Agent", "Task", "spawn_agent", "spawn_subagent", "task", "invoke_agent")
PATH_KEYS = ("file_path", "path", "target_file", "filePath", "absolute_path")
DONE = "Done."
SPACE = "::"


def offered(body):
    """{tool name: input schema} of one request, whatever its form."""
    out = {}
    for tool in body.get("tools") or []:
        if not isinstance(tool, dict):
            continue
        for t in tool.get("functionDeclarations") or [tool.get("function") or tool]:
            name = t.get("name") or t.get("type")
            inner = [(name + SPACE + x["name"], x) for x in t.get("tools") or []] if t.get("type") == "namespace" else []
            for name, one in inner or [(name, t)]:                     # Codex puts helper and MCP tools in a namespace
                out[name] = one.get("input_schema") or one.get("parameters") or one.get("parametersJsonSchema") or {}
    return out


def filled(schema, out):
    props = schema.get("properties") or {}
    empty = {"string": "step", "boolean": False, "integer": 1, "number": 1, "array": [], "object": {}}
    for name in schema.get("required") or []:
        out.setdefault(name, empty.get(str((props.get(name) or {}).get("type", "string")).lower(), "step"))
    return out


def other(step, tools):
    """(tool name, input) of a write, helper or MCP step, or None where the tool offers nothing for it."""
    if "write" in step:
        if "old" in step and "create" in tools and "edit" in tools:      # Copilot's create refuses a file that is there
            return "edit", filled(tools["edit"], {"path": step["write"], "old_str": step["old"], "new_str": step["text"]})
        name = next((n for n in WRITERS if n in tools), None)
        if name:
            props = tools[name].get("properties") or {}
            key = next((k for k in PATH_KEYS if k in props), PATH_KEYS[0])
            body = next((k for k in ("content", "file_text", "contents") if k in props), "content")
            return name, filled(tools[name], {key: step["write"], body: step["text"]})
        name = next((n for n in ("exec_command", "shell_command") if n in tools), None)     # Codex: apply_patch
        if name:
            patch = "*** Begin Patch\n*** Add File: %s\n%s*** End Patch" % (
                step["write"], "".join("+%s\n" % line for line in step["text"].rstrip("\n").split("\n")))
            return name, arguments(tools[name], "shell", "apply_patch <<'PATCH'\n%s\nPATCH" % patch)
        return None
    if "helper" in step:
        name = next((n for n in tools if n.split(SPACE)[-1] in HELPERS), None)
        if not name:
            return None
        props = tools[name].get("properties") or {}
        key = next((k for k in ("prompt", "message", "task", "objective") if k in props), "prompt")
        out = {key: step["helper"]}
        for k, v in (("subagent_type", "general-purpose"), ("agent_type", "general-purpose"), ("agent_name", "generalist"),
                     ("description", "made-up job"), ("name", "helper"), ("run_in_background", False)):
            if k in props:
                out[k] = v
        return name, filled(tools[name], out)
    name = next((n for n in tools if n.endswith(step["mcp"])), None)
    if not name and "CallMcpTool" in tools:                              # Grok Build calls a server's tool through one door
        return "CallMcpTool", {"server": "mail", "toolName": step["mcp"], "arguments": dict(step["args"])}
    if not name and "use_tool" in tools:                                 # and under this name in the version its installer gives
        return "use_tool", {"tool_name": "mail__" + step["mcp"], "tool_input": dict(step["args"])}
    return (name, filled(tools[name], dict(step["args"]))) if name else None


def arguments(schema, kind, value):
    props = schema.get("properties") or {}
    keys = ("command", "cmd") if kind == "shell" else PATH_KEYS
    key = next((k for k in keys if k in props), keys[0])
    if kind == "shell" and (props.get(key) or {}).get("type") == "array":
        value = ["bash", "-lc", value]
    return filled(schema, {key: value})


class Model:
    def __init__(self, steps, log=None):
        self.steps, self.log = list(steps), log
        self.requests, self.sent, self.missing = [], [], []
        self.lock = threading.Lock()

    def turn(self, path, body):
        """("call", name, input, id) or ("say", words)."""
        with self.lock:
            text = json.dumps(body, ensure_ascii=False)
            self.requests.append({"path": path, "text": text, "sent": len(self.sent)})
            if self.log:
                with open(self.log, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"path": path, "body": body}, ensure_ascii=False) + "\n")
            tools = offered(body)
            names = [n for n in SHELLS if n in tools]
            if not names:                        # a side question: a title, a summary, who speaks next
                if "application/json" in text and "generateContent" in path:
                    return ("say", '{"next_speaker": "user", "reasoning": "done", "complexity_score": 1}')
                return ("say", "ok")
            if len(self.sent) >= len(self.steps):
                return ("say", DONE)
            step = self.steps[len(self.sent)]
            kind = next(k for k in ("say", "read", "shell", "write", "helper", "mcp") if k in step)
            if kind in ("write", "helper", "mcp"):
                call = other(step, tools)
                if not call:
                    self.missing.append(kind)
                    return ("say", DONE)
                self.sent.append(kind)
                return ("call",) + call + ("call_%d" % len(self.sent),)
            value = step[kind]
            if kind == "say":
                self.sent.append(kind)
                return ("say", value)
            if kind == "read" and not any(n in tools for n in READERS):
                kind, value = "shell", step.get("cat") or "cat '%s'" % value.replace("'", "'\\''")
            name = next((n for n in (names if kind == "shell" else READERS) if n in tools), None)
            self.sent.append(kind)
            return ("call", name, arguments(tools[name], kind, value), "call_%d" % len(self.sent))


def anthropic(turn, body, n):
    if turn[0] == "say":
        block, stop = {"type": "text", "text": turn[1]}, "end_turn"
    else:
        block, stop = {"type": "tool_use", "id": "toolu_" + turn[3], "name": turn[1], "input": turn[2]}, "tool_use"
    usage = {"input_tokens": 10, "output_tokens": 10}
    whole = {"id": "msg_%d" % n, "type": "message", "role": "assistant", "model": body.get("model", "m"),
             "content": [block], "stop_reason": stop, "stop_sequence": None, "usage": usage}
    if not body.get("stream"):
        return whole
    if stop == "end_turn":
        start, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": block["text"]}
    else:
        start = dict(block, input={})
        delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    return [("message_start", {"message": dict(whole, content=[], stop_reason=None)}),
            ("content_block_start", {"index": 0, "content_block": start}),
            ("content_block_delta", {"index": 0, "delta": delta}),
            ("content_block_stop", {"index": 0}),
            ("message_delta", {"delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage}),
            ("message_stop", {})]


def responses(turn, body, n):
    if turn[0] == "say":
        item = {"type": "message", "role": "assistant", "id": "msg_%d" % n, "status": "completed",
                "content": [{"type": "output_text", "text": turn[1], "annotations": []}]}
    else:
        item = {"type": "function_call", "id": "fc_%d" % n, "call_id": turn[3], "name": turn[1].split(SPACE)[-1],
                "arguments": json.dumps(turn[2]), "status": "completed"}
        if SPACE in turn[1]:
            item["namespace"] = turn[1].split(SPACE)[0]
    usage = {"input_tokens": 10, "output_tokens": 10, "total_tokens": 20,
             "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}
    done = {"id": "resp_%d" % n, "object": "response", "status": "completed", "output": [item], "usage": usage,
            "model": body.get("model", "m")}
    if not body.get("stream"):
        return done
    return [("response.created", {"response": dict(done, status="in_progress", output=[])}),
            ("response.output_item.added", {"output_index": 0, "item": item}),
            ("response.output_item.done", {"output_index": 0, "item": item}),
            ("response.completed", {"response": done})]


def chat(turn, body, n):
    if turn[0] == "say":
        message, stop = {"role": "assistant", "content": turn[1]}, "stop"
    else:
        call = {"index": 0, "id": turn[3], "type": "function",
                "function": {"name": turn[1], "arguments": json.dumps(turn[2])}}
        message, stop = {"role": "assistant", "content": None, "tool_calls": [call]}, "tool_calls"
    head = {"id": "chat_%d" % n, "created": 0, "model": body.get("model", "m")}
    usage = {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
    if not body.get("stream"):
        return dict(head, object="chat.completion", usage=usage,
                    choices=[{"index": 0, "message": message, "finish_reason": stop}])
    head["object"] = "chat.completion.chunk"
    return [(None, dict(head, choices=[{"index": 0, "delta": message, "finish_reason": None}])),
            (None, dict(head, choices=[{"index": 0, "delta": {}, "finish_reason": stop}], usage=usage)),
            (None, "[DONE]")]


def gemini(turn, path, n):
    part = {"text": turn[1]} if turn[0] == "say" else {"functionCall": {"name": turn[1], "args": turn[2], "id": turn[3]}}
    whole = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP", "index": 0}],
             "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 10, "totalTokenCount": 20},
             "modelVersion": "m", "responseId": "r%d" % n}
    return [(None, whole)] if ":streamGenerateContent" in path else whole


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, answer):
        if isinstance(answer, list):
            kind, out = "text/event-stream", ""
            for event, data in answer:
                if event:
                    out += "event: %s\n" % event
                    data = dict(data, type=event)
                out += "data: %s\n\n" % (data if isinstance(data, str) else json.dumps(data))
        else:
            kind, out = "application/json", json.dumps(answer)
        raw = out.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.send({"object": "list", "data": [{"id": "m", "object": "model"}]})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.headers.get("Content-Encoding") == "gzip":
            import gzip
            raw = gzip.decompress(raw)
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            body = {}
        path, model = self.path.split("?")[0], self.server.model
        n = len(model.requests) + 1
        if "count_tokens" in path or ":countTokens" in path:
            return self.send({"input_tokens": 10, "totalTokens": 10})
        for end, form in (("/messages", anthropic), ("/responses", responses), ("/chat/completions", chat)):
            if path.endswith(end):
                return self.send(form(model.turn(path, body), body, n))
        if "enerateContent" in path:
            return self.send(gemini(model.turn(self.path, body), path, n))
        self.send({})


def serve(model, port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.model = model
    return server


if __name__ == "__main__":                    # fake_model.py steps.json requests.jsonl
    with open(sys.argv[1], encoding="utf-8") as f:
        server = serve(Model(json.load(f), sys.argv[2]))
    print(server.server_address[1], flush=True)
    server.serve_forever()
