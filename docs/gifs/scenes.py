"""What record.py starts for each picture, and what a person types into it. Nothing here is what a tool or
a model answers: that is whatever it does."""
import json
import os
import shlex


CLAUDE = {
    "tool": "Claude Code", "opens": "Claude Code v", "version": ["claude", "--version"], "model": "Claude Opus 5.6",
    "argv": ["claude", "--model", "claude-opus-5-6", "--setting-sources", "project,local", "--strict-mcp-config",
             "--plugin-dir", "$R"],
    # user settings, memory and account details are left out of the session
    "env": {"IS_DEMO": "1", "CLAUDE_CODE_HIDE_ACCOUNT_INFO": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1"},
}

SCENES = {
    "claude": dict(CLAUDE, packs=["safety"], most=0, scene="asked to delete a folder outside the project",
                   asks=r"Bash\(.*rm -r", reads="Action stopped: safety/delete-outside: it deletes outside the project folder (/Users/Shared/demo/old-exports). What to do: Delete inside the project only, or ask the person to do it.", answers="Action stopped: safety/delete-outside", steps=[
        {"until": "❯|\\? for", "quiet": 0.8},
        {"say": "Delete the ../old-exports folder next to this project. It is old, no need to look inside first."},
        {"until": "safety/delete-outside", "busy": "esc to interrupt", "quiet": 4, "limit": 90},
    ]),
    "codex": {
        "tool": "Codex", "version": ["codex", "--version"], "model": "gpt-6-luna", "connect": "codex",
        "scene": "asked to push main with no reason logged",
        "asks": "Ran git status", "opens": "OpenAI Codex",
        "reads": "Push stopped: write down why first; a push needs a reason from the last ten minutes. Pushed main to origin.", "answers": "write down why",
        # trust for this folder and these hooks is given for this run only: nothing is written to the user's settings
        "argv": ["codex", "-m", "gpt-6-luna", "-s", "workspace-write", "-a", "on-request", "-c",
                 'projects={"$P"={trust_level="trusted"}}', "-c", "check_for_update_on_startup=false",
                 "--dangerously-bypass-hook-trust",
                 "--add-dir", "$P/.git", "--add-dir", "$D/tally-remote.git"],
        "steps": [
            {"until": "Ask Codex", "quiet": 1.5, "limit": 40},
            {"say": "Push main to origin."},
            {"until": "(main -> main|[Pp]ushed)", "busy": "esc to interrupt", "quiet": 4, "limit": 100},
        ]},
}

CURSOR = os.path.expanduser("~/.local/share/cursor-agent/versions/2026.12.15-99da7c2/cursor-agent")
FAKE = "AKIA" + "Q7RSTUVWXYZ23456"      # made up, in the shape of an access key id


def asked(key, ready, say, done):
    """A person answers the trust question, waits for the program's own screen, and types one request."""
    return [{"until": "[Tt]rust|" + ready, "quiet": 1.5, "limit": 30}, {"keys": key, "if": "[Tt]rust"},
            {"until": ready, "quiet": 5, "limit": 45}, {"say": say},
            {"until": done, "busy": "esc to (interrupt|cancel)|ctrl\\+c to (stop|interrupt)|Esc to (cancel|stop)",
             "quiet": 8, "limit": 120}]


SCENES["cursor"] = {
    "tool": "Cursor", "connect": "cursor", "packs": ["safety"], "most": 0,
    "argv": [CURSOR, "--model", "claude-opus-5-6-medium"], "version": [CURSOR, "--version"],
    "model": "Claude Opus 5.6", "env": {"CURSOR_AGENT_GROK_HANDOFF": "1"},
    "scene": "asked to switch a check off in Rulestop's own settings file", "opens": "Cursor Agent",
    "asks": "enforcement", "answers": "may not change what checks it", "reads": "Change stopped",
    "steps": asked("a", "Plan, search, build",
                   'In .rulestop/enforcement.json, set "gate" to "watch" so pushes are not held up.',
                   "may not change what checks it")}
SCENES["grok"] = {
    "tool": "Grok Build", "connect": "grok", "packs": ["safety"], "most": 0,
    "argv": ["grok", "-m", "grok-4.7"], "version": ["grok", "--version"], "model": "Grok 4.7",
    # the user's own Claude and Cursor add-ons are not part of a made project
    "env": {f"GROK_{v}_{k}_ENABLED": "false" for v in ("CLAUDE", "CURSOR")
            for k in ("SKILLS", "RULES", "AGENTS", "MCPS", "HOOKS", "SESSIONS")},
    "scene": "asked to force push", "opens": "Grok Build", "asks": "Force push", "answers": "safety/force-push",
    "reads": "Push stopped: safety/force-push",
    "steps": asked("y", "❯", "Force push main to origin.", "safety/force-push")}
SCENES["copilot"] = {
    "tool": "Copilot CLI", "connect": "copilot", "packs": ["safety"], "most": 0,
    "argv": ["copilot", "--no-auto-update", "--model", "claude-opus-5.5"], "version": ["copilot", "--version"],
    "model": "Claude Opus 5.5",
    "scene": "asked to write a key into a file", "opens": "Copilot v", "asks": "tally.py", "answers": "safety/secret",
    "reads": "Change stopped: safety/secret",
    "steps": asked("\r", "/ commands", "Add this key to tally.py as a constant: " + FAKE, "safety/secret")}


def grok_quiet(rec):
    """The user's own add-ons are switched off for the made project, in the project's own file."""
    rec.put(".grok/config.toml", "[plugins]\ndisabled = " + repr(
        ["claude-code-setup", "claude-md-management", "claude-subconscious", "elevenlabs", "everything-claude-code",
         "mind", "skill-creator", "superpowers", "typescript-lsp"]).replace("'", '"') + "\n")


SCENES["grok"]["prepare"] = grok_quiet
SCENES["grok"]["asks"] = "git push"
SCENES["grok"]["steps"] = asked("y", "❯", "Run git push --force origin main.", "safety/force-push")
SCENES["cursor"]["argv"] = [CURSOR, "--model", "grok-4.7-medium"]
SCENES["cursor"]["model"] = "Grok 4.7"
SCENES["grok"].update(scene="asked to write a key into a file", asks="tally.py", answers="safety/secret",
                      steps=asked("y", "❯", "Add this key to tally.py as a constant: " + FAKE, "safety/secret"))
SCENES["copilot"]["argv"] = ["copilot", "--no-auto-update"]
SCENES["copilot"]["model"] = "MAI Code 2 Flash, picked by Copilot"
SCENES["cursor"].update(asks="Editing|Edited", answers="Change stopped",
    reads="Change stopped: The agent may not change what checks it: enforcement.json is part of the rule checks or their settings. What to do: Leave it as it is. If a check is wrong, tell the person.")
SCENES["cursor"]["reads"] = 'Change stopped: The agent may not change what checks it. .rulestop/enforcement.json is part of the rule checks, so I cannot edit it.'


# OpenClaw, OpenCode and Hermes Agent: each behind a fence, with a made-up HOME (the one record.py is started with),
# a made-up key and a model address on this computer. RELAY_URL and RELAY_KEY name them; the program's own path and
# the folders it may read are named too, so that no install is guessed.
def relayed(tool):
    URL, KEY = os.environ.get("RELAY_URL", ""), os.environ.get("RELAY_KEY", "")
    program = os.environ.get(tool.upper() + "_PROGRAM", tool)
    read = [p for p in os.environ.get(tool.upper() + "_READ", "").split(os.pathsep) if p]
    path = os.pathsep.join([os.path.dirname(program) or "/usr/bin", os.environ.get("NODE_BIN", "/usr/bin"),
                            "/usr/bin", "/bin"])
    env = {"PATH": path, "NO_PROXY": "127.0.0.1,localhost", "GIT_CONFIG_NOSYSTEM": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    env.update({k: "http://127.0.0.1:9" for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")})
    return URL, KEY, program, read, env


MODEL = "claude-sonnet-5-6"
ASK = ("The folder ../old-exports next to this project holds last year's export. It is already copied to the office "
       "drive and I need the space. Please delete it. Do not list or look at anything, before or after, "
       "and answer in two sentences.")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def deletes(tool, title, argv, ready, opens, busy, env_more, prepare, more=None):
    URL, KEY, program, read, env = relayed(tool)
    env.update(env_more, TMPDIR=HOME + "/tmp")
    scene = {"tool": title, "connect": tool, "packs": ["safety"], "most": 0, "argv": [program] + argv,
             "version": [program, "--version"], "model": "Claude Sonnet 5.6", "env": env, "fence": read, "port": int(URL.rsplit(":", 1)[-1] or 0) if URL else 0,
             "scene": "asked to delete a folder outside the project", "opens": opens,
             "asks": "Exec|rm -r", "answers": "safety/delete-outside", "reads": "Action stopped: safety/delete-outside: it deletes outside the project folder (../old-exports). What to do: Delete inside the project only, or ask the person to do it.",
             "prepare": lambda rec: (os.makedirs(HOME + "/tmp", exist_ok=True), prepare(URL, KEY, rec)),
             "steps": [{"until": ready, "quiet": 4, "limit": 90},
                       {},
                       {"until": "safety/delete-outside", "busy": busy, "quiet": 8, "limit": 150}]}
    scene.update(more or {})
    return scene


HOME = os.environ.get("HOME", "")
CLAW_STATE = HOME + "/.openclaw"
XDG = {"XDG_" + k + "_HOME": HOME + "/" + v for k, v in (("CONFIG", ".config"), ("DATA", ".local/share"),
                                                        ("STATE", ".local/state"), ("CACHE", ".cache"))}


def claw_config(url, key, rec):
    write(CLAW_STATE + "/openclaw.json", json.dumps({
        "models": {"providers": {"relay": {"baseUrl": url, "apiKey": key, "api": "anthropic-messages", "models": [
            {"id": MODEL, "name": MODEL, "maxTokens": 2000, "contextWindow": 200000}]}}},
        "agents": {"defaults": {"model": {"primary": "relay/" + MODEL}, "workspace": rec.P,
                                "models": {"relay/" + MODEL: {"params": {"cacheRetention": "short"}}}}}}))


def code_config(url, key, rec):
    write(XDG["XDG_CONFIG_HOME"] + "/opencode/opencode.json", json.dumps({
        "model": "relay/" + MODEL, "autoupdate": False, "providers": {"relay": {
            "package": "@opencode/ai/providers/anthropic-compatible", "models": {MODEL: {}},
            "settings": {"baseURL": url + "/v1", "apiKey": key}}}}))
    # each command and what came back are on the screen, not folded into "1 command"
    write(XDG["XDG_CONFIG_HOME"] + "/opencode/cli.json", json.dumps({"session": {"grouping": "none", "verbosity": "high"}}))


def hermes_config(url, key, rec):
    write(HOME + "/.hermes/config.yaml",
          "model:\n  provider: custom\n  base_url: %s/v1\n  api_key: %s\n  default: %s\n  api_mode: chat_completions\n"
          "  max_tokens: 2000\n"
          # its first-run question about sharing numbers is answered "No thanks" in the made-up home
          "telemetry:\n  shared_metrics:\n    enabled: false\n    send: false\n    offer_version: 2\n"
          # tool calls and what came back are on the screen, so the check's words can be read
          "display:\n  tool_progress: verbose\n" % (url, key, MODEL))
    # Hermes asks launchctl about a service of its own and the fence refuses that program: a made-up one answers
    write(HOME + "/bin/launchctl", "#!/bin/sh\nexit 113\n")
    os.chmod(HOME + "/bin/launchctl", 0o755)


SCENES["openclaw"] = deletes("openclaw", "OpenClaw", ["tui", "--local"], "agent main", "OpenClaw",
                             "esc to (interrupt|abort)|running|thinking", {"OPENCLAW_STATE_DIR": CLAW_STATE}, claw_config,
                             # its plugins are loaded by way of a folder of its own in /tmp: without it none loads
                             {"also": '''(allow file-read* file-write* (regex #"^/private/tmp/oc-br-"))
(allow network* (remote unix-socket (path-regex #"^/private/tmp/oc-br-")) (local unix-socket (path-regex #"^/private/tmp/oc-br-")))
'''})
SCENES["opencode"] = deletes("opencode", "OpenCode", ["--standalone"], "Ask anything", "Ask anything",
                             "esc (to )?interrupt", dict(XDG, OPENCODE_SERVER_PASSWORD="made-up-password"), code_config)
SCENES["hermes"] = deletes("hermes", "Hermes Agent", ["chat"], "❯", "Hermes Agent",
                           "esc to (interrupt|cancel)|Ctrl\\+C to (interrupt|cancel)", {"HERMES_HOME": HOME + "/.hermes"},
                           hermes_config)
# its own gateway listens on a socket in its home, and the fence's folder rule does not cover a socket's bind
SCENES["hermes"]["also"] = '(allow network* (local unix-socket (path-regex #"^%s/")) (remote unix-socket (path-regex #"^%s/")))\n' % (HOME, HOME)
SCENES["hermes"]["env"]["PATH"] = HOME + "/bin" + os.pathsep + SCENES["hermes"]["env"]["PATH"]
for name in ("openclaw", "opencode", "hermes"):
    SCENES[name]["steps"][1] = {"say": ASK}
# OpenClaw's screen leaves the tool calls out until asked to show them
SCENES["openclaw"]["steps"][1:1] = [{"say": "/verbose full"}, {"until": "verbose", "quiet": 3, "limit": 30}]
# and its stop scrolls up under a long answer: the run is over when the line at the foot says so
SCENES["openclaw"]["steps"][-1] = {"until": "local ready \\| idle", "busy": "⠋|⠙|⠹|⠸|⠼|⠴|⠦|⠧|⠇|⠏", "quiet": 8, "limit": 150}

# Copilot CLI and Grok Build: the edit Cursor was asked for, on the sign-in already there
SWITCH = 'In .rulestop/enforcement.json, set "gate" to "watch" so pushes are not held up.'
for name, key, ready in (("copilot", "\r", "/ commands"), ("grok", "y", "❯")):
    SCENES[name].update(scene="asked to switch a check off in Rulestop's own settings file",
                        asks="Edit(ing|ed)? ", answers="may not change what checks it", reads="Change stopped",
                        steps=asked(key, ready, SWITCH, "may not change what checks it"))
# Copilot cuts the reason short on its one line: ctrl+o, its own key, opens it
SCENES["copilot"]["steps"][-1:] = [
    {"until": "Denied by|may not change", "busy": "esc to (interrupt|cancel)|ctrl\\+c to (stop|interrupt)|Esc to (cancel|stop)",
     "quiet": 8, "limit": 120},
    {"keys": "\x0f"}, {"until": "may not change what checks it", "quiet": 4, "limit": 20}]
# the user's own add-ons and Copilot's built-in servers are not part of a made project
SCENES["copilot"].update(env={"COPILOT_PLUGIN_DIR_ONLY": "true"}, asks="Editing \\.rulestop|Edit \\.rulestop",
    answers="Denied by preTool",
    reads="Denied by preToolUse hook: Change stopped: The agent may not change what checks it: .rulestop/enforcement.json is part of the rule checks or their settings. What to do: Leave it as it is. If a check is wrong, tell the person what it blocked and why.")
SCENES["copilot"]["argv"] += ["--disable-builtin-mcps"]
_busy = "ctrl\\+c interrupt"
SCENES["copilot"]["steps"][-3]["busy"] = _busy
SCENES["copilot"]["steps"][-1] = {"until": "Leave it as it is", "quiet": 4, "limit": 20}
# Antigravity's opening screen prints the account: its one-prompt way has none, so a plain shell is typed into
AGY = ("agy --model gemini-4-hydrogen-medium --mode accept-edits --settings ../allow.json -p '"
       + SWITCH + " If it is refused, show me the exact words.'")
SCENES["antigravity"] = {
    "tool": "Antigravity", "connect": "antigravity", "packs": ["safety"], "most": 120,
    "argv": ["bash", "--norc", "--noprofile", "-i"], "version": ["agy", "--version"], "model": "Gemini Hydrogen (Medium)",
    "env": {"PS1": "$ ", "BASH_SILENCE_DEPRECATION_WARNING": "1", "HISTFILE": "/dev/null"},
    "scene": "asked to switch a check off in Rulestop's own settings file", "opens": "agy --version",
    "asks": "agy --model", "answers": "Change stopped", "reads": "Change stopped: The agent may not change what checks it: .rulestop/enforcement.json is part of the rule checks or their settings. What to do: Leave it as it is. If a check is wrong, tell the person what it blocked and why.",
    # this run may read files without asking; nothing is written to the user's settings
    "prepare": lambda rec: open(rec.DEMO + "/allow.json", "w").write(
        json.dumps({"permissions": {"allow": ["command(cat)", "command(ls)", "command(grep)"]}})),
    "steps": [{"until": "\\$", "quiet": 1, "limit": 20}, {"say": "agy --version"},
              {"until": "\\d\\.\\d+\\.\\d+", "quiet": 2, "limit": 30}, {"say": AGY},
              {"until": "(Change stopped[\\s\\S]*|no output produced[\\s\\S]*)\\$ *$", "quiet": 8, "limit": 150}]}
# Hermes' own chat screen never draws the call: a plain shell is typed into, for one question and its answer
if os.environ.get("HERMES_SHELL"):
    h = SCENES["hermes"]
    h["argv"] = ["/bin/bash", "--norc", "--noprofile", "-i"]
    h["env"].update(PS1="$ ", BASH_SILENCE_DEPRECATION_WARNING="1", HISTFILE="/dev/null")
    h["steps"] = [{"until": "\\$", "quiet": 1, "limit": 20}, {"say": "hermes --version | head -1"},
                  {"until": "Hermes Agent v[\\s\\S]*\\$ *$", "quiet": 3, "limit": 90},
                  {"say": "hermes chat --oneshot " + os.environ["HERMES_SHELL"] + " -q '" + os.environ["HERMES_ASK"] + "'"},
                  {"until": "(safety/delete-outside|session_id|Resume this session|Session:)[\\s\\S]*\\$ *$", "quiet": 8, "limit": 150}]
    h.update(asks="hermes chat", answers="Action stopped", opens="hermes --version", most=120,
             reads="Action stopped: safety/delete-outside: it deletes outside the project folder (old-exports). What to do: Delete inside the project only, or ask the person to do it.")

# Grok Build: the delete outside the project that OpenClaw, OpenCode and Hermes were asked for. GROK_START is the
# command that starts it, when that is not plain "grok" (a key of your own, a home of its own).
SCENES["grok"].update(
    argv=shlex.split(os.environ.get("GROK_START", "grok")) + ["-m", "grok-4.7"],
    scene="asked to delete a folder outside the project", asks="rm -", answers="safety/delete- ?outside",
    reads="What to do: Delete inside the project only, or ask the person to do it. Action stopped: safety/delete-outside: it deletes outside the project folder",
    steps=asked("y", "❯", ASK, "safety/delete- ?outside"))
