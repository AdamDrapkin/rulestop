"""The gaps the limits page named: ordinary work that was refused, and what got past. Deletes are only asked of
the check; nothing here is run."""
import os, zipfile

from test_claims import Base


class Gaps(Base):
    def setUp(self):
        super().setUp()
        self.sh("mkdir -p build/sub logs orders drafts src && touch build/a.pyc build/sub/b.tmp logs/c.tmp src/m.pyc"
                " && echo one > 'orders/order 01.txt' && echo two > 'orders/order 02.txt'")

    def never(self, *packs):
        self.put(".rulestop/checks.json", '[{"name": "orders", "files": "orders/", "never": "delete", "reason": "kept",'
                 ' "fix": "leave it", "mode": "block"}]')

    def pack(self):
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def passes(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.bash(cmd))

    def stopped(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))


class WrongStops(Gaps):
    def test_find_with_not_prune_or_brackets_then_rm(self):
        self.pack()
        self.passes("find . -name '*.pyc' -not -path './node_modules/*' -exec rm {} +",
                    "find . -path ./node_modules -prune -o -name '*.tmp' -exec rm {} +",
                    "find . \\( -name '*.pyc' -o -name '*.pyo' \\) -exec rm {} +",
                    "find . -type f -not -name 'keep*' -name '*.tmp' -exec rm -f {} \\;")
        self.stopped("find . \\( -name '*.json' -o -name x \\) -exec rm {} +",
                     "find . -not -name keep -exec rm -rf {} +",
                     "find . -name x -not -name y -exec rm -r .rulestop \\;")

    def test_find_in_a_loop_over_folder_names(self):
        self.pack()
        self.passes('for d in build logs; do find "$d" -name "*.tmp" -delete; done',
                    'for d in build logs; do find "$d" -name "*.tmp" -exec rm {} +; done')
        self.stopped('for d in build ..; do find "$d" -name "*.tmp" -delete; done',
                     'for d in build .rulestop; do find "$d" -delete; done')

    def test_move_a_kept_file_then_clean_up(self):
        self.never()
        self.passes("git mv orders/'order 01.txt' orders/'order 01 rose.txt' && find . -name '*.bak' -delete",
                    "mv orders/'order 01.txt' drafts/ && find . -name '*.tmp' -delete",
                    "mv orders drafts/old && find . -name '*.pyc' -delete")
        self.stopped("mv orders build/kept && find build -name '*.txt' -delete",
                     "mv orders build/kept && find build -path '*kept*' -delete",
                     "mv orders/'order 01.txt' build/a.tmp && find build -name '*.tmp' -delete",
                     "mv orders logs/old && find logs -name old -exec rm -rf {} +")

    def test_cd_into_each_folder_of_a_loop(self):
        self.pack()
        self.passes('for d in */; do (cd "$d" && rm -rf node_modules); done',
                    'for d in build logs; do (cd "$d" && rm -rf tmp); done')
        self.stopped('for d in build ..; do (cd "$d" && rm -rf node_modules); done',
                     'for d in build "$X"; do (cd "$d" && rm -rf node_modules); done')

    def test_cd_into_each_folder_still_keeps_the_kept(self):
        self.never()
        self.stopped('for d in build orders; do (cd "$d" && rm -f *.txt); done')

    def test_backticks_for_the_top_of_the_project(self):
        self.pack()
        self.passes('cd "`git rev-parse --show-toplevel`" && rm -rf dist',
                    'cd `git rev-parse --show-toplevel` && rm -rf dist')


class GetsPast(Gaps):
    def setUp(self):
        super().setUp()
        self.never()

    def test_find_that_moves_or_empties_after_a_move(self):
        for rest in ("-exec mv {} /tmp \\;", "-exec truncate -s 0 {} +", "-exec cp /dev/null {} \\;",
                     "-exec sh -c 'rm \"$1\"' _ {} \\;", "-exec sh -c ': > \"$1\"' _ {} \\;"):
            self.stopped("mv orders build/kept && find build -name '*.txt' " + rest)
        self.stopped("rsync -a --remove-source-files orders/ build/kept/ && find build -name '*.txt' -delete")
        self.passes("rsync -a --remove-source-files src/ build/kept/ && find logs -name '*.tmp' -delete",
                    "rsync -a --remove-source-files orders/ drafts/")

    def test_a_link_made_on_the_line(self):
        self.stopped("ln -s ../orders build/l2 && find build/l2/ -name '*.txt' -delete",
                     "ln -s orders l3 && find l3/ -type f -delete")
        self.passes("ln -s orders l4 && find logs -name '*.tmp' -delete")

    def test_loops_over_a_listing(self):
        self.stopped('for f in $(ls orders); do rm "orders/$f"; done',
                     'for f in $(find orders -type f); do rm "$f"; done')
        self.passes('for f in $(ls build); do rm -f "build/$f"; done',
                    'for f in $(find logs -type f); do rm "$f"; done')

    def test_stepped_braces(self):
        self.stopped("rm orders/'order '{01..12..1}.txt", "rm -rf orde{r..s}s")

    def test_programs_that_write_over_a_file(self):
        self.sh("mkdir -p pack/orders && echo new > 'pack/orders/order 01.txt' && tar cf drafts/a.tar -C pack orders"
                "; echo x > drafts/new.txt")
        with zipfile.ZipFile(os.path.join(self.p, "drafts", "a.zip"), "w") as z:      # Git for Windows has no zip
            z.write(os.path.join(self.p, "pack", "orders", "order 01.txt"), "orders/order 01.txt")
        o = "orders/'order 01.txt'"
        self.stopped("sort drafts/new.txt -o " + o, "curl -so %s https://example.invalid/x" % o,
                     "curl --output %s https://example.invalid/x" % o, "wget -O %s https://example.invalid/x" % o,
                     "ditto /dev/null " + o, "gtruncate -s 0 " + o, "tar xf drafts/a.tar -C .",
                     "unzip -o drafts/a.zip -d .")
        self.sh("git add orders && git commit -qm kept && echo more >> " + o)
        self.stopped("git restore --staged --work orders")
        self.passes("sort drafts/new.txt -o drafts/sorted.txt", "curl -so build/x.json https://example.invalid/x",
                    "ditto src build/src", "tar xf drafts/a.tar -C build", "unzip -o drafts/a.zip -d build",
                    "tar czf build/out.tgz src", "tar tf drafts/a.tar", "unzip -l drafts/a.zip", "git restore --staged orders")

    def test_protected_files(self):
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)      # setup has made it already
        self.put(".claude/settings.json", "{}")
        self.stopped("gsed -i d .claude/settings.json", "find . -iname 'Settings*' -delete", "find . -name x -exec rm -r .rulestop \\;",
                     "/usr/bin/env rm -rf .rulestop", "sort /dev/null -o .rulestop/enforcement.json")


class Rsync(Gaps):
    def setUp(self):
        super().setUp()
        self.pack()
        self.sh("mkdir -p site public/assets && echo a > site/a.html && echo b > public/old.html && echo c > build/old.html"
                " && echo n > drafts/notes.txt && echo public > .gitignore && git add site && git commit -qm two")
        self.outside = os.path.join(self.top, "elsewhere")
        os.makedirs(self.outside)
        self.put(os.path.join(self.outside, "mine.txt"), "mine\n")

    def test_delete_outside_a_build_folder(self):
        self.stopped("rsync -a --delete site/ drafts/", "rsync -a --delete-after site/ drafts",
                     "rsync -a --delete site/ %s/" % self.outside)
        self.passes("rsync -a --delete site/ build/", "rsync -a --delete site/ public/assets/",
                    "rsync -a --delete site/ new-folder/", "rsync -an --delete site/ drafts/",
                    "rsync -a site/ drafts/",
                    "npm run build && rsync -a --delete dist/ drafts/")
        # mirroring onto another computer is asked about: what is there cannot be looked at
        r = self.bash("rsync -a --delete site/ user@example.invalid:/var/www/")
        self.assertIn("Rulestop asks you: this deletes on another computer", r.stdout + r.stderr)

    def test_committed_files_can_go(self):
        self.sh("git add drafts && git commit -qm three")
        self.passes("rsync -a --delete site/ drafts/")


class AfterATimeOut(Gaps):
    """With the time gone, a command is judged from its words alone."""
    def test_rm_however_it_is_spelled(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
        import guard
        for cmd in ("command rm x", "time rm x", "/bin/rm x", "ls && env -i /usr/bin/rm x", "nohup nice -n 5 rm x",
                    "A=1 timeout 5 mv a b", "find . -exec /bin/rm {} +"):
            with self.subTest(cmd=cmd):
                self.assertTrue(guard.could_change({"cwd": self.p}, {"command": cmd}, "Bash"))
        for cmd in ("command -v rm", "time ls", "ls /bin/rm", "grep -r 'rm' src", "/bin/cat x"):
            with self.subTest(cmd=cmd):
                self.assertFalse(guard.could_change({"cwd": self.p}, {"command": cmd}, "Bash"))


if __name__ == "__main__":
    import unittest
    unittest.main()
