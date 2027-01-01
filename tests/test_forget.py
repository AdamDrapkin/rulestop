"""--forget says where the replaced text went, and one line deletes it: only this project's folder of it."""
import os, re, shutil, subprocess, unittest

from test_claims import BASH
from test_after import After, CONF


class Forget(After):
    @unittest.skipIf(os.name == "nt", "the Windows line is PowerShell's")
    def test_one_line_deletes_this_projects_kept_text_and_nothing_else(self):
        self.get(CONF)
        self.ran("python3 t.py .rulestop/enforcement.json", "echo mine > " + CONF,
                 program=("t.py", "import sys\nopen(sys.argv[1], 'w')\n"))
        kept = os.path.join(self.env["RULESTOP_MEMORY"], "kept")
        os.makedirs(os.path.join(kept, "another"))
        with open(os.path.join(kept, "another", "theirs"), "w") as f:
            f.write("theirs\n")
        said = self.run_py("setup.py", "--forget").stdout
        line = re.search(r"(?m)^To delete it, run: (rm -r .+)$", said).group(1)
        mine = [n for n in os.listdir(kept) if n != "another"]
        self.assertEqual(len(mine), 1)
        self.assertIn(os.path.join(kept, mine[0]), line)
        r = subprocess.run([BASH, "-c", line], cwd=self.p, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.listdir(kept), ["another"])

    def replaced_text(self):
        self.get(CONF)
        self.ran("python3 t.py .rulestop/enforcement.json", "echo mine > " + CONF,
                 program=("t.py", "import sys\nopen(sys.argv[1], 'w')\n"))
        return self.env["RULESTOP_MEMORY"]

    @unittest.skipIf(os.name == "nt", "the Windows line is PowerShell's")
    def test_with_no_other_projects_text_the_line_leaves_no_kept_folder(self):
        memory = self.replaced_text()
        said = self.run_py("setup.py", "--forget").stdout
        line = re.search(r"(?m)^To delete it, run: (rm -r .+)$", said).group(1)
        subprocess.run([BASH, "-c", line], cwd=self.p, check=True, capture_output=True)
        self.assertFalse(os.path.exists(os.path.join(memory, "kept")))

    @unittest.skipIf(os.name == "nt", "the Windows line is PowerShell's")
    def test_a_line_printed_earlier_leaves_the_text_of_a_project_forgotten_later(self):
        def forgotten():
            memory = self.replaced_text()
            said = self.run_py("setup.py", "--forget").stdout
            return memory, re.search(r"(?m)^To delete it, run: (rm -r .+)$", said).group(1)
        first_p = os.path.join(os.path.dirname(self.p), "fresh")
        shutil.copytree(self.p, first_p)
        memory, first = forgotten()
        kept = os.path.join(memory, "kept")
        [one] = os.listdir(kept)
        self.p = os.path.join(os.path.dirname(self.p), "second")
        shutil.copytree(first_p, self.p)          # as it stood when it was set up
        shutil.rmtree(os.path.join(self.p, ".rulestop", "state"))     # a project of its own has an id of its own
        self.env["CLAUDE_PROJECT_DIR"] = self.p
        forgotten()
        [two] = [n for n in os.listdir(kept) if n != one]
        theirs = sorted(os.listdir(os.path.join(kept, two)))
        subprocess.run([BASH, "-c", first], cwd=self.p, capture_output=True)
        self.assertEqual(os.listdir(kept), [two])
        self.assertEqual(sorted(os.listdir(os.path.join(kept, two))), theirs)

    def test_the_prompt_keeping_switch_goes_with_the_project(self):
        memory = self.env["RULESTOP_MEMORY"]
        self.run_py("setup.py", "--test-command", "npm test")
        [name] = [n[:-5] for n in os.listdir(memory) if n.endswith(".json")]
        os.makedirs(os.path.join(memory, "words"))
        with open(os.path.join(memory, "words", name), "w") as f:
            f.write('{"days": 7, "kb": 100}')
        self.run_py("setup.py", "--forget")
        self.assertFalse(os.path.exists(os.path.join(memory, "words")))

    def test_nothing_kept_no_line(self):
        self.assertNotIn("To delete it", self.run_py("setup.py", "--forget").stdout)


if __name__ == "__main__":
    unittest.main()
