"""A slip is written down with its day, its words and the command before it, and shown as a plain list, newest
first. The program does not judge what repeats. Nothing asks and nothing refuses."""
import datetime, json, os, unittest
from concurrent.futures import ThreadPoolExecutor

from test_claims import ROOT
from test_comeback import Comeback

ORDINARY = ("Don't worry, you can push it now.|never mind, push it|No more changes, just commit and push."
            "|Don't push, just commit.|Do not break the build.|Don't worry about the build."
            "|Do not hesitate to commit once the tests pass.|Stop after the commit and show me."
            "|I never knew npm could publish so fast.|We should never have to delete it by hand."
            "|Quit the app, then build it again.|Stop the docker container and build it fresh."
            "|I don't think we need to push to a second remote.").split("|")


class List(Comeback):
    how = ("--mode", "stop")

    def quiet(self, said):
        self.assertNotIn("yes or no", said)
        self.assertNotIn("Shall", said)
        path = os.path.join(self.p, ".rulestop", "checks.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.assertNotIn("said-", f.read())

    def test_f1_ordinary_messages_ask_nothing(self):
        for command in ("git push", "git commit -m x", "npm publish", "rm -rf build"):
            self.did("s1", command)
        for text in ORDINARY:
            self.quiet(self.say("s1", text))

    def test_f2_f3_f4_a_yes_has_nothing_to_switch_on(self):
        for sid, command in (("s1", "git push"), ("s2", "git commit -m x")):
            self.did(sid, command)
            self.quiet(self.say(sid, "never %s again" % command.split()[1]))
        for sid in ("s1", "s2", "s1"):
            self.quiet(self.say(sid, "yes"))

    def slip(self, sid, command, text):
        if command:
            self.did(sid, command)
        said = self.say(sid, text)
        self.quiet(said)
        return said

    def lines(self):
        return [x.strip() for x in self.start().split("\n")[1:] if "|" in x]

    def test_each_is_written_with_day_words_and_command_newest_first(self):
        self.assertEqual(self.slip("s1", "git commit -m x", "I told you, no code comments"), "")
        self.slip("s2", "npm run build", "I told you, no code comments")
        self.slip("s3", "git push", "that is wrong, the price is 40")
        day = datetime.date.today().isoformat()
        self.assertEqual(self.lines(), [
            '3 | %s | "that is wrong, the price is 40" | after: git push' % day,
            '2 | %s | "I told you, no code comments" | after: npm run build' % day,
            '1 | %s | "I told you, no code comments" | after: git commit -m x' % day])

    def test_nothing_is_counted_or_judged(self):
        for sid in ("s1", "s2", "s3"):
            self.assertEqual(self.slip(sid, "npm publish", "You published it again!"), "")
        head = self.start().split("\n")[0].lower()
        for gone in ("twice", "times", "again", "came back", "comes back", "nothing stops"):
            self.assertNotIn(gone, head)
        self.assertIn("neither the slip log nor a rule", self.end("s3"))

    def test_a_command_before_it_is_shown_as_run_or_left_out(self):
        self.slip("s1", "", "you forgot the footer")
        self.slip("s2", "cd src && ls -la", "that's wrong")
        self.assertTrue(self.lines()[0].endswith('| after: cd src && ls -la'), self.lines())
        self.assertNotIn("after:", self.lines()[1])

    def test_a_complaint_with_a_thank_you_is_written(self):
        self.slip("s1", "", "that is wrong, thanks to you the build broke")
        self.assertEqual(len(self.lines()), 1)

    def test_a_number_stays_and_drops_its_own_line(self):
        for sid in ("s1", "s2", "s3"):
            self.slip(sid, "git push", "I told you, no code comments")
        self.assertIn("reminder 1 is dropped", self.say("s4", "drop reminder 1"))
        self.assertEqual([x.split(" |")[0] for x in self.lines()], ["3", "2"])

    def test_sessions_at_once_lose_nothing(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda n: self.say("p%d" % n, "that is wrong, thing %d" % n), range(8)))
        self.assertEqual(sorted(int(x.split(" |")[0]) for x in self.lines()), list(range(1, 9)))

    def test_ten_are_shown_and_thirty_kept(self):
        for n in range(32):
            self.say("s1", "that is wrong, thing %d" % n)
        self.assertEqual([x.split(" |")[0] for x in self.lines()], [str(n) for n in range(32, 22, -1)])
        with open(os.path.join(self.p, ".rulestop", "state", "slips-corrections.json"), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["slips"]), 30)

    def test_the_page_names_the_rule_and_offers_nothing(self):
        with open(os.path.join(ROOT, "packs", "slips", "README.md"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("/rulestop:add-check", page)
        self.assertIn("newest first", page)
        for gone in ("yes or no", "yes, refuse", "a week", "Shall", "counts it", "comes back", "second time"):
            self.assertNotIn(gone, page)


if __name__ == "__main__":
    unittest.main()
