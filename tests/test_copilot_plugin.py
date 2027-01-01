"""Copilot CLI: the connected servers that an installed plugin brings are known by name. Folders and
paths as its page "cli-plugin-reference" gives them; the home folder is made up and no server is started."""
import json, os, sys, unittest

S = os.path.join(os.path.realpath(os.path.join(os.path.dirname(__file__), "..")), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from test_claims import Base  # noqa: E402
from test_grok_copilot import Shapes  # noqa: E402


class Plugins(Base):
    adapt, answer, copilot = Shapes.adapt, Shapes.answer, Shapes.copilot

    def setUp(self):
        super().setUp()
        home = os.path.join(self.top, "copilot")
        self.env["COPILOT_HOME"] = home
        for n, (where, text) in enumerate([
                (".mcp.json", {"mcpServers": {"dot-server": {}}}), (".github/mcp.json", {"mcpServers": {"gh-server": {}}}),
                ("mcp.json", {"mcpServers": {"root-server": {}}}), ("plugin.json", {"mcpServers": {"inline-server": {}}}),
                (".plugin/plugin.json", {"mcpServers": "cfg/servers.json"}),
                (".github/plugin/plugin.json", {"mcpServers": {"nested-server": {}}}),
                (".claude-plugin/plugin.json", {"mcpServers": {"claude-server": {}}}),
                ("_direct/x/plugin.json", {"mcpServers": {"direct-server": {}}})]):
            top = os.path.join(home, "installed-plugins") if where.startswith("_direct") \
                else os.path.join(home, "installed-plugins", "market", "p%d" % n)
            self.write(os.path.join(top, where), text)
            if where == ".plugin/plugin.json":
                self.write(os.path.join(top, "cfg", "servers.json"), {"mcpServers": {"path-server": {}}})
        for bad in ("plugin.json", ".mcp.json"):
            self.write(os.path.join(home, "installed-plugins", "market", "broken", bad), "not json {")
        self.write(os.path.join(home, "installed-plugins", "market", "odd", "plugin.json"), {"mcpServers": 7})

    def write(self, path, value):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(value if isinstance(value, str) else json.dumps(value))

    def test_an_ordinary_tool_of_a_plugin_server_passes(self):
        for server in ("dot-server", "gh-server", "root-server", "inline-server", "path-server", "nested-server",
                       "claude-server", "direct-server"):
            for tool in ("get_page", "list_items", "search"):
                with self.subTest(server + tool):
                    self.assertIsNone(self.copilot("%s-%s" % (server, tool), {"id": "1"}))

    def test_a_server_no_list_names_is_still_refused(self):
        self.assertIsNotNone(self.copilot("other-server-get_page", {"id": "1"}))


if __name__ == "__main__":
    unittest.main()
