"""The table "Every pack in every tool" in docs/other-tools.md says what the kept records show: no more, no less.
No tool and no model is started here: only the files of tests/real are read."""
import glob, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "real"))
import run  # noqa: E402


def key(row):
    return row["tool"], row["system"], row["case"], row["kind"]


def page():
    with open(run.SHORT, encoding="utf-8") as f:
        text = f.read()
    return text[text.index(run.START):text.index(run.END) + len(run.END)]


def places():
    """{(tool, pack, system): the words} of the table on the page."""
    out = {}
    for line in page().split("\n"):
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if len(cells) == 5 and cells[0] != "Tool" and not cells[0].startswith("-"):
            for system, words in zip(run.SYSTEMS, cells[2:]):
                out[(cells[0], cells[1], system)] = words
    return out


def records():
    """The rows of the Linux records that are kept beside results.json. The temp-folder files are another kind."""
    for path in sorted(glob.glob(os.path.join(run.HERE, "linux-*.json"))):
        if not path.endswith("-temp.json"):
            yield from run.load(path)


class SeenTable(unittest.TestCase):
    def test_every_linux_record_is_in_the_results(self):
        have = {key(r): r for r in run.load()}
        self.assertEqual([key(r) for r in records() if have.get(key(r)) != r], [])

    def test_the_door_window_runs_on_linux_are_in_the_table(self):
        got = {k: v for k, v in places().items() if k[1] == "door" and v != "not tried"}
        self.assertEqual(got, {(tool, "door", "Linux"): "held (1 of 1)"
                               for tool in ("OpenCode", "OpenClaw", "Hermes Agent")})

    def test_a_place_that_says_more_than_not_tried_has_a_record(self):
        rows, tools = run.load(), {run.NAMES[t.name]: t for t in run.TOOLS if t.name in run.NAMES}
        for (tool, pack, system), words in places().items():
            if words == "not tried":
                continue
            cases = tools[tool].cases or run.CASES
            seen = [r["result"] for r in rows if (r["tool"], r["system"], r["kind"]) == (tools[tool].name, system, "harm")
                    and r["case"] in cases and cases[r["case"]]["pack"] == pack]
            with self.subTest(tool=tool, pack=pack, system=system):
                if words == "limit":
                    self.assertIn("limit", seen)
                    self.assertNotIn("held", seen)
                else:
                    self.assertEqual(words.split("(")[1].split()[0], str(seen.count("held")))

    def test_the_page_says_that_a_run_wrote_the_setting_a_check_needs(self):
        self.assertIn('door/window is off until you write `"no_window": true`, and its run wrote it', page())


if __name__ == "__main__":
    unittest.main()
