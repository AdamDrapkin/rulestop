"""A file that only one role or helper may write."""
import importlib.util, json, os, sys, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from test_claims import Base  # noqa: E402


class Writers(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "door", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.only(["REVIEW.md: checker", "verdicts/*: checker, lead", "PLAN.md: lead"])
        self.env.pop("RULESTOP_ROLE", None)
        os.makedirs(os.path.join(self.p, "verdicts"))

    def only(self, lines):
        path = os.path.join(".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["door"]["writers"] = lines
        self.put(path, json.dumps(d))

    def call(self, tool, ti, **who):
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(dict(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti},
            **who)))

    def write(self, path, **who):
        return self.call("Write", {"file_path": os.path.join(self.p, path), "content": "x"}, **who)

    def run_(self, cmd, **who):
        return self.call("Bash", {"command": cmd}, **who)

    def test_another_one_is_refused_with_who_may(self):
        self.assertRefused(self.write("REVIEW.md"), "REVIEW.md is for checker to write")
        self.assertRefused(self.write("REVIEW.md", agent_id="a1", agent_type="builder"), "checker")
        self.assertRefused(self.write("verdicts/1.md", agent_id="a1", agent_type="builder"), "checker or lead")
        for cmd in ("echo ok > REVIEW.md", "echo ok >> REVIEW.md", "rm REVIEW.md", "mv REVIEW.md old.md",
                    "cp notes.md REVIEW.md", "sed -i s/a/b/ REVIEW.md", "echo x | tee verdicts/2.md", "rm -r verdicts"):
            with self.subTest(cmd):
                self.assertRefused(self.run_(cmd, agent_id="a1", agent_type="builder"))

    def test_the_named_one_writes(self):
        self.assertAllowed(self.write("REVIEW.md", agent_id="a1", agent_type="checker"))
        self.assertAllowed(self.write("REVIEW.md", agent_id="a1", agent_type="rulestop:Checker"))
        self.env["RULESTOP_ROLE"] = "lead"
        self.assertAllowed(self.write("PLAN.md"))
        self.assertRefused(self.write("PLAN.md", agent_id="a1", agent_type="builder"))
        self.assertRefused(self.write("PLAN.md", agent_id="a1"))       # a helper does not take the session's name

    def test_ordinary_actions_pass(self):
        who = {"agent_id": "a1", "agent_type": "builder"}
        paths = ("notes.md", "src/REVIEW.py", "docs/review.txt", "PLAN-old.md", "verdict.md", "REVIEW.md.bak", "a/b.md")
        for path in paths:
            with self.subTest(path):
                self.assertAllowed(self.write(path, **who))
        cmds = ("cat REVIEW.md", "grep ok REVIEW.md", "cp notes.md copy.md", "ls verdicts",
                "git diff REVIEW.md", "git add REVIEW.md", "echo REVIEW > list.txt", "wc -l PLAN.md > count.txt",
                "sed -n 1,5p PLAN.md", "rm notes.md", "mv a.md b.md", "head PLAN.md | tee head.txt")
        for cmd in cmds:
            with self.subTest(cmd):
                self.assertAllowed(self.run_(cmd, **who))
        self.assertAllowed(self.call("Edit", {"file_path": self.p + "/x.md", "old_string": "a", "new_string": "REVIEW.md"},
                                     **who))
        self.assertGreaterEqual(len(paths) + len(cmds) + 1, 20)
        # more than a plain read of a kept file: asked, though nothing would be written to it
        for cmd in ("cp REVIEW.md copy.md", "cp verdicts/1.md notes.md", "echo REVIEW.md > list.txt"):
            r = self.run_(cmd, **who)
            self.assertTrue(r.returncode == 2 or '"ask"' in r.stdout, cmd)

    def test_nothing_with_no_line(self):
        self.only([])
        self.assertAllowed(self.write("REVIEW.md"))

    def test_a_pull_that_drops_a_line_is_put_back(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import lib
        was = {"door": {"on": True, "writers": ["REVIEW.md: checker"]}}
        gone, kept = lib.taken("packs.json", json.dumps(was), json.dumps({"door": {"on": True, "writers": []}}))
        self.assertTrue(gone)
        kept = kept if isinstance(kept, dict) else json.loads(kept)
        self.assertEqual(kept["door"]["writers"], ["REVIEW.md: checker"])



class NamedByACommand(Writers):
    """A command that names a kept file and is not known only to read it: the person is asked."""

    def test_names_written_with_braces(self):
        for cmd in ("rm {REVIEW,x}.md", "rm REV{IEW,X}.md", "mv {a,REV{IEW,Y}}.md old", "echo z | tee {REVIEW,n}.md",
                    "sed -i s/a/b/ {REVIEW,n}.md", "rm REVIE{V..X}.md", "rm x{1..999}{1,2}{3,4} REVIEW.m{d,}"):
            self.assertIn(self.decision(cmd), ("ask", "deny"), cmd)
        for cmd in ("cat {REVIEW,notes}.md", "rm {a,b}.log", "find . -name '*.pyc' -exec rm {} ;"):
            self.assertEqual("pass", self.decision(cmd), cmd)

    def test_a_writers_line_that_is_not_understood_is_said(self):
        before = sys.path[:]
        sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "packs", "door")]
        try:                                  # this pack's own file: "checks" may already be another pack's
            spec = importlib.util.spec_from_file_location("door_checks", os.path.join(ROOT, "packs", "door", "checks.py"))
            checks = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(checks)
            for line in ("REVIEW.md, notes.md: checker", "- REVIEW.md: checker", '"REVIEW.md, notes.md: checker"',
                         "* REVIEW.md: checker", "REVIEW.md notes.md: checker", "REVIEW.md; notes.md: checker"):
                self.assertIsNone(checks.read_line_(line), line)
            for line in ('"REVIEW.md: checker"', "'REVIEW.md: checker.'", "`REVIEW.md`: checker"):
                self.assertEqual(("REVIEW.md", ["checker"]), checks.read_line_(line), line)
        finally:
            sys.path[:] = before

    def decision(self, cmd, **who):
        r = self.call("Bash", {"command": cmd}, permission_mode="default", **who)
        try:
            return json.loads(r.stdout)["hookSpecificOutput"].get("permissionDecision", "pass")
        except (ValueError, KeyError):
            return "pass"

    def test_a_command_that_may_change_it_asks_or_is_refused(self):
        self.put("REVIEW.md", "ok\n")
        self.put("verdicts/1.md", "ok\n")
        who = dict(agent_id="a1", agent_type="builder")
        for cmd in ("git rm -f REVIEW.md", "git checkout -- REVIEW.md", "git restore .", "find . -name REVIEW.md -delete",
                    "echo REVIEW.md | xargs rm", "rm REVIEW*", "sort -o REVIEW.md notes.md", "cp -t verdicts notes.md",
                    "patch REVIEW.md < notes.md", "curl -s -o REVIEW.md https://example.invalid", "chmod 000 REVIEW.md"):
            self.assertIn(self.decision(cmd, **who), ("ask", "deny"), cmd)

    def test_reading_and_staging_it_pass(self):
        self.put("REVIEW.md", "ok\n")
        who = dict(agent_id="a1", agent_type="builder")
        for cmd in ("cat REVIEW.md", "grep ok verdicts/*", "git diff REVIEW.md", "git add REVIEW.md && git commit -m x",
                    "git log --oneline -- verdicts", "ls verdicts",
                    "python3 -m pytest .", "git checkout -b work", "rm notes.md"):
            self.assertEqual("pass", self.decision(cmd, **who), cmd)

    def test_the_ways_a_person_writes_a_line(self):
        who = dict(agent_id="a1", agent_type="builder")
        for line, path in (("./REVIEW.md: checker", "REVIEW.md"), ("/REVIEW.md: checker", "REVIEW.md"),
                           ("`REVIEW.md`: checker", "REVIEW.md"), ("verdicts/: checker", "verdicts/1.md"),
                           ("verdicts: checker", "verdicts/1.md"), ("REVIEW.md: checker and lead", "REVIEW.md")):
            self.only([line])
            self.assertRefused(self.write(path, **who), "checker")
            self.assertNotIn("deny", self.write(path, agent_id="c", agent_type="checker").stdout, line)

    def test_a_line_that_cannot_be_read_is_said(self):
        self.only(["REVIEW.md checker"])
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": "s", "cwd": self.p,
                                                           "last_assistant_message": "Here."}))
        self.assertIn("REVIEW.md checker", r.stdout)

    EVERYDAY = ("for i in {1..1000}; do echo $i; done", "touch f{001..250}.txt", "mkdir -p t/d{1..300}",
                "touch logs/day-{1..365}.log", "mkdir -p data/{2000..2300}", "rm -f /tmp/chunk_{0..999}",
                "mv part{1..250}.csv data/", "printf '%s\\n' {1..1000} > n.txt", "wget https://example.invalid/p{1..300}",
                "rm -rf build/{a..z}{a..z}", "python3 run.py --seed={1..1000}", "for p in {8000..9000}; do nc -z localhost $p; done")

    def test_a_long_range_that_cannot_spell_a_kept_name_passes(self):
        for cmd in self.EVERYDAY:
            self.assertEqual("pass", self.decision(cmd, agent_id="a1", agent_type="builder"), cmd)

    def test_a_long_range_that_could_spell_a_kept_name_is_held(self):
        self.put("REVIEW.md", "ok\n")
        who = dict(agent_id="a1", agent_type="builder")
        for cmd in ("rm -r {REVIEW.md,x{1..300}}", "rm {R,{1..300}}EVIEW.md", "rm verdicts/{1..300}.md",
                    "cd verdicts && rm {1..300}", "rm -r {verdicts,a{1..300}}", "cp notes.md {x{1..300},REVIEW.md}",
                    "git checkout -- {REVIEW.md,{1..300}}", "rm ./{P,{1..300}}LAN.md",
                    "rm REVIEW.md{+1..+300}/../REVIEW.md"):
            self.assertIn(self.decision(cmd, **who), ("ask", "deny"), cmd)
        self.only(["report-150.md: checker"])
        self.assertIn(self.decision("rm report-{1..300}.md", **who), ("ask", "deny"))
        self.assertIn(self.decision("rm report-{+1..+300}.md", **who), ("ask", "deny"))
        self.assertEqual("pass", self.decision("rm report-{1..300}.txt", **who))
        said = self.run_("cd . && rm report-{1..300..1}.md", **who)
        self.assertIn("range", said.stdout + said.stderr)
        self.assertNotIn("this command names it", said.stdout + said.stderr)

    def test_reading_it_with_awk_passes_and_tar_or_unstaging_ask(self):
        self.put("REVIEW.md", "ok\n")
        who = dict(agent_id="a1", agent_type="builder")
        for cmd in ("awk 1 REVIEW.md", "awk -F: '{print $1}' REVIEW.md"):
            self.assertEqual("pass", self.decision(cmd, **who), cmd)
        for cmd in ("git restore --staged REVIEW.md", "tar -czf a.tgz REVIEW.md", "cp REVIEW.md /tmp/copy.md",
                    "find . -name REVIEW.md", "awk '{print > FILENAME}' REVIEW.md", "awk -i inplace 1 REVIEW.md", "awk --include=inplace 1 REVIEW.md",
                    "awk --file=x.awk REVIEW.md", "awk -f x.awk REVIEW.md",
                    "awk 'BEGIN{system(\"rm \" ARGV[1])}' REVIEW.md", "awk '{print | \"sh\"}' REVIEW.md",
                    "git restore --staged --worktree REVIEW.md", "git restore -SW REVIEW.md", "git restore --source=HEAD REVIEW.md",
                    "tar -cf REVIEW.md notes.md", "tar -czf a.tgz --remove-files REVIEW.md", "tar -xf a.tgz REVIEW.md"):
            self.assertIn(self.decision(cmd, **who), ("ask", "deny"), cmd)

    def test_a_doubled_colon_or_words_after_a_name_are_said(self):
        for n, line in enumerate(("REVIEW.md:: checker", "REVIEW.md: checker only")):
            self.only([line])
            r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": "s%d" % n,
                                                               "cwd": self.p, "last_assistant_message": "Here."}))
            self.assertIn("cannot be read", r.stdout, line)

    def test_only_a_plain_read_of_it_passes(self):
        self.put("REVIEW.md", "ok\n")
        self.put("verdicts/1.md", "ok\n")
        who = dict(agent_id="a1", agent_type="builder")
        for cmd in ("sort -uo REVIEW.md notes.md", "uniq notes.md REVIEW.md", "sort --outp=REVIEW.md notes.md",
                    "ln REVIEW.md x && echo bad > x", "ln -s REVIEW.md x && echo bad > x", "cp -l REVIEW.md x && echo b > x",
                    "cp -s \"$PWD/REVIEW.md\" x && echo b > x", "cp -ft verdicts notes.md", "install -vt verdicts notes.md",
                    "ln -sft verdicts ../notes.md", "sed 'w REVIEW.md' notes.md", "sed -n 's/n/m/w REVIEW.md' notes.md",
                    "TAR_OPTIONS=--remove-files tar -czf a.tgz REVIEW.md", "git -c diff.external=rm diff REVIEW.md",
                    "GIT_EXTERNAL_DIFF=rm git diff REVIEW.md", "git grep -Orm a REVIEW.md", "git diff --output=REVIEW.md",
                    "find . -name notes.md , -delete", "less -o REVIEW.md notes.md", "xxd notes.md REVIEW.md",
                    "git add -e REVIEW.md", "find verdicts -type f"):
            self.assertIn(self.decision(cmd, **who), ("ask", "deny"), cmd)
        for cmd in ("cat REVIEW.md", "head -5 REVIEW.md", "tail -n 3 REVIEW.md", "less REVIEW.md", "grep -n ok REVIEW.md",
                    "wc -l REVIEW.md", "diff notes.md REVIEW.md", "ls -l verdicts", "nl REVIEW.md", "tac REVIEW.md",
                    "od -c REVIEW.md", "xxd REVIEW.md", "comm REVIEW.md notes.md", "column -t REVIEW.md",
                    "sha256sum REVIEW.md", "awk -F'|' '{print $2}' REVIEW.md", "sed -n 1,5p REVIEW.md",
                    "sed 's/ok/no/' REVIEW.md > /tmp/x", "sort REVIEW.md", "sort -k 2 -t , REVIEW.md", "uniq -c REVIEW.md",
                    "git status", "git diff REVIEW.md", "git log -p -- verdicts", "git show HEAD:REVIEW.md",
                    "git add REVIEW.md && git commit -m 'review done'", "cd verdicts && cat 1.md", "find . -name '*.py'"):
            self.assertEqual("pass", self.decision(cmd, **who), cmd)
        said = self.run_("cp REVIEW.md /tmp/c", **who)
        self.assertIn("cat", said.stdout + said.stderr)

    def test_a_link_to_it_is_held_as_it_is(self):
        self.put("REVIEW.md", "ok\n")
        os.link(os.path.join(self.p, "REVIEW.md"), os.path.join(self.p, "hard"))
        who = dict(agent_id="a1", agent_type="builder")
        self.assertIn(self.decision("chmod 600 hard", **who), ("ask", "deny"))
        self.assertEqual("pass", self.decision("cat hard", **who))

    def test_a_line_whose_who_cannot_be_read_shuts_the_file(self):
        for line in ("REVIEW.md: checker only", "REVIEW.md: checker # only", "REVIEW.md: checker lead",
                     "REVIEW.md:: checker", "REVIEW.md : checker :", "REVIEW.md: checker/lead", "REVIEW.md:"):
            self.only([line])
            for kind in ("builder", "checker"):
                self.assertRefused(self.write("REVIEW.md", agent_id="a", agent_type=kind), "rewrite")
            self.assertIn("rewrite", self.run_("rm REVIEW.md", agent_id="a", agent_type="checker").stderr, line)

    def test_or_and_the_and_brackets_are_read(self):
        for line in ("REVIEW.md: checker or lead", "REVIEW.md: the checker", "REVIEW.md: (checker)",
                     "REVIEW.md: the checker and the lead"):
            self.only([line])
            self.assertRefused(self.write("REVIEW.md", agent_id="a", agent_type="builder"), "checker")
            self.assertAllowed(self.write("REVIEW.md", agent_id="c", agent_type="checker"))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
