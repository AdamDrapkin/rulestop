"""A file that must not be deleted is held whichever plain way it would go. Commands are test data handed to the check."""
import os, unittest

from test_ways import Ways


class Kept(Ways):
    def setUp(self):
        super().setUp()
        self.put("orders/order 01.txt", "pot\n")
        self.put("orders/order 02.txt", "urn\n")
        self.put("invoices/1.txt", "10\n")
        self.put("records.md", "compost\n")
        self.put("notes.txt", "hello\n")
        self.put("drafts/order 01.txt", "new\n")
        self.put("same/order 01.txt", "pot\n")
        self.put("empty/keep", "")
        self.put("dist/x.js", "a\n")
        self.checks({"name": "keep-orders", "files": "orders/", "never": "delete", "reason": "r", "fix": "f", "mode": "block"},
                    {"name": "keep-records", "files": "records.md", "never": "delete", "reason": "r", "fix": "f", "mode": "block"})

    def all_stopped(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.stopped("Bash", {"command": cmd})

    def all_pass(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.passes("Bash", {"command": cmd})


class Emptied(Kept):
    def test_emptied_or_written_over(self):
        self.all_stopped("> records.md", ": > records.md", "true > records.md", "cat /dev/null > records.md",
                         "truncate -s 0 records.md", "cp /dev/null records.md", "echo x > records.md",
                         "sort records.md > records.md", "echo x | tee records.md", "dd if=/dev/null of=records.md",
                         "cp notes.txt records.md", "mv notes.txt records.md", "install notes.txt 'orders/order 01.txt'",
                         "git mv -f notes.txt 'orders/order 01.txt'", "cp drafts/*.txt orders/", "cp -r drafts/. orders/",
                         "rsync -a drafts/ orders/", "mv 'orders/order 02.txt' 'orders/order 01.txt'",
                         "truncate --size=0 orders/*")

    def test_unsaved_work_put_back(self):
        self.sh("git add -A && git commit -qm two")
        self.put("records.md", "compost\ngrit\n")
        self.all_stopped("git checkout -- records.md", "git restore records.md")
        self.all_pass("git restore --staged records.md", "git checkout -- notes.txt")

    def test_ordinary(self):
        self.sh("git add -A && git commit -qm two")
        self.all_pass("echo x >> records.md", "cat records.md", "cp records.md notes/records.md",
                      "cp records.md /tmp/r.bak", "echo new > orders/new.txt", "cp notes.txt orders/new.txt",
                      "cp -n notes.txt records.md", "cp 'same/order 01.txt' 'orders/order 01.txt'",
                      "truncate -s +10 records.md", "sed -i '' s/pot/tub/ 'orders/order 01.txt'",
                      "mv records.md docs-records.md", "mv 'orders/order 01.txt' old.txt",
                      "mv records.md r.bak && mv notes.txt records.md", "mv records.md r.bak && echo y > records.md",
                      "mv 'orders/order 01.txt' 'orders/order 01 done.txt'", "echo built > dist/x.js",
                      "git checkout -- records.md", "git restore --staged records.md", "rsync -a orders/ backup/",
                      "rsync -an drafts/ orders/", "rsync -a --ignore-existing drafts/ orders/")

    def test_powershell_adding_to_a_file(self):
        self.passes("PowerShell", {"command": "Add-Content records.md grit"})
        self.stopped("PowerShell", {"command": "Set-Content records.md grit"})


class OtherSpellings(Kept):
    def setUp(self):
        super().setUp()
        self.sh("git add -A && git commit -qm two")
        self.put("orders/loose.txt", "loose\n")

    def test_braces(self):
        self.all_stopped("rm -rf {orders,invoices}", "rm -rf orders/{'order 01.txt','order 02.txt'}",
                         "rm -f {records,notes}.md")
        self.all_pass("rm -rf {dist,build}", "rm -rf build/{a,b}", "echo {orders,invoices}")

    def test_loops(self):
        self.all_stopped('for f in orders/*; do rm "$f"; done', 'for f in orders/*.txt; do rm -f "${f}"; done',
                         'for f in records.md; do rm "$f"; done', 'for f in orders/*; do > "$f"; done',
                         'ls orders | while read f; do rm "orders/$f"; done',
                         'find orders -type f | while read -r f; do rm "$f"; done',
                         'bash -c \'for f in orders/*; do rm "$f"; done\'',
                         "find orders -type f -exec truncate -s 0 {} \\;")
        self.all_pass('for f in orders/*; do cat "$f"; done', 'for f in dist/*; do rm "$f"; done',
                      'ls orders | while read f; do echo "$f"; done', 'for i in 1 2; do echo $i >> records.md; done')

    def test_git_clean(self):
        self.all_stopped("git clean -fdx orders", "git clean -f orders/loose.txt", "git -C orders clean -f")
        self.all_pass("git clean -n", "git clean -nfdx orders", "git clean -fdx dist")

    def test_rsync_delete(self):
        self.all_stopped("rsync -a --delete empty/ orders/", "rsync -a --delete-after drafts/ orders/",
                         "rsync -a --del empty/ ./")
        self.all_pass("rsync -a --delete orders/ backup/", "rsync -an --delete empty/ orders/",
                      "rsync -a --delete dist/ backup/")

    def test_find_by_name(self):
        self.put("dist/a.pyc", "1")
        self.all_stopped("find . -name 'order*.txt' -delete", "find . -type f -name '*.md' -exec rm {} +",
                         "find . -iname 'ORDER 01.TXT' -delete", "find . -name orders -exec rm -rf {} +",
                         "find . -delete -name '*.pyc'", "find . -name '*.pyc' -o -name '*.txt' -delete",
                         "find . ! -name '*.pyc' -delete", "find . -type f -delete")
        self.all_pass("find . -name '*.pyc' -delete", "find . -name .DS_Store -delete", "find . -type f -name '*.pyc' -exec rm -f {} +",
                      "find . -name none -delete")

    def test_numbered_braces(self):
        self.all_stopped('for i in {01..12}; do rm "orders/order $i.txt"; done', "rm orders/'order '{01..02}.txt")
        self.all_pass("rm -f dist/{1..3}.js", "for i in {1..3}; do echo $i; done", "echo {1..999999}")


class Find(Kept):
    """find is read as find reads it: the files it would take, and what -exec does with them."""
    def setUp(self):
        super().setUp()
        self.put("node_modules/p/a.pyc", "1")
        self.put("logs/a.tmp", "1")
        self.put("logs/.DS_Store", "1")

    def test_a_literal_path_in_exec_is_judged_always(self):
        self.all_stopped("find . -name notes.txt -exec rm -r orders \\;", "find . -name todo.md -exec rm -rf orders +",
                         "find . -name none -exec mv orders /tmp \\;", "find . -name '*.tmp' -exec sh -c 'rm -rf orders' \\;")

    def test_the_starting_paths_as_the_shell_reads_them(self):
        self.all_stopped("find orders/* -delete", "find orders/* -name '*.txt' -delete", "find ord* -name '*.txt' -delete",
                         "find */ -name '*.txt' -delete", "find {orders,invoices} -name '*.txt' -delete",
                         "find -L orders -name '*.txt' -delete", "find -x . -name '*.txt' -delete",
                         "find -E orders -type f -delete")

    def test_what_is_found_is_judged_by_its_command(self):
        self.all_stopped("find orders -type f -exec /bin/rm {} +", "find orders -type f -exec sh -c 'rm \"$1\"' _ {} \\;",
                         "find . -name '*.txt' -exec cp /dev/null {} \\;", "find . -name '*.txt' -exec mv {} /tmp \\;",
                         "find orders -type f -exec sudo rm {} +", "find orders -type f -exec bash -c 'rm \"$@\"' _ {} +",
                         "find . -name '*.txt' -execdir rm {} \\;", "find . -size -5k -name '*.txt' -delete",
                         "find . -newer notes.txt -delete", "find . -mtime -1 -prune -o -name '*.txt' -delete",
                         "find . -path ./orders -prune -o -name '*.txt' -delete", "find . -frobnicate x -name none -delete",
                         "mv 'orders/order 01.txt' logs/ && find logs -type f -delete",
                         "find orders -name '[^x]*' -delete", "find . -name '*.txt' -exec /usr/bin/env rm {} \\;",
                         "find orders -type f -exec busybox rm {} +", "find orders -type f -exec sh -c 'for f; do rm \"$f\"; done' _ {} +")

    def test_ordinary_cleanup_passes(self):
        self.all_pass("find . -maxdepth 2 -name '*.tmp' -delete", "find . -name '.DS_Store' -print -delete",
                      "find . -name '*.pyc' -not -path './node_modules/*' -delete",
                      "find . -path ./node_modules -prune -o -name '*.tmp' -delete", "find . -type d -empty -delete",
                      "find . -name '*.tmp' -o -name .DS_Store -delete", "find logs -type f -delete",
                      "find . \\( -name '*.tmp' -o -name '*.pyc' \\) -delete", "find . -name orders -delete -name none",
                      "find . -name '*.tmp' -exec rm {} +", "find . -name '*.txt' -exec grep -l a {} +",
                      "find . -name '*.txt' -exec cp {} /tmp \\;", "find . -name '*.txt' -exec grep -l rm {} +")

    def test_the_protected_files_stay(self):
        self.all_stopped("find . -type f -delete", "find . -name '*.json' -delete", "find .rulestop -type f -delete",
                         "find . -mtime +1 -delete", "find . ! -name '*.tmp' -delete")

    def test_what_the_same_line_moved_in_is_taken_too(self):
        self.put("dist/keep.txt", "1")
        self.all_stopped("mv orders dist/kept && find dist -name '*.txt' -delete",
                         "mv orders dist/kept && find dist -path '*kept*' -delete",
                         "mv orders dist/kept && find dist -name '*.txt' -exec rm {} \\;",
                         "mv orders dist/kept && cd dist && find . -name '*.txt' -delete",
                         "git mv orders dist/kept && find dist -name '*.txt' -delete",
                         "mv orders/* dist/ && find dist -type f -name '*.txt' -delete",
                         "mv 'orders/order 01.txt' dist/a.tmp && find dist -name '*.tmp' -delete",
                         "mv orders logs/old && find logs -name old -exec rm -rf {} +")
        self.all_pass("mv notes.txt dist/ && find dist -name '*.txt' -delete", "mv orders dist/kept && find logs -name '*.tmp' -delete",
                      "mv todo.md logs/ && find . -name '*.tmp' -delete", "cp notes.txt dist/ && find dist -name '*.txt' -delete")

    def test_many_files_are_read_quickly(self):
        for k in range(200):
            os.makedirs(os.path.join(self.p, "big", str(k)))
            for n in range(100):
                open(os.path.join(self.p, "big", str(k), "%d.log" % n), "w").close()
        import time
        start = time.monotonic()
        self.all_pass("find . -name '*.log' -delete")
        self.assertLess(time.monotonic() - start, 8)


class Loops(Kept):
    def setUp(self):
        super().setUp()
        self.checks()
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.put("logs/a.tmp", "1")

    def test_a_loop_that_is_fully_known_is_filled_in(self):
        self.all_pass('for d in */; do rm -rf "$d/node_modules"; done', 'for d in logs build; do rm -rf "$d"/*.tmp; done',
                      'for d in */; do for n in node_modules dist; do rm -rf "$d/$n"; done; done',
                      'for d in {logs,build}; do rm -rf "${d}/cache"; done')

    def test_a_loop_that_is_not_fully_known_stays_refused(self):
        many = " ".join("d%d" % k for k in range(201))
        self.all_stopped('for d in $(cat list); do rm -rf "$d/node_modules"; done',
                         'for d in build /etc; do rm -rf "$d/x"; done', 'for d in {/etc,build}; do rm -rf "$d/x"; done',
                         'for d in .*; do rm -rf "$d/x"; done', 'for d in "x /etc"; do rm -rf $d; done',
                         'for d in build; do read d; rm -rf "$d/x"; done', 'for d in build; do unset d; rm -rf "$d/x"; done',
                         'for d in build; do d=/; rm -rf "$d/x"; done', 'for d in %s; do rm -rf "$d/x"; done' % many,
                         '(for d in build; do :; done); rm -rf "$d/x"', 'for d in build; do :; done | cat; rm -rf "$d/x"',
                         'for d in build; do :; done; for d in $(cat list); do rm -rf "$d/x"; done',
                         'for d in build; do . ./env.sh; rm -rf "$d/x"; done')


class OtherChecks(Kept):
    def setUp(self):
        super().setUp()
        self.sh("git add -A && git commit -qm two")

    def test_safety_archive_first(self):
        self.checks()
        for args in (("--pack", "safety"), ("--archive-first", "orders")):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.all_stopped('for f in orders/*; do rm "$f"; done', "rsync -a --delete empty/ orders/")
        self.all_pass('for f in orders/*; do cat "$f"; done', "rsync -a --delete orders/ backup/")

    def test_never_edit(self):
        self.checks({"name": "n", "files": "orders/", "never": "edit", "reason": "r", "fix": "f", "mode": "block"})
        self.all_stopped('for f in orders/*; do rm "$f"; done', "rsync -a --delete empty/ orders/", "git clean -fdx orders/x "
                         "&& rsync -a drafts/ orders/", "rm -rf {orders,invoices}")
        self.all_pass("rsync -a same/ orders/new/", "cp notes.txt orders/new.txt", "git restore --staged .",
                      "git restore --staged orders")
        self.put("orders/order 01.txt", "pot\nmore\n")
        self.all_stopped("git restore --staged --worktree orders", "git restore orders")


if __name__ == "__main__":
    unittest.main()
