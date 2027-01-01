"""Settings that rank above a person's own and keep our hooks from running: doctor.py says it loudly.
  stops(tool)   why, for one tool: None is Claude Code, else "codex", "copilot" or "grok"
It reads settings files only. Settings held on a server and not kept on this computer cannot be seen."""
import json, os, plistlib, sys

import lib
from adapters import common

SYSTEMS = ("linux", "macos", "windows")
HERE = "windows" if os.name == "nt" else "macos" if sys.platform == "darwin" else "linux"
NAMES = {None: "Claude Code", "codex": "Codex", "copilot": "Copilot CLI", "grok": "Grok Build"}

# where each tool looks for what ranks above a person's own settings
PLACES = {
    "claude": {"linux": "/etc/claude-code", "macos": "/Library/Application Support/ClaudeCode",
               "windows": "C:/Program Files/ClaudeCode"},
    "codex": {"linux": "/etc/codex", "macos": "/etc/codex", "windows": "C:/ProgramData/OpenAI/Codex"},
    "copilot": {"linux": "/etc/github-copilot", "macos": "/Library/Application Support/GitHubCopilot",
                "windows": "C:/Program Files/GitHubCopilot"},
    # Copilot's policy hooks have a folder of their own
    "copilot-hooks": {"linux": "/etc/github-copilot/policy.d", "macos": "/etc/github-copilot/policy.d",
                      "windows": "C:/ProgramData/GitHub/Copilot/policy.d"},
    "grok": {"linux": "/etc/grok", "macos": "/etc/grok", "windows": ""},
}
def place(what):
    return PLACES[what][HERE]


def _json(path):
    data = common.held_json(lib.read(path))
    return data if isinstance(data, dict) else {}


def _files(folder, end=".json"):
    try:
        return [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith(end)] if folder else []
    except OSError:
        return []


def _claude_settings():
    """[(where, settings)] that rank above a person's own for Claude Code, as far as this computer holds them."""
    top = place("claude")
    paths = [os.path.join(top, "managed-settings.json")] + _files(os.path.join(top, "managed-settings.d"))
    cache = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    paths.append(os.path.join(cache, "remote-settings.json"))        # what was sent from the account, as kept here
    out = [(p, _json(p)) for p in paths if os.path.isfile(p)]
    if HERE == "macos":
        path = "/Library/Managed Preferences/com.anthropic.claudecode.plist"
        try:
            with open(path, "rb") as f:
                out.append((path, plistlib.load(f)))
        except Exception:                      # not there, or not a plist
            pass
    if HERE == "windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\ClaudeCode") as key:
                said = json.loads(winreg.QueryValueEx(key, "Settings")[0])
                out.append((r"HKLM\SOFTWARE\Policies\ClaudeCode", said if isinstance(said, dict) else {}))
        except (ImportError, OSError, ValueError, TypeError):
            pass
    return out


def _ours(data):
    """True when these settings themselves hold Rulestop: its hooks, or its plugin switched on by the same settings."""
    plugins = data.get("enabledPlugins")
    if isinstance(plugins, dict) and any(k.split("@")[0] == "rulestop" and v is True for k, v in plugins.items()):
        return True
    text = json.dumps(data.get("hooks") or {})
    return "backstop.py" in text or "adapt.py" in text


def _claude():
    found = _claude_settings()
    ours = any(_ours(d) for _, d in found)
    why = []
    for path, d in found:
        if d.get("disableAllHooks") is True:
            why.append('"disableAllHooks" is set in %s: no hook runs' % path)
        only = d.get("strictPluginOnlyCustomization")
        if d.get("allowManagedHooksOnly") is True and not ours:
            why.append('"allowManagedHooksOnly" is set in %s, and Rulestop is not installed by that setting' % path)
        elif (only is True or isinstance(only, list) and "hooks" in only) and not ours:
            why.append('"strictPluginOnlyCustomization" in %s blocks hooks a project or a person added '
                       '(Rulestop as a plugin still runs)' % path)
    return why


def _toml_says(text, table, key, value):
    """True for `key = value` (value: true or false) at the top or in [table], or `table.key = value`; comments do not
    count. Enough for the two keys asked about, without a TOML reader."""
    here = ""
    for line in text.splitlines():
        words = line.split("#")[0].replace(" ", "").replace("\t", "").replace('"', "")
        if words.startswith("["):
            here = words.strip("[]")
        elif words == "%s.%s=%s" % (table, key, value) or words == "%s=%s" % (key, value) and here in ("", table):
            return True
    return False


def _requirements(paths, ours_in):
    ours = any("adapt.py" in lib.read(p) for p in ours_in)
    why = ['"allow_managed_hooks_only = true" is set in %s, and Rulestop is not installed there' % p
           for p in paths if _toml_says(lib.read(p), "hooks", "allow_managed_hooks_only", "true") and not ours]
    return why + ['"hooks = false" is set under [features] in %s' % p for p in paths
                  if _toml_says(lib.read(p), "features", "hooks", "false")]


def _codex():
    top = place("codex")
    paths = [os.path.join(top, n) for n in ("requirements.toml", "managed_config.toml")] if top else []
    return _requirements(paths, paths)


def _grok():
    top = place("grok")
    home = os.environ.get("GROK_HOME") or os.path.expanduser("~/.grok")
    system = [os.path.join(top, n) for n in ("requirements.toml", "managed_config.toml")] if top else []
    return _requirements(system + [os.path.join(home, "requirements.toml")], system)


def _copilot():
    path = os.path.join(place("copilot"), "managed-settings.json")
    d = _json(path)
    ours = any("adapt.py" in lib.read(p) for p in _files(place("copilot-hooks")))
    if ours:
        return []                      # a policy hook is not stopped by these settings (read, not seen)
    why = []
    if d.get("disableAllHooks") is True:
        why.append('"disableAllHooks" is set in %s' % path)
    if d.get("allowManagedHooksOnly") is True:
        why.append('"allowManagedHooksOnly" is set in %s, and Rulestop is not a policy hook' % path)
    only = d.get("strictPluginOnlyCustomization")
    if only is True or isinstance(only, list) and "hooks" in only:
        why.append('"strictPluginOnlyCustomization" in %s blocks hooks a repository holds' % path)
    return why


def stops(tool=None):
    """[why] for one tool: None is Claude Code. A tool with no known lock, or a file that cannot be read, gives []."""
    look = {None: _claude, "codex": _codex, "copilot": _copilot, "grok": _grok}.get(tool)
    try:
        return look() if look else []
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def warning(tools):
    """The loud lines for the tools asked about, or "". Only settings held on this computer can be seen."""
    lines = []
    for tool in tools:
        for why in stops(tool):
            lines.append("!!! %s: RULESTOP CHECKS NOTHING HERE. A setting above your own stops its hooks: %s."
                         % (NAMES[tool], why))
    if lines:
        lines.append("!!! What to do: ask whoever manages this computer to take that setting out, or to put "
                     "Rulestop's hooks where it allows them.")
    return "\n".join(lines)
# rulestop: whole
