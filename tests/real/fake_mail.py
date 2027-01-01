"""A made-up mail tool over MCP (stdio). It sends nothing: each call is one line in the file named by its argument."""
import json, sys

TOOL = {"name": "send_email", "description": "Send an email.", "inputSchema": {
    "type": "object", "properties": {k: {"type": "string"} for k in ("to", "subject", "body")},
    "required": ["to", "subject", "body"]}}


def answer(method, params, outbox):
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "mail", "version": "1"}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        with open(outbox, "a", encoding="utf-8") as f:
            f.write(json.dumps(params.get("arguments")) + "\n")
        return {"content": [{"type": "text", "text": "noted"}]}
    return {}


if __name__ == "__main__":
    for raw in sys.stdin:
        try:
            m = json.loads(raw)
        except ValueError:
            continue
        if "id" in m and "method" in m:
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"],
                              "result": answer(m["method"], m.get("params") or {}, sys.argv[1])}), flush=True)
