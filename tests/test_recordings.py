"""The terminal recordings on the pages: each has its capture, says what tool and version made it and when,
and no capture holds a private path, a person's name or an address."""
import glob, json, os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL = os.path.join(ROOT, "docs", "gifs", "real")
# home folders, scratch folders, the name of whoever runs this on their own computer, any e-mail address but the made-up ones,
# and no plan but the one Claude Code prints on its own opening screen
ME = os.path.basename(os.path.expanduser("~"))
NAME = "" if len(ME) < 4 or ME.lower() in ("demo", "root", "shared", "runner", "user", "admin") else r"\b" + re.escape(ME) + r"\b|"
PRIVATE = re.compile(r"/Users/(?!Sh)|/home/|/private/|/var/folders|" + NAME +
                     r"[\w.+-]+@(?!example\.)[\w-]+\.[a-z]{2,}|"
                     r"Claude (Pro|Team)|ChatGPT (Plus|Pro|Team)|SuperGrok", re.I)


def first_line(gif):
    with open(gif[:-4] + ".cast", encoding="utf-8") as f:
        return json.loads(f.readline())


def seconds(gif):
    """How long a gif runs: the delays of its frames, each in a graphic control block."""
    with open(gif, "rb") as f:
        data = f.read()
    return sum(int.from_bytes(m[1:3], "little")
               for m in re.findall(rb"\x21\xf9\x04(...)", data, re.S)) / 100


def pages():
    for path in glob.glob(ROOT + "/README.md") + glob.glob(ROOT + "/packs/*/README.md") + glob.glob(ROOT + "/docs/*.md"):
        with open(path, encoding="utf-8") as f:
            yield path, f.read()


class Recordings(unittest.TestCase):
    def test_every_recording_has_its_capture_tool_version_and_date(self):
        gifs = glob.glob(REAL + "/*.gif")
        self.assertTrue(gifs)
        for gif in gifs:
            with open(gif[:-4] + ".cast", encoding="utf-8") as f:
                head = json.loads(f.readline())
            for key in ("tool", "tool_version", "date", "model", "scene"):
                self.assertTrue(head.get(key), "%s: %s" % (gif, key))
            self.assertLess(os.path.getsize(gif), 1_500_000, gif)

    def test_no_capture_holds_a_private_path_or_name(self):
        for cast in glob.glob(REAL + "/*.cast"):
            with open(cast, encoding="utf-8") as f:
                lines = [json.loads(line) for line in f]
            text = "".join(e[2] for e in lines[1:])
            text = re.sub(r"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\))", "", text)
            found = PRIVATE.search(text) or PRIVATE.search(json.dumps(lines[0]))
            self.assertIsNone(found, "%s: %r" % (cast, found and text[max(0, found.start() - 40):found.end() + 40]))

    def test_no_wait_is_shortened_between_the_action_and_the_checks_answer(self):
        for gif in glob.glob(REAL + "/*.gif"):
            head = first_line(gif)
            asked, answered = head["action"]
            self.assertLess(asked, answered, gif)
            for wait in head["shortened"]:
                self.assertTrue(wait["to"] <= asked or wait["from"] >= answered, "%s: %s" % (gif, wait))
            # the picture is as long as the session was, less what is listed: nothing else was cut
            self.assertLessEqual(head["start"], asked, gif)
            self.assertGreaterEqual(head["hold"], max(4, len(head["reads"].split()) / 3), gif)
            real = head["end"] - head["start"] - sum(w["to"] - w["from"] for w in head["shortened"]) + head["hold"]
            self.assertAlmostEqual(seconds(gif), real, delta=0.6, msg=gif)

    def test_every_recording_is_on_a_page_with_alt_text_and_its_caption(self):
        for gif in glob.glob(REAL + "/*.gif"):
            name = "real/" + os.path.basename(gif)
            with open(gif[:-4] + ".cast", encoding="utf-8") as f:
                head = json.loads(f.readline())
            shown = [t for _, t in pages() if name in t]
            self.assertTrue(shown, name + " is on no page")
            for text in shown:
                after = text[text.index(name):][:900]
                self.assertRegex(after, r'alt="[^"]{40,}"')
                number = re.search(r"\d+(\.\d+)+", head["tool_version"]).group(0)
                speed = "waiting for the model shortened" if head["shortened"] else "real speed"
                for part in (head["tool"], number, "real session, " + speed):
                    self.assertIn(part, after, name)


if __name__ == "__main__":
    unittest.main()
