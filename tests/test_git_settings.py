"""A check asks git about folders it was only told the name of: nothing those folders' git settings name may run."""
import json, os, shutil, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASK = ("import sys, json; sys.path.insert(0, sys.argv[1]); import lib\n"
       "p = lib.git(sys.argv[2], *sys.argv[3:])\n"
       "print(json.dumps([p.returncode, p.stdout, lib.SAID, lib.NOT_ASKED]))")


@unittest.skipIf(os.name == "nt" or not shutil.which("git"), "needs git and a shell script")
class GitSettings(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("RULESTOP", "CLAUDE", "GIT_"))}
        self.env.update(HOME=home, XDG_CONFIG_HOME=home, GIT_CONFIG_NOSYSTEM="1",
                        RULESTOP_MEMORY=os.path.join(self.tmp, "mem"))
        self.ran = os.path.join(self.tmp, "ran")
        self.script = os.path.join(self.tmp, "x.sh")
        with open(self.script, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\ncat \"$@\" 2>/dev/null\n" % self.ran)
        os.chmod(self.script, 0o700)
        self.repo = self.make("repo")

    def git(self, folder, *args):
        return subprocess.run(["git", "-C", folder, "-c", "user.name=a", "-c", "user.email=a@b"] + list(args),
                              env=self.env, check=True, capture_output=True, text=True).stdout

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def make(self, name):
        folder = os.path.join(self.tmp, name)
        os.makedirs(folder)
        self.git(folder, "init", "-q", "-b", "main")
        self.write(os.path.join(folder, "a"), "a\n")
        self.git(folder, "add", "a")
        self.git(folder, "commit", "-qm", "i")
        return folder

    def touched(self, folder=None):
        later = time.time() + 30
        os.utime(os.path.join(folder or self.repo, "a"), (later, later))

    def ask(self, *args, folder=None):
        p = subprocess.run([sys.executable, "-B", "-c", ASK, os.path.join(ROOT, "scripts"), folder or self.repo, *args],
                           env=self.env, capture_output=True, text=True, timeout=30, check=True)
        return json.loads(p.stdout)

    def refused(self, *args):
        code, out, said, not_asked = self.ask(*args)
        self.assertFalse(os.path.exists(self.ran), "a program named in the folder's settings ran")
        self.assertEqual(code, not_asked)
        self.assertIn("not known", " ".join(said))

    def answered(self, *args, folder=None):
        code, out, said, not_asked = self.ask(*args, folder=folder)
        self.assertFalse(os.path.exists(self.ran), "a program named in the folder's settings ran")
        self.assertEqual((code, said), (0, []))
        return out

    # ----- hostile folders
    def test_fsmonitor_is_switched_off(self):
        self.git(self.repo, "config", "core.fsmonitor", self.script)
        self.answered("status", "--porcelain")

    def test_a_hook_is_not_run(self):
        hook = os.path.join(self.repo, ".git", "hooks", "post-index-change")
        shutil.copy(self.script, hook)
        self.touched()
        self.answered("status", "--porcelain")

    def test_filters(self):
        self.write(os.path.join(self.repo, ".gitattributes"), "a filter=z\n")
        for key in ("filter.z.clean", "filter.z.process", "filter.z.smudge"):
            self.git(self.repo, "config", key, self.script)
            self.touched()
            self.refused("status", "--porcelain")
            self.refused("diff", "--quiet", "HEAD", "--", "a")
            self.refused("ls-files", "-m")
            self.git(self.repo, "config", "--unset", key)

    def test_external_diff_textconv_and_merge_driver(self):
        self.write(os.path.join(self.repo, ".gitattributes"), "a diff=z\n")
        for key in ("diff.external", "diff.z.command", "diff.z.textconv", "merge.z.driver"):
            self.git(self.repo, "config", key, self.script)
            self.write(os.path.join(self.repo, "a"), "changed\n")
            self.refused("diff")
            self.git(self.repo, "config", "--unset", key)

    def test_an_include_that_brings_a_filter_in(self):
        self.write(os.path.join(self.repo, "more"), '[filter "z"]\n\tclean = %s\n' % self.script)
        self.git(self.repo, "config", "include.path", "../more")
        self.write(os.path.join(self.repo, ".gitattributes"), "a filter=z\n")
        self.touched()
        self.refused("status", "--porcelain")

    def test_a_submodule_s_own_settings(self):
        inner = self.make("repo/inner")
        self.git(self.repo, "add", "inner")
        self.git(self.repo, "commit", "-qm", "s")
        self.git(inner, "config", "filter.z.clean", self.script)
        self.write(os.path.join(inner, ".gitattributes"), "a filter=z\n")
        self.touched(inner)
        self.refused("status", "--porcelain")

    def test_a_submodule_whose_name_holds_a_carriage_return(self):
        for name in ("m\r", "m\r\nx"):
            repo = self.make("cr%d" % len(name))
            inner = self.make("cr%d/%s" % (len(name), name))
            self.git(repo, "add", name)
            self.git(repo, "commit", "-qm", "s")
            self.git(inner, "config", "filter.z.clean", self.script)
            self.write(os.path.join(inner, ".gitattributes"), "a filter=z\n")
            self.touched(inner)
            code, out, said, not_asked = self.ask("status", "--porcelain", folder=repo)
            self.assertFalse(os.path.exists(self.ran), "a program named in the folder's settings ran")
            self.assertEqual(code, not_asked)

    def test_a_work_tree_set_elsewhere_with_a_decoy_in_it(self):
        work = os.path.join(self.repo, "w")
        inner = self.make("repo/w/m")
        self.git(self.repo, "config", "core.worktree", work)
        self.git(self.repo, "update-index", "--add", "--cacheinfo",
                 "160000,%s,m" % self.git(inner, "rev-parse", "HEAD").strip())
        self.git(inner, "config", "filter.x.clean", self.script)
        self.write(os.path.join(inner, ".git", "info", "attributes"), "* filter=x\n")
        subprocess.run(["git", "init", "-q", work], env=self.env, check=True)
        self.write(os.path.join(inner, "a"), "b\n")
        self.touched(inner)
        self.refused("status", "--porcelain")

    # ----- a repository's own git-lfs filter: not asked, and said
    def lfs(self):
        top = self.make("l")
        self.write(os.path.join(top, ".rulestop", "enforcement.json"), '{"test_command": "true"}')
        self.git(top, "add", ".rulestop")
        self.git(top, "commit", "-qm", "s")
        self.git(top, "switch", "-qc", "work")
        for key in ("clean", "smudge"):
            self.git(top, "config", "filter.lfs." + key, self.script)
        return top

    def py(self, top, code):
        p = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import lib, merge\n" + code,
                            os.path.join(ROOT, "scripts")], cwd=top, capture_output=True, text=True, timeout=30,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=top))
        self.assertFalse(os.path.exists(self.ran))
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_a_test_run_says_what_is_not_known(self):
        out = self.py(self.lfs(), "print(merge.run_tests('.'))")
        self.assertIn("(None, ", out)
        self.assertIn("not known", out)

    def test_a_settings_file_edited_by_hand_is_not_taken_as_pulled(self):
        top = self.lfs()
        ask = "print(lib.as_committed('enforcement.json'))"
        self.assertEqual(self.py(top, ask), "True\n")
        self.write(os.path.join(top, ".rulestop", "enforcement.json"), '{"test_command": "false"}')
        self.assertEqual(self.py(top, ask), "False\n")
        self.write(os.path.join(top, ".gitattributes"), "*.json filter=lfs\n")
        self.assertEqual(self.py(top, ask), "True\n")                  # a filter on the file itself: not known

    # ----- ordinary repositories
    def test_clean_repository(self):
        self.assertEqual(self.answered("status", "--porcelain"), "")

    def test_changed_file(self):
        self.write(os.path.join(self.repo, "a"), "b\n")
        self.assertIn("M a", self.answered("status", "--porcelain"))

    def test_untracked_file(self):
        self.write(os.path.join(self.repo, "n"), "n\n")
        self.assertIn("?? n", self.answered("status", "--porcelain"))

    def test_staged_diff(self):
        self.write(os.path.join(self.repo, "a"), "b\n")
        self.git(self.repo, "add", "a")
        self.assertIn("+b", self.answered("diff", "--cached"))

    def test_the_person_s_global_git_lfs_settings_keep_working(self):
        for key, value in (("clean", "git-lfs clean -- %f"), ("smudge", "git-lfs smudge -- %f"),
                           ("process", "git-lfs filter-process")):
            self.git(self.repo, "config", "--global", "filter.lfs." + key, value)
        self.write(os.path.join(self.repo, "a"), "b\n")
        self.assertIn("M a", self.answered("status", "--porcelain"))

    def test_the_person_s_global_filter_still_runs(self):
        self.git(self.repo, "config", "--global", "filter.z.clean", self.script)
        self.write(os.path.join(self.repo, ".gitattributes"), "a filter=z\n")
        self.touched()
        code, _, said, _ = self.ask("status", "--porcelain")
        self.assertEqual((code, said), (0, []))
        self.assertTrue(os.path.exists(self.ran))

    def test_a_husky_style_hooks_path(self):
        self.git(self.repo, "config", "core.hooksPath", ".husky")
        self.assertEqual(self.answered("status", "--porcelain"), "")

    def test_branches_and_history(self):
        self.assertEqual(self.answered("symbolic-ref", "--short", "HEAD"), "main\n")
        self.assertTrue(self.answered("rev-parse", "HEAD"))

    def test_a_worktree(self):
        other = os.path.join(self.tmp, "other")
        self.git(self.repo, "worktree", "add", "-q", other)
        self.assertEqual(self.answered("status", "--porcelain", folder=other), "")

    def test_a_plain_submodule(self):
        self.make("repo/inner")
        self.git(self.repo, "add", "inner")
        self.git(self.repo, "commit", "-qm", "s")
        self.assertEqual(self.answered("status", "--porcelain"), "")

    def test_a_folder_below_the_top_and_one_with_no_repository(self):
        self.write(os.path.join(self.repo, "d", "f"), "f\n")
        self.assertIn("d/", self.answered("status", "--porcelain", folder=os.path.join(self.repo, "d")))
        self.assertNotEqual(self.ask("status", "--porcelain", folder=self.tmp)[0], 0)
        self.assertEqual(self.ask("status", folder=self.tmp)[2], [])

    def test_the_safety_check_does_not_call_unknown_work_safe(self):
        top = self.make("p")
        self.write(os.path.join(top, ".rulestop", "enforcement.json"), '{"default": "block"}')
        self.write(os.path.join(top, ".rulestop", "packs.json"), '{"safety": {"on": true, "mode": "block"}}')
        self.git(top, "config", "filter.z.clean", self.script)
        self.write(os.path.join(top, ".gitattributes"), "a filter=z\n")
        self.touched(top)
        said = json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "tool_name": "Bash",
                           "tool_input": {"command": "git reset --hard"}, "cwd": top})
        p = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "backstop.py")], input=said,
                           capture_output=True, text=True, cwd=top, timeout=20,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=top))
        self.assertFalse(os.path.exists(self.ran))
        self.assertIn('"deny"', p.stdout)
        self.assertIn("not known", p.stdout)


if __name__ == "__main__":
    unittest.main()
