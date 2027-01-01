"""A fence that forbids the temp folder: the fault is repeated with stand-ins. No real tool, no model.
OpenClaw needs a folder in TMPDIR or /tmp to load any plugin, so ours either loads or connect and the doctor say the
checks are off. Hermes' and OpenCode's plugins are loaded with a temp folder that is not there."""
import json, os, subprocess, sys, unittest

from test_claims import S
import test_openclaw, test_hermes, test_opencode

# stands where OpenClaw stands: it makes its helper's folder first, as 2026.12.18 does, and says what it did when it
# could not: "json" answers with a plugin in error, "dies" ends with the command's own words and no answer
LOADER = r'''
import json, os, sys, tempfile
if sys.argv[1:] != ["plugins", "inspect", "rulestop", "--runtime", "--json"]:
    sys.exit(2)
folder = os.path.join(os.environ.get("TMPDIR") or "/tmp", "oc-br-standin%d" % os.getpid())
try:
    os.mkdir(folder)
except OSError as e:
    why = "SpawnBrokerError: Spawn broker failed before readiness: %s: %s, mkdir '%s'" % (
        type(e).__name__, e.strerror, folder)
    if STYLE == "json":
        print(json.dumps({"plugin": {"id": "rulestop", "status": "error", "error": why}}, indent=2))
        sys.exit(0)
    sys.stderr.write("[plugins] rulestop failed during load from index.js: %s\n" % why)
    sys.stderr.write("[openclaw] The CLI command failed.\n")
    sys.exit(1)
os.rmdir(folder)
print(json.dumps({"plugin": {"id": "rulestop", "status": "loaded"}, "typedHooks": [{"name": "before_tool_call"}]},
                 indent=2))
'''

# a place where no temp folder can be made at all, as under a fence that lets nothing be written
NO_TEMP = ("import sys, tempfile; sys.path.insert(0, %r)\n"
           "def no(*a, **k): raise FileNotFoundError(2, 'No usable temporary directory found')\n"
           "tempfile.TemporaryDirectory = no\n" % S)


class OpenClawFence(test_openclaw.Claw):
    doctor, openclaw_lines = test_openclaw.Connect.doctor, test_openclaw.Connect.openclaw_lines

    def stand_in(self, style):
        self.openclaw_says("loaded")                                      # lays the program on PATH
        self.put(os.path.join(self.bin, "stand_in.py"), "STYLE = %r\n%s" % (style, LOADER))

    def fence(self, there):
        folder = os.path.join(self.top, "tmp-open" if there else "not-there")
        if there:
            os.makedirs(folder, exist_ok=True)
        self.env["TMPDIR"] = folder

    def test_with_a_temp_folder_it_loads_and_without_one_both_say_the_checks_are_off(self):
        for style in ("json", "dies"):
            with self.subTest(style):
                self.stand_in(style)
                self.fence(True)
                r = self.connect("openclaw")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("loads the plugin", r.stdout)
                self.fence(False)
                r = self.connect("openclaw")
                for said in (r.stdout, self.doctor()):
                    self.assertIn("did not load the plugin", said)
                    self.assertIn("unchecked", said)
                    self.assertIn("/tmp", said)
                    self.assertIn("openclaw plugins inspect rulestop --runtime", said)
                self.assertIn("checks are off here", self.doctor())

    def test_a_long_plugin_path_does_not_cut_the_error_off_the_line(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        self.put(os.path.join(self.bin, "stand_in.py"),
                 "import sys\nsys.stderr.write('[plugins] rulestop failed during load from /' + 'x' * 320 + "
                 "'/index.js: SpawnBrokerError: Spawn broker failed before readiness: EPERM, mkdir /tmp/oc-br-0a')\n"
                 "sys.exit(1)\n")
        said = self.doctor()
        self.assertIn("SpawnBrokerError", said)
        self.assertIn("/tmp", said)

    def test_a_command_that_fails_for_another_reason_stays_not_known(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        self.put(os.path.join(self.bin, "stand_in.py"),
                 "import sys\nsys.stderr.write('[openclaw] The CLI command failed.\\n')\nsys.exit(1)\n")
        said = self.doctor()
        self.assertIn("not known", said)
        self.assertNotIn("did not load", said)

    def test_when_no_temp_folder_can_be_made_at_all_the_try_says_not_loaded(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        r = subprocess.run([sys.executable, "-B", "-c", NO_TEMP + "from adapters import openclaw\n"
                            "print(openclaw.said_loaded())"], cwd=self.p, env=self.env, capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("did not load the plugin", r.stdout)
        self.assertIn("no temporary folder", r.stdout)

    def test_the_doctor_still_reaches_its_openclaw_line_with_no_temp_folder(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        r = subprocess.run([sys.executable, "-B", "-c", NO_TEMP + "import doctor\nsys.exit(doctor.main([]))"],
                           cwd=self.p, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no temporary folder", r.stdout)
        self.assertIn("Other tool: openclaw", r.stdout)


class HermesFence(test_hermes.Hermes):
    def test_the_plugin_loads_and_refuses_with_a_temp_folder_that_is_not_there(self):
        self.env["TMPDIR"] = self.env["TMP"] = self.env["TEMP"] = os.path.join(self.top, "not-there")
        said = self.before("terminal", {"command": "git push origin main"})["said"]
        self.assertEqual(said["action"], "block")
        self.assertNotIn("could not run", said["message"])
        self.assertIsNone(self.before("terminal", {"command": "ls"})["said"])


@unittest.skipUnless(test_opencode.NODE, "no node")
class OpenCodeFence(test_opencode.World):
    hook = test_opencode.Plugin.hook

    def test_the_plugin_loads_and_holds_with_a_temp_folder_that_is_not_there(self):
        keep = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(keep)))
        os.environ["TMPDIR"] = os.environ["TMP"] = os.environ["TEMP"] = os.path.join(self.run_dir, "not-there")
        self.assertEqual(self.hook("print('{\"allow\": true}')"), "passed")
        self.assertEqual(self.hook("print('{\"block\": true, \"reason\": \"WHY\"}')"), "WHY")


if __name__ == "__main__":
    unittest.main()
