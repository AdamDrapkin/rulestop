"""A "cd" into a folder that is not there leaves the shell where it was, and what follows ";" or a line end runs
there. The commands are only asked of the check; nothing here is run."""
import unittest

from test_claims import Base


class Gone(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("mkdir -p sub/x && echo 1 > a && git add a && git commit -qm a && echo 2 > a")

    def stopped(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))

    def passes(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.bash(cmd))

    def test_the_old_folder_is_judged_too(self):
        self.stopped("cd nowhere; rm -rf ../old", "cd nowhere\nrm -rf ../old", "cd sub/nowhere; rm -rf ../../y",
                     "cd %s; rm -rf ../old" % ("z" * 300), "cd %s/nowhere; rm -rf ../old" % self.p,
                     "cd nowhere; git reset --hard", "cd nowhere\ngit checkout -- .", "pushd nowhere; git reset --hard",
                     "cd nowhere; cd deeper; git reset --hard", "(cd nowhere; git reset --hard)",
                     "cd nowhere || true; rm -rf ../old", "cd nowhere && ls; rm -rf ../old",
                     "set -e; set +e; cd nowhere; rm -rf ../old", "set -e; cd nowhere || true; rm -rf ../old",
                     "mkdir other; cd nowhere; rm -rf ../old", "cd nowhere; cd ..; rm -rf old")

    def test_also_in_a_line_inside_the_line(self):
        self.put("r.sh", "cd nowhere\nrm -rf ../old\n")
        self.put("s.sh", "rm -rf ../old\n")
        self.stopped("sh r.sh", "sh -c 'cd nowhere; rm -rf ../old'", "cd nowhere; sh -c 'ls'; rm -rf ../old",
                     "cd nowhere; bash -c 'rm -rf ../old'", "cd nowhere; echo $(rm -rf ../old)", "cd nowhere; sh s.sh")

    def test_the_old_folder_is_kept_for_the_way_back(self):
        self.stopped("cd nowhere; cd sub; cd -; rm -rf ../old", "cd nowhere; pushd sub; popd; rm -rf ../old",
                     "cd sub; cd nowhere; cd -; rm -rf ../old", "pushd sub; pushd nowhere; popd; rm -rf ../old",
                     "cd nowhere; pushd sub; pushd x; popd; popd; rm -rf ../old",
                     "cd nowhere; cd sub; cd -; git reset --hard", "cd nowhere; pushd sub; popd; git reset --hard")
        self.passes("cd nowhere; cd sub; cd -; rm -rf dist", "cd nowhere; pushd sub; popd; rm -rf dist",
                    "cd sub; cd x; cd -; rm -rf ../sub/x", "pushd sub; pushd x; popd; rm -rf x")

    def test_the_rest_does_not_run_when_the_cd_fails(self):
        self.passes("cd nowhere && rm -rf ../src", "cd nowhere && git reset --hard",
                    "cd nowhere || exit; rm -rf ../src", "cd nowhere || exit 1\ngit reset --hard",
                    "cd nowhere || { echo no; exit 1; }; rm -rf ../src", "set -e\ncd nowhere\nrm -rf ../src")

    def test_set_e_does_not_leave_everywhere(self):
        self.stopped("set -e; cd nowhere && ls; rm -rf ../old", "set -e; ! cd nowhere; rm -rf ../old",
                     "set -e; if cd nowhere; then ls; fi; rm -rf ../old", "set -e; while cd nowhere; do ls; done; rm -rf ../old",
                     "(set -e); cd nowhere; rm -rf ../old", "set -e | cat; cd nowhere; rm -rf ../old",
                     "set -- -e; cd nowhere; rm -rf ../old")
        self.passes("set -e; cd nowhere; rm -rf ../src", "set -o pipefail -e; cd nowhere; rm -rf ../src",
                    "set -e; if true; then cd nowhere; fi; rm -rf ../src", "(set -e; cd nowhere; rm -rf ../src)")

    def test_a_folder_removed_or_moved_earlier_is_not_there(self):
        self.stopped("mkdir d; rm -rf d; cd d; rm -rf ../old", "rm -rf sub; cd sub; rm -rf ../old",
                     "mv sub s2; cd sub; rm -rf ../old", "mkdir d && rmdir d; cd d/e; rm -rf ../old",
                     "git mv sub s2; cd sub; rm -rf ../old")
        self.passes("rm -rf sub; mkdir sub; cd sub; rm -rf ../sub/x", "rm -rf sub && mkdir -p sub/x && cd sub; rm -rf *",
                    "mv sub s2; cd s2; rm -rf *", "rm -rf sub; npm run build; cd sub; rm -rf ../sub/x",
                    "rm -rf sub/*; cd sub; rm -rf ../sub/x", "rm -rf sub; cd sub && rm -rf ../src")

    def test_stage_is_add(self):
        self.put("k.txt", "key = ghp_" + "aB3dE5fG7h" * 3 + "aB3dE5\n")
        self.stopped("git add k.txt; git commit -qm k", "git stage k.txt; git commit -qm k")
        self.passes("git stage a; git commit -qm a")

    def test_eval_after_such_a_cd(self):
        self.stopped("cd nowhere; eval 'rm -rf ../old'", "cd nowhere; eval 'git checkout -- .'")
        self.passes("cd nowhere; eval 'ls'; rm -rf dist", "cd sub; eval 'rm -rf x'")

    def test_everyday_lines(self):
        self.passes("mkdir -p x && cd x && rm -rf ../x", "mkdir x; cd x; rm -rf *", "mkdir -p {m,n}; cd m; rm -rf *",
                    "git clone https://example.invalid/r.git && cd r && rm -rf build",
                    "git clone https://example.invalid/r.git; cd r; rm -rf node_modules",
                    "git worktree add ../wt -b q; cd sub; rm -rf ../x", "cd build; make", 'cd "$DIR"; ls',
                    "cd nowhere; ls ..", "cd sub; rm -rf ../sub/x", "T=$(mktemp -d); cd $T; rm -rf *")

    def test_a_word_that_only_reads_makes_no_folder(self):
        self.stopped(*("%s; cd x; rm -rf ../old" % read for read in (
            "find x", "git log x", "git status x", "git add x", "git -C . diff x", "python3 x", "pytest x",
            "sed -n 1p x", "file x", "sort x", "diff x a", "awk 1 x", "tar -tf x.tgz x", "unzip -l x.zip x")))
        self.stopped("tar -tf a.tgz; cd nowhere; rm -rf ../old", "unzip -l a.zip; cd nowhere; rm -rf ../old")
        self.passes(*("%s; cd x; rm -rf ../x" % make for make in (
            "python3 -m venv x", "python3 gen.py x", "./gen.sh x", "bash gen.sh x", "npx create-thing x",
            "git worktree add x", "find . -name a -exec mkdir x ';'", "cp -R sub x")))
        self.passes("mkdir u; tar xzf a.tgz -C u; cd u/a-1; rm -rf *", "unzip -q a.zip -d u; cd u/w; rm -rf *")


if __name__ == "__main__":
    unittest.main()
