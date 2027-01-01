"""Keeping old files: writing over a kept file counts as taking it. Every command here is test data
handed to the check as text; nothing is fetched, unpacked or switched."""
import importlib.util, os, sys, tarfile, time, unittest, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class Kept(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        os.makedirs(os.path.join(self.p, "old"))
        os.makedirs(os.path.join(self.p, "src"))
        for name, text in (("old/keep.txt", "kept\n"), ("new.txt", "new\n"), ("same.txt", "kept\n"),
                           ("src/keep.txt", "other\n"), ("src/m.py", "x\n")):
            self.put(name, text)
        for args in (("--pack", "safety"), ("--archive-first", "old")):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tarfile.open(os.path.join(self.p, "a.tar"), "w") as t:
            t.add(os.path.join(self.p, "new.txt"), "old/keep.txt")
        with zipfile.ZipFile(os.path.join(self.p, "a.zip"), "w") as z:
            z.writestr("old/keep.txt", "zipped\n")
        self.sh("git add -A && git commit -qm two && git branch plain && git switch -qc other"
                " && echo changed > old/keep.txt && git commit -qam three && git switch -q -"
                " && git switch -q plain && echo y > src/m.py && git commit -qam four && git switch -q -")

    def stopped(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "safety/archive-first")

    def passes(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_writing_over_a_kept_file_is_stopped(self):
        self.stopped(["cp new.txt old/keep.txt", "cp -f new.txt old/keep.txt", "cp -r src/. old", "cp -t old src/keep.txt",
                      "curl -o old/keep.txt https://example.invalid/x", "curl -sSLo old/keep.txt https://example.invalid/x",
                      "wget -O old/keep.txt https://example.invalid/x", "tar -xf a.tar", "unzip -o a.zip"])

    def test_git_putting_other_content_over_a_kept_file_is_stopped(self):
        self.stopped(["git switch -f other", "git checkout --force other", "git switch --discard-changes other", "git reset --hard other", "git reset --keep other",
                      "git checkout other -- old/keep.txt", "git checkout other old/keep.txt", "git checkout other -- .", "git restore --source other old/keep.txt",
                      "git restore -s other .", "git switch -C x other", "git checkout -B x other", "git -C src switch -m other"])

    def test_sort_writing_its_output_onto_a_kept_file_is_stopped(self):
        self.stopped(["sort -o old/keep.txt new.txt", "sort -oold/keep.txt new.txt", "sort --output=old/keep.txt new.txt",
                      "sort --output old/keep.txt new.txt", "sort -o old/keep.txt old/keep.txt", "sort -uo old/keep.txt new.txt",
                      "cat new.txt | sort -o old/keep.txt", "sudo sort -o old/keep.txt new.txt", "cd old && sort -o keep.txt keep.txt"])

    def test_tee_over_a_kept_file_is_stopped(self):
        self.stopped(["tee old/keep.txt", "echo x | tee old/keep.txt", "echo x | sudo tee old/keep.txt",
                      "tee -i old/keep.txt < new.txt", "echo x | tee out.log old/keep.txt", "echo x | tee -- old/keep.txt",
                      "echo x | tee old/keep.txt > /dev/null", "cd old && echo x | tee keep.txt"])

    def test_sed_in_place_only_deleting_lines_of_a_kept_file_is_stopped(self):
        self.stopped(["sed -i '/kept/d' old/keep.txt", "sed -i 1d old/keep.txt", "sed -i '1,5d' old/keep.txt",
                      "sed -i '$d' old/keep.txt", "sed -i d old/keep.txt", "sed -i '/a/,/b/d' old/keep.txt",
                      "sed -i '/kept/!d' old/keep.txt", "sed -i '1d;/x/d' old/keep.txt", "sed -i -e 1d -e '/x/d' old/keep.txt",
                      "sed -E -i '/k|x/d' old/keep.txt", "sed --in-place '/kept/d' old/keep.txt", "sed -i '' '/kept/d' old/keep.txt",
                      "sed --expression=1d -i old/keep.txt", "sudo sed -i 1d new.txt old/keep.txt", "cd old && sed -i 1d keep.txt"])

    def test_ordinary_sorting_teeing_and_editing_pass(self):
        self.put("old/empty.txt", "")
        self.passes(["sort old/keep.txt", "sort -o sorted.txt old/keep.txt", "sort old/keep.txt -o out.txt",
                     "sort -o old/another.txt new.txt", "sort -o old/empty.txt new.txt", "sort --output=build.txt new.txt",
                     "sort -t o old/keep.txt", "sort -k1 old/keep.txt > sorted.txt", "sort -o new.txt new.txt",
                     "echo x | tee -a old/keep.txt", "echo x | tee -ai old/keep.txt", "echo x | tee --append old/keep.txt",
                     "echo x | tee out.log", "echo x | tee old/another.txt", "echo x | tee old/empty.txt",
                     "echo x | tee /dev/null", "cat old/keep.txt | tee copy.txt", "echo x | sudo tee -a old/keep.txt",
                     "sed 1d old/keep.txt", "sed -n '/kept/p' old/keep.txt", "sed '/kept/d' old/keep.txt > out.txt",
                     "sed -i 1d new.txt", "sed -i '/x/d' src/m.py", "sed -i 's/kept/held/' old/keep.txt",
                     "sed -i 's/d/e/g' old/keep.txt", "sed -i '/kept/s/a/b/' old/keep.txt", "sed -i '1a added' old/keep.txt",
                     "sed -i '1i /x/d' old/keep.txt", "sed -i.bak 1d old/keep.txt", "sed --in-place=.bak 1d old/keep.txt",
                     "sed -i -e 's/a/b/' -e 's/c/d/' old/keep.txt", "sed -i -f edit.sed old/keep.txt", "sed -i 1d old/empty.txt"])

    def test_ordinary_lines_pass(self):
        self.passes(["cp old/keep.txt backup.txt", "cp new.txt old/another.txt", "cp same.txt old/keep.txt",
                     "cp -n new.txt old/keep.txt", "cp new.txt note.txt", "cp -r src/. build",
                     "curl -o page.html https://example.invalid", "curl -sS https://example.invalid", "wget -O page.html https://example.invalid",
                     "wget https://example.invalid/a.tar", "tar -tf a.tar", "tar -xf a.tar -C out", "unzip -l a.zip", "unzip a.zip",
                     "unzip -o a.zip -d out", "git switch plain", "git checkout plain", "git switch -c new1",
                     "git checkout -b new2", "git switch -c new3 plain", "git reset HEAD", "git reset --soft HEAD~1",
                     "git reset --hard", "git checkout -- src", "git restore --staged old/keep.txt",
                     "git restore --source plain src/m.py", "git checkout other -- src/m.py", "git status", "git diff other",
                     "git log other -- old/keep.txt", "git show other:old/keep.txt", "git checkout main"])

    def test_a_plain_switch_to_committed_files_passes(self):
        self.passes(["git switch other", "git checkout other", "git switch -c x other", "git checkout -b y other",
                     "git switch -q other", "git -C src switch other", "git checkout --detach other",
                     "git switch --detach other", "git switch -c z plain && git switch other"])

    def test_a_switch_that_writes_over_a_kept_file_git_does_not_hold_is_stopped(self):
        self.sh("git switch -qc adds && echo from-git > old/local.txt && git add -f old/local.txt"
                " && git commit -qm five && git switch -q - && echo old/local.txt >> .git/info/exclude")
        self.put("old/local.txt", "mine only\n")
        self.stopped(["git switch adds", "git checkout adds", "git switch -c w adds", "git checkout -b v adds"])
        self.passes(["git switch plain", "git switch other"])

    def test_a_long_sed_script_is_judged_at_once(self):
        # three runs of spaces side by side once took time by the cube of the length
        # by its own path: other packs have a checks.py too
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.append(os.path.join(here, "..", "..", "scripts"))
        spec = importlib.util.spec_from_file_location("safety_checks_timed", os.path.join(here, "checks.py"))
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)
        start = time.time()
        for script in (" " * 2000 + "x", "1" + " " * 2000 + "x", "1,2" + " " * 2000 + "x", "1d;" + " " * 2000 + "x"):
            self.assertEqual(checks.cut_by_sed(["-i", script, "old/keep.txt"]), [])
        self.assertLess(time.time() - start, 1)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
