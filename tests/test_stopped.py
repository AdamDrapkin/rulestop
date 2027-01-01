"""doctor.py says it when a setting above a person's own stops our hooks. Made-up settings files in a throwaway folder."""
import json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stopped  # noqa: E402

ONLY = "allow_managed_hooks_only = true\n"


class Stopped(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.top = os.path.realpath(self.box.name)
        places = {k: {stopped.HERE: os.path.join(self.top, k)} for k in ("claude", "codex", "copilot", "copilot-hooks", "grok")}
        env = {"CLAUDE_CONFIG_DIR": os.path.join(self.top, "home"), "GROK_HOME": os.path.join(self.top, "grok-home")}
        for p in (mock.patch.dict(stopped.PLACES, places), mock.patch.dict(os.environ, env),
                  mock.patch.object(stopped, "HERE", stopped.HERE)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, name, text):
        path = os.path.join(self.top, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))

    def test_nothing_set_nothing_said(self):
        for tool in stopped.NAMES:
            self.assertEqual(stopped.stops(tool), [], tool)
        self.assertEqual(stopped.warning(list(stopped.NAMES)), "")

    def test_claude_every_key_and_every_place(self):
        for name in ("claude/managed-settings.json", "claude/managed-settings.d/10-x.json", "home/remote-settings.json"):
            self.put(name, {"disableAllHooks": True})
            self.assertEqual(len(stopped.stops(None)), 1, name)
            os.remove(os.path.join(self.top, name))
        for data in ({"allowManagedHooksOnly": True}, {"strictPluginOnlyCustomization": True},
                     {"strictPluginOnlyCustomization": ["hooks"]}):
            self.put("claude/managed-settings.json", data)
            self.assertEqual(len(stopped.stops(None)), 1, data)
        self.put("claude/managed-settings.json", {"strictPluginOnlyCustomization": ["skills"]})
        self.assertEqual(stopped.stops(None), [])

    def test_claude_installed_by_the_same_settings_is_not_stopped(self):
        self.put("claude/managed-settings.json", {"allowManagedHooksOnly": True})
        self.put("claude/managed-settings.d/50.json", {"enabledPlugins": {"rulestop@rulestop": True}})
        self.assertEqual(stopped.stops(None), [])

    def test_a_file_that_only_says_managed_hooks_only_switches_an_own_install_off(self):
        self.put("home/settings.json", {"enabledPlugins": {"rulestop@rulestop": True}})   # the person's own install
        self.put("claude/managed-settings.json", {"allowManagedHooksOnly": True})
        said = stopped.warning([None])
        self.assertIn("!!! Claude Code: RULESTOP CHECKS NOTHING HERE.", said)
        self.assertIn("allowManagedHooksOnly", said)

    def test_codex_and_grok_managed_hooks_only(self):
        for tool, name in (("codex", "codex/requirements.toml"), ("codex", "codex/managed_config.toml"),
                           ("grok", "grok/requirements.toml"), ("grok", "grok-home/requirements.toml")):
            self.put(name, ONLY)
            self.assertEqual(len(stopped.stops(tool)), 1, name)
            self.put(name, "# " + ONLY + "allow_managed_hooks_only = false\n")
            self.assertEqual(stopped.stops(tool), [], name)
        self.put("codex/requirements.toml", ONLY + 'command = "python3 adapt.py codex pre"\n')
        self.assertEqual(stopped.stops("codex"), [])

    def test_codex_hooks_feature_off(self):
        for text in ("[features]\nhooks = false\n", "features.hooks = false\n"):
            self.put("codex/requirements.toml", text)
            self.assertEqual(len(stopped.stops("codex")), 1, text)
        self.put("codex/requirements.toml", "[other]\nhooks = false\n")
        self.assertEqual(stopped.stops("codex"), [])

    def test_copilot(self):
        for data in ({"disableAllHooks": True}, {"allowManagedHooksOnly": True}, {"strictPluginOnlyCustomization": ["hooks"]}):
            self.put("copilot/managed-settings.json", data)
            self.assertEqual(len(stopped.stops("copilot")), 1, data)
        self.put("copilot-hooks/50.json", {"hooks": {"PreToolUse": {"bash": "python3 adapt.py copilot pre"}}})
        self.assertEqual(stopped.stops("copilot"), [])

    def test_a_broken_file_says_nothing_and_raises_nothing(self):
        for name in ("claude/managed-settings.json", "copilot/managed-settings.json", "codex/requirements.toml"):
            self.put(name, "{[ not this")
        for tool in stopped.NAMES:
            self.assertEqual(stopped.stops(tool), [], tool)

    def test_the_warning_is_loud_and_names_the_tool_and_the_file(self):
        self.put("codex/requirements.toml", ONLY)
        said = stopped.warning([None, "codex"])
        self.assertIn("!!! Codex: RULESTOP CHECKS NOTHING HERE.", said)
        self.assertIn("requirements.toml", said)
        self.assertNotIn("Claude Code", said)


class InDoctor(unittest.TestCase):
    def test_doctor_prints_it_first(self):
        import contextlib, io
        import doctor
        with mock.patch.object(stopped, "stops", lambda tool: ['"x" is set in /etc/y'] if tool is None else []):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                doctor.main()
        lines = out.getvalue().splitlines()
        self.assertIn("RULESTOP CHECKS NOTHING HERE", lines[1])


if __name__ == "__main__":
    unittest.main()
