"""The "proof" check of the Web pages pack: a page changed after it was last looked at is named at a deploy.
Every page and file here is made up."""
import json, os, subprocess, sys, time

from test_web import Web, page

PROOF = "proof/ready.json"


class Proof(Web):
    def setUp(self):
        super().setUp()
        self.settings(proof=PROOF)
        self.src = self.file("index.html", page("Ferns"))
        self.listing(["walk.txt", "phone.png"])
        self.look("one")

    def listing(self, names):
        d = self.read_proof() if os.path.exists(os.path.join(self.p, PROOF)) else {}
        d["evidence"] = names
        self.file(PROOF, json.dumps(d))

    def read_proof(self):
        with open(os.path.join(self.p, PROOF)) as f:
            return json.load(f)

    def look(self, word):
        """New evidence, made after everything so far."""
        for n in ("walk.txt", "phone.png"):
            self.date(self.file("proof/" + n, "%s %s" % (n, word)), 0)

    def date(self, path, seconds):
        at = time.time() + seconds
        os.utime(path, (at, at))

    def change(self, body="Sage", name="index.html"):
        """The page as it was looked at is made older than the change, whatever the clock's grain is."""
        for n in ("walk.txt", "phone.png"):
            path = os.path.join(self.p, "proof", n)
            if os.path.exists(path):
                self.date(path, -60)
        return self.file(name, page(body))

    def proof(self, verb="stamp"):
        return subprocess.run([sys.executable, os.path.join(PACK, "proof.py"), verb], cwd=self.p, env=self.env,
                              capture_output=True, text=True, encoding="utf-8", timeout=30)

    def stamped(self):
        r = self.proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def refused_to_stamp(self, *words):
        r = self.proof()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for w in words:
            self.assertIn(w, r.stdout)


PACK = os.path.dirname(os.path.realpath(__file__))


class Deploys(Proof):
    def test_missing_then_stamped_then_void(self):
        self.assertIn("web-pages/proof", self.deploy())
        self.assertIn("no stamp", self.deploy())
        self.stamped()
        self.assertEqual(self.deploy(), "")
        self.file("index.html", page("Brea d"))
        self.assertIn("web-pages/proof", self.deploy())

    def test_a_new_file_a_removed_file_and_a_picture(self):
        os.makedirs(os.path.join(self.p, "img"))
        self.file("img/fern.svg", "<svg/>")
        self.look("two")
        self.stamped()
        self.file("about.html", page("About"))
        self.assertIn("web-pages/proof", self.deploy())
        os.remove(os.path.join(self.p, "about.html"))
        self.assertEqual(self.deploy(), "")
        os.remove(os.path.join(self.p, "img", "fern.svg"))
        self.assertIn("web-pages/proof", self.deploy())

    def test_stop_refuses_and_off_until_named(self):
        self.settings(mode="stop")
        r = self.hook("Bash", {"command": "vercel deploy --prod"})
        self.assertRefused(r, "web-pages/proof")
        self.settings(proof="")
        self.assertEqual(self.deploy(), "")

    def test_evidence_changed_or_gone_or_taken_off_the_list(self):
        self.stamped()
        self.file("proof/walk.txt", "another report")
        self.assertIn("web-pages/proof", self.deploy())
        self.look("one")
        self.assertEqual(self.deploy(), "")
        os.remove(os.path.join(self.p, "proof", "phone.png"))
        self.assertIn("web-pages/proof", self.deploy())
        self.listing(["walk.txt"])
        self.assertIn("web-pages/proof", self.deploy())

    def test_build_output_and_installed_code_are_left_out(self):
        self.stamped()
        for name in ("dist/index.html", "node_modules/a/index.js", "build/x.js", ".git/note", "NOTES.md"):
            self.file(name, "new")
        self.assertEqual(self.deploy(), "")

    def test_the_folders_named_as_source(self):
        self.file("src/app.js", "one")
        self.settings(source=["src"])
        self.look("src")
        self.stamped()
        self.file("index.html", page("outside"))
        self.assertEqual(self.deploy(), "")
        self.file("src/app.js", "two")
        self.assertIn("web-pages/proof", self.deploy())
        self.settings(source=["index.html"])                   # another choice of folders: looked at again
        self.assertIn("web-pages/proof", self.deploy())
        self.settings(source=["nope"])
        self.assertIn("not read", self.deploy())
        self.refused_to_stamp("not read")


class Stamping(Proof):
    def test_evidence_missing_empty_or_not_listed(self):
        os.remove(os.path.join(self.p, "proof", "phone.png"))
        self.refused_to_stamp("phone.png", "not there")
        self.file("proof/phone.png", " \n")
        self.refused_to_stamp("phone.png", "empty")
        self.listing([])
        self.refused_to_stamp("no evidence")

    def test_older_than_the_page(self):
        self.change()
        self.refused_to_stamp("older than", "index.html")
        self.look("two")
        self.stamped()

    def test_a_date_behind_by_less_than_the_clock_grain_is_not_older(self):
        """Windows dates a written file and tells the time in steps that are not the same."""
        changed = os.stat(self.src).st_mtime
        walk, phone = [os.path.join(self.p, "proof", n) for n in ("walk.txt", "phone.png")]
        os.utime(phone, (changed + 1, changed + 1))
        os.utime(walk, (changed - 1, changed - 1))
        self.refused_to_stamp("older than", "walk.txt")
        os.utime(walk, (changed - 0.016, changed - 0.016))
        self.stamped()

    def test_only_the_date_of_old_evidence_touched(self):
        self.stamped()
        self.change()
        for n in ("walk.txt", "phone.png"):
            self.date(os.path.join(self.p, "proof", n), 0)
        self.refused_to_stamp("only their dates")
        for n in ("walk.txt", "phone.png"):                    # the same under other names, the stamp taken out
            os.rename(os.path.join(self.p, "proof", n), os.path.join(self.p, "proof", "new-" + n))
        self.file(PROOF, json.dumps({"evidence": ["new-walk.txt", "new-phone.png"]}))
        self.refused_to_stamp("only their dates")

    def test_one_picture_that_did_not_change_is_said(self):
        self.stamped()
        self.change()
        self.look("two")
        self.date(self.file("proof/phone.png", "phone.png one"), 0)
        r = self.proof()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("phone.png", r.stdout)

    def test_a_date_in_the_future(self):
        self.date(os.path.join(self.p, "proof", "walk.txt"), 3600)
        self.refused_to_stamp("future")

    def test_evidence_outside_its_folder(self):
        self.listing(["../index.html"])
        self.refused_to_stamp("outside")
        os.symlink(self.src, os.path.join(self.p, "proof", "link.txt"))
        self.listing(["link.txt"])
        self.refused_to_stamp("outside")

    def test_a_proof_file_with_no_folder_of_its_own(self):
        self.file("ready.json", json.dumps({"evidence": ["index.html"]}))
        self.settings(proof="ready.json")
        self.refused_to_stamp("folder of its own")
        self.assertIn("web-pages/proof", self.deploy())
        self.settings(proof=PROOF, source=["proof"])
        self.refused_to_stamp("folder of its own")

    def test_a_stamp_written_by_hand(self):
        self.stamped()
        self.change()
        d = self.read_proof()
        code = ("import sys, json; sys.path[:0] = sys.argv[1:]; import proof, packs; "
                "print(json.dumps(proof.look(packs.settings('web-pages'))[0]))")
        now = subprocess.run([sys.executable, "-c", code, PACK, os.path.join(PACK, "..", "..", "scripts")], cwd=self.p,
                             env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(now.returncode, 0, now.stdout + now.stderr)
        d["stamp"] = json.loads(now.stdout)
        self.file(PROOF, json.dumps(d))
        self.assertIn("web-pages/proof", self.deploy())

    def test_proof_file_that_cannot_be_read(self):
        for body in ("not json", "[1]", '{"evidence": "walk.txt"}'):
            with self.subTest(body):
                self.file(PROOF, body)
                self.refused_to_stamp("proof file")
                self.assertIn("web-pages/proof", self.deploy())

    def test_too_much_to_read_is_never_a_pass(self):
        self.stamped()
        for i in range(2001):
            self.file("many/%d.txt" % i, "x")
        self.assertIn("not read", self.deploy())
        self.refused_to_stamp("not read")

    def test_a_linked_folder_is_not_read(self):
        os.makedirs(os.path.join(self.top, "shared"))
        os.symlink(os.path.join(self.top, "shared"), os.path.join(self.p, "shared"))
        self.refused_to_stamp("not read", "shared")

    def test_the_agent_may_run_the_stamp_command(self):
        cmd = 'python3 "%s" stamp' % os.path.join(PACK, "proof.py").replace("\\", "/")
        self.assertAllowed(self.hook("Bash", {"command": cmd}))


if os.name == "nt":                                            # a link there needs a right most accounts lack
    Stamping.test_evidence_outside_its_folder = Stamping.test_a_linked_folder_is_not_read = None
# rulestop: whole
