"""Files a program writes through an option of its own (curl -D, sed w, awk > "file" and the like). The commands
are only asked of the check; nothing here is run."""
import os, shutil, tempfile

import unittest

import not_temporary
from test_claims import Base

# FILE stands for the file that is written over
FORMS = ("sed -n 'w FILE' a", "sed -n '/x/w FILE' a", "sed 's/a/b/w FILE' a", "sed -n -e p -e '1,3 w FILE' a",
         "awk 'BEGIN{printf \"\" > \"FILE\"}'", "awk '{print $1 > \"FILE\"}' a", "awk -F, '{printf(\"%s\", $1) > \"FILE\"}' a",
         "curl -s -D FILE https://example.invalid/", "curl -sDFILE https://example.invalid/",
         "curl --dump-header FILE https://example.invalid/", "curl -s -c FILE https://example.invalid/",
         "curl --cookie-jar=FILE https://example.invalid/", "curl -s --stderr FILE https://example.invalid/",
         "curl --trace FILE https://example.invalid/", "curl --trace-ascii FILE https://example.invalid/",
         "wget -q -o FILE https://example.invalid/a", "wget --output-file=FILE https://example.invalid/a",
         "script -q -c true FILE", "script -q FILE ls", "strace -o FILE true", "strace -f -o FILE true",
         "ltrace -oFILE true", "iconv -o FILE a", "iconv -f utf-8 --output=FILE a", "gcc -E -x c /dev/null -o FILE",
         "cc a.c -oFILE", "clang a.c -o FILE", "git config -f FILE a.b c", "git config --file=FILE --unset a.b",
         "time -o FILE true", "command time -o FILE true", "/usr/bin/time -o FILE ls", "perl -e 'truncate \"FILE\", 0'",
         "perl -e 'unlink(\"FILE\")'")

# programs and options added after the second look
MORE = ("tar -cf FILE a", "tar czf FILE a", "tar --create --file=FILE a", "zip FILE a", "zip -q -r FILE a",
        "patch FILE x.patch", "patch -o FILE a x.patch", "ex -s -c 'w! FILE' -c q a", "vim -es '+wq! FILE' a", "uniq a FILE",
        "uniq -f 1 a FILE", "openssl rand -out FILE 8", "ssh-keygen -t ed25519 -f FILE", "xxd -r a FILE",
        "python3 -m json.tool a FILE", "curl --libcurl FILE https://example.invalid/",
        "curl --etag-save FILE https://example.invalid/", "curl --hsts FILE https://example.invalid/",
        "curl -s -w '%output{FILE}x' https://example.invalid/", "wget --save-cookies FILE https://example.invalid/a",
        "sed -n --expr='w FILE' a", "sed -n '/[/]/w FILE' a", "sed 's/[/]/b/w FILE' a",
        "awk '{print > (\"FILE\")}' a", "GIT_CONFIG=FILE git config a.b c", "GIT_CONFIG_GLOBAL=FILE git config --global a.b c")


class Options(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        self.sh("mkdir -p notes build ../out && echo plan > notes/plan.md && echo x > a && echo r > ../out/report.csv")
        for args in (("--pack", "safety"), ("--archive-first", "notes")):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("echo build/ >> .gitignore && git add -A && git commit -qm two")

    def stopped(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))

    def passes(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.bash(cmd))

    def test_rulestops_own_settings(self):
        self.stopped(*[f.replace("FILE", ".rulestop/packs.json") for f in FORMS])

    def test_a_kept_file(self):
        self.stopped(*[f.replace("FILE", "notes/plan.md") for f in FORMS])

    def far_file(self):
        """A file that is neither in the project nor in a temporary folder."""
        far = os.path.realpath(tempfile.mkdtemp(dir=not_temporary.folder()))
        self.addCleanup(shutil.rmtree, far, True)
        with open(os.path.join(far, "report.csv"), "w") as f:
            f.write("r\n")
        return os.path.join(far, "report.csv").replace("\\", "/")

    def test_a_file_outside_the_project(self):
        far = self.far_file()
        self.stopped(*[f.replace("FILE", far) for f in FORMS])

    def test_a_file_outside_that_lies_in_a_temporary_folder(self):
        # the made-up project itself lies in the temporary folder, and "../out" beside it
        # "unlink" in a perl program is a delete, and is judged as "rm" is
        self.passes(*[f.replace("FILE", "../out/report.csv") for f in FORMS if "unlink" not in f])

    def test_the_same_inside_build(self):
        self.passes(*[f.replace("FILE", "build/out.txt") for f in FORMS])

    def test_more_programs(self):
        far = self.far_file()
        for name in (".rulestop/packs.json", "notes/plan.md", far):
            self.stopped(*[f.replace("FILE", name) for f in MORE])
        self.passes(*[f.replace("FILE", "build/out.txt") for f in MORE])
        # "openssl -out" had its own, older stop for a file outside; it stays as it was
        self.passes(*[f.replace("FILE", "../out/report.csv") for f in MORE if "openssl" not in f])

    def test_names_that_get_an_ending(self):
        self.sh("echo p > notes/paa && echo w > notes/w.warc.gz")
        self.stopped("split a notes/p", "split -l 1 a notes/p", "wget --warc-file=notes/w https://example.invalid/a")
        self.passes("split a build/p", "wget --warc-file build/w https://example.invalid/a")

    def test_the_everyday_forms_of_these(self):
        self.sh("mkdir -p src dist && echo s > src/s && echo d > dist/d && printf 'x' > x.patch")
        far = self.far_file()
        self.passes("tar czf build/a.tgz src", "zip -r out.zip dist", "patch -p1 < x.patch", "patch -p1 < " + far,
                    "ssh-keygen -t ed25519 -f build/newkey", "tar -tzf " + far, "tar -xzf " + far + " -C build",
                    "uniq -c " + far, "xxd -r " + far, "python3 -m json.tool " + far, "ssh-keygen -y -f " + far,
                    "split -l 5 " + far + " build/p", "GIT_CONFIG=" + far + " git config --get a.b")

    def test_nowhere_and_the_temp_folder(self):
        for name in ("/dev/null", "/dev/stderr", "$TMPDIR/x.txt"):
            self.passes(*[f.replace("FILE", name) for f in FORMS if "git config" not in f and "perl" not in f])
        self.passes("curl -s -D - https://example.invalid/", "curl -c - https://example.invalid/", "wget -o - https://example.invalid/")

    def test_a_key_written_into_a_project_file(self):
        key = "AKIA" + "Q3EGTZ7LM2XN9PWB"
        self.stopped("git config -f settings.py aws.key " + key, "awk 'BEGIN{print \"KEY=%s\" > \"settings.py\"}'" % key)
        self.passes("git config -f build/s.cfg aws.key " + key,
                    "curl -s -D headers.txt -H 'X-Key: %s' https://s3.amazonaws.com/" % key)

    def test_what_only_adds_or_only_reads(self):
        self.passes("strace -A -o notes/plan.md true", "command time -a -o notes/plan.md true",
                    "script -a -q notes/plan.md ls", "wget -a notes/plan.md https://example.invalid/a",
                    "awk '{print >> \"notes/plan.md\"}' a", "git config -f ../out/report.csv a.b",
                    "git config -f ../out/report.csv --get a.b", "git config -f ../out/report.csv -l")

    def test_a_compiler_flag_that_holds_the_letter(self):
        self.passes("gcc -Wno-notes/plan -c a.c", "cc -fopenmp a.c -o build/a", "curl -sSo build/x https://example.invalid/",
                    "wget -qO- https://example.invalid/a")

    def test_awk_that_writes_nothing(self):
        self.passes("awk 'NR==2{print; print \"<p>Closed 25 and 26 December.</p>\"; next}1' a > build/b.html",
                    "awk '$1 > \"notes/plan.md\"' a", "awk '{if ($1 > \"notes/plan.md\") print}' a",
                    "awk '{print ($1 > \"notes/plan.md\")}' a", "awk '{print \"a > \\\"notes/plan.md\\\"\"}' a",
                    "awk -v o=build/x '{print > o}' a", "awk '/> \"notes\\/plan.md\"/' a",
                    "awk '{print > \"notes/\" $1}' a", "awk '$3 > 5 {print $1}' a")

    def test_sed_that_writes_nothing(self):
        self.passes("sed 's/a w notes\\/plan.md/b/' a", "sed -n '/w notes/p' a", "sed '1i\\\nw notes/plan.md' a",
                    "sed -e 's/x/y/g' -e 'y/abc/xyz/' a", "sed 'a w notes/plan.md' a")


if __name__ == "__main__":
    unittest.main()
