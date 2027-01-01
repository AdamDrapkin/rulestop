"""publish.py run by hand: its help says what it does; a push that fails says how to push later. The only remote
here is a throwaway bare repository."""
import contextlib, io, json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_claims as t  # noqa: E402

sys.path.insert(0, t.S)
import publish  # noqa: E402


class Publish(t.Base):
    def copy_with_work(self):
        self.bare = os.path.join(self.top, "remote.git")
        self.copy = os.path.join(self.top, "project.locked")
        os.mkdir(os.path.join(self.top, "project.lock-run"))
        self.sh("git init -q --bare '%s' && git remote add origin '%s'" % (self.bare, self.bare))
        base = self.sh("git rev-parse HEAD").stdout.strip()
        self.sh("git clone -q . '%s' && cd '%s' && git config user.name t && git config user.email t@example.invalid"
                " && echo hi > work.txt && git add work.txt && git commit -q -m work" % (self.copy, self.copy))
        with open(os.path.join(self.top, "project.lock-run", "lock.json"), "w") as f:
            json.dump({"clone": os.path.realpath(self.copy), "project": self.p, "base": base}, f)

    def publish(self, answers, *args):
        out, said = io.StringIO(), iter(answers)

        def ask(question):
            print(question)
            return next(said)
        with contextlib.redirect_stdout(out):
            code = publish.main([self.copy] + list(args), ask=ask, terminal=lambda: True)
        return code, out.getvalue()

    def test_help_says_what_it_does(self):
        r = self.run_py("publish.py", "--help")
        self.assertEqual(r.returncode, 0)
        for words in ("Nothing the copy holds is run", "typed yes", "second yes", "tests are NOT run"):
            self.assertIn(words, " ".join(r.stdout.split()))

    def test_a_failed_push_says_how_to_push_later(self):
        self.copy_with_work()
        os.rename(self.bare, self.bare + ".gone")
        code, said = self.publish(["yes", "yes"], "--branch", "work-one")
        self.assertEqual(code, 1)
        self.assertIn("git push origin refs/heads/work-one:refs/heads/work-one", said)


if __name__ == "__main__":
    unittest.main()
