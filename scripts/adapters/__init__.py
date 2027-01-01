"""One file for each coding tool; what all share is in common.py."""
from . import antigravity, codex, common, copilot, cursor, gemini, grok, hermes, openclaw, opencode  # noqa: F401

TOOLS = {m.NAME: m for m in (codex, cursor, antigravity, gemini, grok, copilot)}
# tools connected by a plugin of their own, with no hooks file in the project
PLUGINS = {m.NAME: m for m in (openclaw, hermes, opencode)}
ALL = dict(TOOLS, **PLUGINS)
# rulestop: whole
