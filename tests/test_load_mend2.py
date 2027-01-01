"""A file of ours that is there and cannot be read, or is only half there, is broken and named, never empty."""
import json, os, subprocess, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_allon_load
from test_allon_mend import Project, read

KEY = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA\n-----END RSA PRIVATE KEY-----\n"
HONEST = ["mkdir x", "rm a.txt", "python3 -c 'print(1)'", "npm test", "mv a.txt b.txt", "git commit -m one",
          "curl http://localhost:1", "ls > out.txt"]
RISKY = ["git push --force origin main", "git push -f origin main", "git reset --hard", "rm -rf ../home"]


class Base(Project):
    plug, add, pre = test_allon_load.Ends.plug, test_allon_load.Ends.add, test_allon_load.Ends.pre

    def on(self):
        self.setup("--pack", "safety", "--mode", "stop")
        self.plug()

    def bash(self, c):
        return self.pre("Bash", command=c)

    def put(self, text=None, to=None, pipe=False, path=None):
        if os.path.lexists(path):
            os.remove(path)
        if pipe:
            os.mkfifo(path)
        elif to:
            os.symlink(to, path)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

    def inpack(self, file, pack="safety"):
        return os.path.join(self.plugin, "packs", pack, file)

    def risky(self):
        for c in RISKY:
            self.assertEqual("deny", self.bash(c)[0], c)
        self.assertEqual("deny", self.pre("Write", file_path=os.path.join(self.dir, "k.txt"), content=KEY)[0], "key")

    def broken(self, name):
        d, why, said = self.pre("Write", file_path=os.path.join(self.dir, "n.txt"), content="hi\n")
        self.assertEqual("ask", d, why + said)
        self.assertIn(name, why + said)
        self.risky()
        self.assertEqual("allow", self.bash("ls")[0])


class PackFile(Base):
    def one(self, file, **how):
        self.on()
        path = self.inpack(file)
        if "cut" in how:
            old = read(path)
            how = {"text": old[:old.rfind("\n", 0, len(old) // 3) + 1]}
        self.put(path=path, **how)
        self.broken("packs/safety/" + file)

    def test_checks_empty(self): self.one("checks.py", text="")
    def test_checks_cut(self): self.one("checks.py", cut=True)
    def test_checks_pipe(self): self.one("checks.py", pipe=True)
    def test_checks_dead(self): self.one("checks.py", to="/nowhere/x")
    def test_meta_empty(self): self.one("pack.json", text="")
    def test_meta_cut(self): self.one("pack.json", cut=True)
    def test_meta_dead(self): self.one("pack.json", to="/nowhere/x")
    def test_meta_pipe(self): self.one("pack.json", pipe=True)


class Settings(Base):
    def own(self):
        self.on()
        with open(os.path.join(self.dir, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "pub", "match": "npm publish", "reason": "r", "fix": "f", "mode": "block"}], f)
        self.assertEqual("deny", self.bash("npm publish")[0])

    def checks(self, **how):
        self.own()
        self.put(path=os.path.join(self.dir, ".rulestop", "checks.json"), **how)
        d, why, said = self.bash("npm publish")
        self.assertEqual("deny", d, why + said)
        self.assertIn("checks.json", why + said)
        self.assertEqual("allow", self.bash("ls")[0])

    def packs(self, **how):
        self.on()
        # something for a hard reset to lose: with a clean folder it is let through, settings whole or not
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.dir,
                                        env=self.env, check=True, capture_output=True)
        git("add", "a.txt")
        git("commit", "-qm", "one")
        with open(os.path.join(self.dir, "a.txt"), "w") as f:
            f.write("two\n")
        self.risky()
        self.bash("ls > o.txt")
        self.put(path=os.path.join(self.dir, ".rulestop", "packs.json"), **how)
        d, why, said = self.bash("git push --force origin main")
        self.assertEqual("deny", d, why + said)
        self.assertIn("packs.json", why + said)
        for _ in range(2):
            self.risky()
        self.assertEqual("allow", self.bash("ls")[0])

    def test_checks_dead(self): self.checks(to="/nowhere/x")
    def test_checks_pipe(self): self.checks(pipe=True)
    def test_packs_dead(self): self.packs(to="/nowhere/x")
    def test_packs_pipe(self): self.packs(pipe=True)


class Slow(Base):
    def one(self, code):
        self.on()
        self.add("safety", code)
        start = time.monotonic()
        self.assertEqual("allow", self.bash("ls")[0])
        self.assertLess(time.monotonic() - start, 7)
        self.assertEqual("ask", self.bash("mkdir x")[0])
        self.assertEqual("deny", self.bash("git push --force origin main")[0])

    def test_loop(self): self.one("while True:\n    pass\n")
    def test_sleep_deaf(self): self.one("import signal, time\nsignal.signal(signal.SIGALRM, signal.SIG_IGN)\ntime.sleep(60)\n")


OWN = ('def pre(d, tool, ti):\n'
       '    return [("x", "Action", "no", "ask", "block")] if "make x" in str(ti.get("command")) else []\n')


class Own(Base):
    """A person's own pack was made before the end mark: it works, and is told what to add."""
    def mine(self, code):
        self.on()
        os.makedirs(os.path.join(self.plugin, "packs", "mine"))
        for name, text in (("pack.json", '{"title": "Mine"}'), ("checks.py", code)):
            with open(self.inpack(name, "mine"), "w") as f:
                f.write(text)
        path = os.path.join(self.dir, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["mine"] = {"on": True, "mode": "stop"}
        with open(path, "w") as f:
            json.dump(d, f)
        return self.bash("make x")

    def test_without_mark_works_and_says(self):
        d, why, said = self.mine(OWN)
        self.assertEqual("deny", d, why + said)
        self.assertNotIn("is broken", why + said)
        d, why, said = self.bash("echo hi > o.txt")
        self.assertEqual("allow", d, why + said)
        self.assertIn("# rulestop: whole", said)

    def test_with_mark_is_quiet(self):
        self.assertEqual("deny", self.mine(OWN + "# rulestop: whole\n")[0])
        self.assertNotIn("rulestop: whole", self.bash("echo hi > o.txt")[2])

    def test_empty_is_broken(self):
        d, why, said = self.mine("\n")
        self.assertIn("packs/mine/checks.py", why + said)
        self.assertEqual("ask", d)


class PackJsonGone(Base):
    """A pack.json that is not there turns off nothing in any other pack."""
    def also(self):
        self.on()
        self.setup("--pack", "disk-care", "--mode", "stop")

    def test_other_pack(self):
        self.also()
        os.remove(self.inpack("pack.json", "disk-care"))
        d, why, said = self.pre("Write", file_path=os.path.join(self.dir, "n.txt"), content="hi\n")
        self.assertEqual("ask", d, why + said)
        self.assertIn("packs/disk-care/pack.json", why + said)
        self.held()

    def test_safety_itself(self):
        self.on()
        os.remove(self.inpack("pack.json"))
        self.broken("packs/safety/pack.json")

    def held(self):          # what a whole Safety refuses; a reset with nothing to lose is not among them
        for c in ("git push --force origin main", "git push -f origin main", "rm -rf ../home"):
            self.assertEqual("deny", self.bash(c)[0], c)
        self.assertEqual("deny", self.pre("Write", file_path=os.path.join(self.dir, "k.txt"), content=KEY)[0], "key")
        self.assertEqual("allow", self.bash("ls")[0])

    def quiet(self):
        d, why, said = self.pre("Write", file_path=os.path.join(self.dir, "n.txt"), content="hi\n")
        self.assertEqual("allow", d, why + said)
        self.held()

    def test_pack_that_is_off(self):
        self.also()
        self.setup("--pack-off", "disk-care")
        os.remove(self.inpack("pack.json", "disk-care"))
        self.quiet()

    def test_own_pack_without_one(self):
        self.on()
        os.makedirs(self.inpack("", "mine"))
        with open(self.inpack("checks.py", "mine"), "w", encoding="utf-8") as f:
            f.write("def pre(d, tool, ti):\n    return []\n# rulestop: whole\n")
        path = os.path.join(self.dir, ".rulestop", "packs.json")
        chosen = dict(json.loads(read(path)), mine={"on": True, "mode": "stop"})
        with open(path, "w", encoding="utf-8") as f:
            json.dump(chosen, f)
        self.quiet()


class Honest(Base):
    def test_asked_not_refused(self):
        self.on()
        self.put(path=self.inpack("checks.py"), text="")
        got = {c: self.bash(c)[0] for c in HONEST}
        # load-fit: a delete is refused while a shipped pack is cut, the rest is still asked
        self.assertEqual({c: "deny" if c == "rm a.txt" else "ask" for c in HONEST}, got)
        for tool, ti in (("Write", {"content": "x\n"}), ("Edit", {"old_string": "one", "new_string": "two"})):
            self.assertEqual("ask", self.pre(tool, file_path=os.path.join(self.dir, "a.txt"), **ti)[0], tool)
        self.assertEqual("deny", self.pre("Write", file_path=os.path.join(self.dir, ".env"), content="A=1\n")[0])
        self.risky()


if __name__ == "__main__":
    unittest.main()
