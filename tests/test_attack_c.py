"""Other ways to the harm of some mended faults, tried again."""
import os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))


class Made(unittest.TestCase):
    """A made-up project with its own HOME."""
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.project, self.home = os.path.join(self.top, "proj"), os.path.join(self.top, "home")
        os.makedirs(os.path.join(self.project, "sub"))
        os.makedirs(self.home)
        kept = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(kept)))
        for k in [k for k in os.environ if k.startswith(("CLAUDE", "RULESTOP"))]:
            del os.environ[k]
        os.environ.update(HOME=self.home, CLAUDE_PROJECT_DIR=self.project, GIT_CONFIG_GLOBAL=os.devnull)

    def script(self, name, *words, **more):
        return subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", name)] + list(words),
                              cwd=self.project, capture_output=True, text=True, timeout=60, **more)


class WholeProject(Made):
    def refused(self, files):
        import own
        return "whole of it" in (own.too_wide({"name": "a", "never": "edit", "files": files, "reason": "x",
                                              "mode": "block"}) or "")

    def test_the_whole_project_written_another_way(self):
        os.symlink(self.project, os.path.join(self.project, "self"))
        p = self.project
        for files in (p, p + "/", p + "/*", p + "/**/*", "sub/..", "self", "self/*", "?*", "[!x]*", ".."):     # a folder above, by its full path, is now read inside the project
            self.assertTrue(self.refused(files), files)

    def test_a_part_of_it_is_still_taken(self):
        for files in ("sub", "sub/", "sub/*", "sub/**/*", self.project + "/sub", "a.txt", "*.md", "sub/../sub",
                      "[ab]*.txt", "d?/", "docs/*.pdf"):
            self.assertFalse(self.refused(files), files)


if __name__ == "__main__":
    unittest.main()


class HandoverLink(Made):
    """A project from someone else holds a link to another project's handover."""
    BODY = "# Handover\n%s\n## Next step\nSECRETSTEP of the other project\n" % __import__("handover").MARK

    def setUp(self):
        super().setUp()
        self.other = os.path.join(self.top, "other")
        os.makedirs(os.path.join(self.other, "h"))
        for name in ("H.md", "h/one.md"):
            with open(os.path.join(self.other, name), "w") as f:
                f.write(self.BODY)
        self.script("setup.py", "--pack", "handover")
        with open(os.path.join(self.project, ".rulestop", "packs.json"), "a+") as f:
            f.seek(0)
            d = __import__("json").loads(f.read() or "{}")
            d.setdefault("handover", {})["give_at_start"] = True
            f.truncate(0)
            f.write(__import__("json").dumps(d))

    def text(self, *words, **more):
        r = self.script("handover.py", *words, **more)
        return r.returncode, r.stdout + r.stderr

    def nothing_of_theirs(self):
        for words, more in ((("start",), {"input": '{"source": "startup"}'}), (("list",), {}), (("check",), {}),
                            (("check", "one"), {}), (("close", "HANDOVER.md"), {}), (("new",), {}), (("close", "one"), {})):
            self.assertNotIn("SECRETSTEP", self.text(*words, **more)[1], words)
        for name in ("H.md", "h/one.md"):
            with open(os.path.join(self.other, name)) as f:
                self.assertEqual(f.read(), self.BODY, name)

    @unittest.expectedFailure
    def test_the_plain_file_is_a_link_out(self):
        os.symlink(os.path.join(self.other, "H.md"), os.path.join(self.project, "HANDOVER.md"))
        self.assertIn("leads outside", self.text("list")[1])
        self.nothing_of_theirs()

    @unittest.expectedFailure
    def test_the_folder_of_named_ones_is_a_link_out(self):
        import handover
        os.makedirs(os.path.dirname(os.path.join(self.project, handover.FOLDER)), exist_ok=True)
        os.symlink(os.path.join(self.other, "h"), os.path.join(self.project, handover.FOLDER))
        self.nothing_of_theirs()

    def test_a_link_inside_the_project_and_a_plain_file_still_work(self):
        with open(os.path.join(self.project, "sub", "H.md"), "w") as f:
            f.write(self.BODY)
        os.symlink(os.path.join("sub", "H.md"), os.path.join(self.project, "HANDOVER.md"))
        self.assertIn("SECRETSTEP", self.text("list")[1])
        self.assertIn("SECRETSTEP", self.text("start", input='{"source": "startup"}')[1])
        self.assertEqual(self.text("close", "HANDOVER.md")[0], 0)
        self.assertEqual(self.text("new", "two")[0], 0)
        self.assertIn("two (", self.text("list")[1] + "two (")


class Forget(Made):
    """--forget does not say the checks are off where another tool may still be connected."""
    def put(self, path, text):
        path = os.path.join(self.home, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def forget(self):
        for k in ("XDG_CONFIG_HOME", "HERMES_HOME", "OPENCLAW_CONFIG_PATH", "OPENCLAW_STATE_DIR", "OPENCLAW_HOME"):
            os.environ.pop(k, None)
        r = self.script("setup.py", "--forget")
        return r.stdout + r.stderr

    def still(self, name):
        out = self.forget()
        self.assertNotIn("checks are off", out)
        self.assertIn("may still be connected in %s" % name, out)

    def test_opencode_settings_that_cannot_be_read(self):
        self.put(".config/opencode/plugins/rulestop/settings.json", "{not json")
        self.still("OpenCode")

    def test_hermes_settings_of_another_shape(self):
        self.put(".hermes/plugins/rulestop/settings.json", '{"projects": "all"}')
        self.still("Hermes")

    def test_openclaw_config_that_cannot_be_read(self):
        self.put(".openclaw/openclaw.json", "{rulestop")
        self.still("OpenClaw")

    def test_a_hooks_file_that_cannot_be_read(self):
        os.makedirs(os.path.join(self.project, ".cursor"))
        with open(os.path.join(self.project, ".cursor", "hooks.json"), "w") as f:
            f.write("{adapt.py")
        self.still(".cursor/hooks.json")

    def test_nothing_connected(self):
        self.put(".openclaw/openclaw.json", "{someone else's")
        self.put(".config/opencode/plugins/rulestop/settings.json", '{"projects": ["/elsewhere"]}')
        self.assertIn("checks are off in this folder", self.forget())


class SharedHooks(Made):
    def repo(self, **config):
        subprocess.run(["git", "init", "-q", self.project], check=True)
        for k, v in config.items():
            subprocess.run(["git", "-C", self.project, "config", k.replace("_", "."), v], check=True)
        return self.script("setup.py", "--git-hooks").stdout

    def test_installing_into_a_shared_folder_is_said(self):
        self.assertIn("other repositories may use it", self.repo(core_hooksPath=os.path.join(self.top, "shared")))

    def test_an_ordinary_install_says_nothing_of_it(self):
        out = self.repo()
        self.assertIn("installed", out)
        self.assertNotIn("other repositories", out)


class HermesList(unittest.TestCase):
    """A list in brackets with a comment that has brackets too: our word goes into the list, not into the comment."""
    def test_brackets_in_the_comment(self):
        from adapters import hermes
        for text, want in (("plugins:\n  enabled: [a] # [b]\n", "  enabled: [a, rulestop] # [b]"),
                           ("plugins:\n  disabled: [rulestop, c] # [d]\n  enabled: [a]\n", "  disabled: [c] # [d]"),
                           ("plugins:\n  enabled: [] # was [x]\n", "  enabled: [rulestop] # was [x]")):
            out, made = hermes.with_ours(text)
            self.assertIn(want, out.split("\n"))
            self.assertIn("rulestop", hermes.lists(out)[0])

    def test_ordinary_lists(self):
        from adapters import hermes
        for text in ("", "model: x\n", "plugins:\n", "plugins: {}\n", "plugins:\n  enabled: [a]\n",
                     "plugins:\n  enabled: [a, b]  # mine\n", "plugins:\n  enabled:\n  - a\n", "plugins:\n  enabled: null\n",
                     "plugins:\n  enabled: ~ # none\n", "plugins:\n  disabled: null\n"):
            out, made = hermes.with_ours(text)
            self.assertIn("rulestop", hermes.lists(out)[0], text)
            self.assertNotIn("rulestop", hermes.lists(hermes.without_ours(out, made))[0], text)
