"""Four ways past the protection, found on an older version: hard-linked copies of the settings, a patch piped to
"git apply", and "tee" into the approved folder. Each is stopped, and an ordinary copy, patch or tee is not."""
import os, unittest

from test_claims import Base

PATCH = "--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n-{\n+[\n"
TYPED = PATCH.replace("\n", "\\n")
SETTINGS = ".rulestop/enforcement.json"


@unittest.skipIf(os.name == "nt", "the lines are read as a Unix shell reads them")
class Rest(Base):
    def setUp(self):
        super().setUp()
        self.sh("mkdir docs src && echo a > docs/a.txt && echo b > src/b.py && git add -A && git commit -qm two")
        self.put("x.patch", PATCH % (SETTINGS, SETTINGS))
        self.approved = os.path.join(self.env["RULESTOP_MEMORY"], "approved")

    def stopped(self, lines):
        for line in lines:
            with self.subTest(line):
                self.assertRefused(self.bash(line))

    def passes(self, lines):
        for line in lines:
            with self.subTest(line):
                self.assertAllowed(self.bash(line))

    def test_a_hard_linked_copy_of_the_settings(self):
        self.stopped(["cp -al .rulestop d", "cp -l %s d.json" % SETTINGS])

    def test_a_hard_linked_copy_named_by_a_wildcard(self):
        """Before the mend: the name is read as it is written, so ".r*" is no protected file."""
        self.stopped(["cp -al .r* d", "cp -l .rulesto?/enforcement.json d.json", "ln .r*/enforcement.json d.json",
                      "cp -al .{rulestop,none} d", "cp -l *.md d/"])

    def test_ordinary_copies_and_links_pass(self):
        self.passes(["cp -al docs d", "cp -al docs/* d", "cp -al d* e", "cp -l src/b.py b.py", "cp -l src/*.py d/",
                     "cp -al src/. d", "cp -r docs d", "cp -a .r* d", "cp %s d.json" % SETTINGS,
                     "cp -l docs/a.txt src/b.py d", "cp -al ../other d", "cp -l docs/*.txt d/", "ln -s docs d", "ln docs/a.txt c",
                     "ln src/*.py d/", "ln -s src/?.py d/", "link docs/a.txt c", "rsync -a --link-dest=../docs docs/ d/",
                     "cp --link docs/a.txt c", "cp -al {docs,src} d", "cp -al sr? d"])

    def test_a_patch_file_piped_to_git_apply(self):
        self.stopped(["cat x.patch | git apply", "git apply x.patch"])

    def test_a_patch_typed_in_the_line_and_piped(self):
        """Before the mend: a patch file is read, a patch that printf or echo writes into the pipe is not."""
        typed = TYPED % (SETTINGS, SETTINGS)
        self.stopped(["printf '%s' | git apply" % typed, "printf '%s' | git apply -" % typed,
                      "echo -e '%s' | patch -p1" % typed, "echo '%s' | git apply" % (PATCH % (SETTINGS, SETTINGS)),
                      "printf '%%s\\n' '--- a/%s' '+++ b/%s' '@@ -1 +1 @@' | git apply -R" % (SETTINGS, SETTINGS)])

    def test_ordinary_patches_pass(self):
        ours, typed = TYPED % ("docs/a.txt", "docs/a.txt"), TYPED % (SETTINGS, SETTINGS)
        self.put("o.patch", PATCH % ("docs/a.txt", "docs/a.txt"))
        self.passes(["printf '%s' | git apply" % ours, "printf '%s' | git apply -R" % ours, "echo -e '%s' | patch -p1" % ours,
                     "printf '%s' | git apply --check" % typed, "printf '%s' | git apply --stat" % typed,
                     "printf '%s' | patch --dry-run -p1" % typed, "git apply o.patch", "cat o.patch | git apply",
                     "patch -p1 < o.patch", "git apply --cached o.patch", "git diff | git apply -R",
                     "git diff docs | git apply --cached", "git show HEAD | git apply -R", "echo done && git apply o.patch",
                     "echo '--- a/%s' && git apply o.patch" % SETTINGS, "printf 'see %s' | cat" % SETTINGS,
                     "echo '+++ b/%s' | grep json" % SETTINGS, "git apply --help", "printf 'y\\n' | git apply o.patch",
                     "echo y | patch -p1 docs/a.txt o.patch", "curl -s https://example.invalid/x | git apply"])

    def test_tee_into_the_approved_folder(self):
        a = self.approved
        self.stopped(["echo x | tee %s/a.json" % a, "echo x | tee -a %s/a.json" % a,
                      "cd %s && echo x | tee a.json" % a, "echo x | sudo tee %s/a.json" % a])

    def test_ordinary_tee_passes(self):
        self.passes(["echo x | tee a.txt", "echo x | tee -a docs/a.txt", "ls | tee src/list", "echo x | tee %s/a" % self.top,
                     "echo x | tee /dev/null", "cat %s | tee copy.json" % SETTINGS])


if __name__ == "__main__":
    unittest.main()
