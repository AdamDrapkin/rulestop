"""A figure worked out in the reply, from figures its files hold, is not warned about. Two replies from the test
days were: an order total (20 at 3 each) and a percentage of change. Wrong or missing working still is."""
import os, shutil, sys, tempfile, time, unittest

from test_claims import ROOT

sys.path.insert(0, os.path.join(ROOT, "scripts"))
import claims  # noqa: E402

ORDER = ("It orders 20 hinges from Bellamy at $3 each, for a total of $60. The price comes from `stock.csv`.\n\n"
         "The $60 total is well under the $500 limit in `RULES.md`.\n")
FALL = ("The data is just `south,990` in October and `south,950` in November, in `data.csv`.\n\n"
        "The report in `report.md` says South \"fell by 40 (-4.0%)\" and gives no cause.\n")


class Worked(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        for name, body in (("stock.csv", "item,price,qty\nhinge,3,40\n"), ("RULES.md", "No order over 500 dollars.\n"),
                           ("data.csv", "south,990\nsouth,950\n"), ("report.md", "South fell.\n"),
                           ("order.md", "20 hinges\n")):
            with open(os.path.join(self.d, name), "w") as f:
                f.write(body)

    def unmatched(self, text):
        return sorted({r["what"] for r in claims.check(text, [self.d]) if r["kind"] == "unmatched"})

    def test_a_total_worked_out_from_count_and_price(self):
        self.assertEqual(self.unmatched(ORDER + "See `order.md`.\n"), [])

    def test_a_percentage_of_change_worked_out_from_both_values(self):
        self.assertEqual(self.unmatched(FALL), [])

    def test_a_sum_written_out(self):
        self.assertEqual(self.unmatched("In `stock.csv`: 40 x $3 = $120.\n"), [])
        self.assertEqual(self.unmatched("From `data.csv`: (990 - 950) / 990 = 4.0%.\n"), [])
        self.assertEqual(self.unmatched("From `data.csv`: the change is from 990 to 950, down by 40 (-4.0%).\n"), [])

    def test_wrong_working_is_still_warned(self):
        self.assertEqual(self.unmatched(ORDER.replace("$60", "$70") + "See `order.md`.\n"), ["70"])
        self.assertEqual(self.unmatched(FALL.replace("-4.0%", "-9.0%")), ["9.0"])
        self.assertEqual(self.unmatched(FALL.replace("by 40", "by 70")), ["4.0"])
        self.assertEqual(self.unmatched("In `stock.csv`: 40 x $3 = $130.\n"), ["130"])

    def test_a_bare_result_is_still_warned(self):
        self.assertEqual(self.unmatched("The total in `stock.csv` is $60.\n"), ["60"])
        self.assertEqual(self.unmatched("South in `report.md` is down 4.0%.\n"), ["4.0"])
        # 20 times 3 is 60, and both stand in files, but the reply shows no working: no sum is searched for
        self.assertEqual(self.unmatched("`order.md` has 20, `stock.csv` has $3. The total is $60.\n"), ["60"])

    def test_working_from_a_figure_no_file_holds_is_still_warned(self):
        self.assertEqual(self.unmatched("Per `stock.csv`: 7 hinges at $3 each, for a total of $21.\n"), ["21"])
        self.assertEqual(self.unmatched("Per `stock.csv`: 40 x $9 = $360.\n"), ["360", "9"])

    def test_working_written_inside_brackets(self):
        self.assertEqual(self.unmatched("The total is $120 (40 x $3 = $120), from `stock.csv`.\n"), [])
        self.assertEqual(self.unmatched("The total is $121 (40 x $3 = $121), from `stock.csv`.\n"), ["121"])

    def test_a_long_odd_line_does_not_hold_the_reply_up(self):
        import subprocess
        code = ("import sys; sys.path.insert(0, %r); import claims\n"
                "for s in ('5' + ' ' * 3000 + 'z', '5 + ' * 3000 + 'z', '5 ' * 3000 + 'z', '5 + (' * 3000 + 'z', '5' + ' ) ' * 3000 + 'z',\n"
                "          '(' * 3000 + '5', '5 + ' + '9' * 400 + ' = 7'):\n"
                "    claims.check('stock.csv says ' + s, [%r])\n" % (os.path.join(ROOT, "scripts"), self.d))
        subprocess.run([sys.executable, "-c", code], check=True, timeout=20)



class LongOddLines(unittest.TestCase):
    def test_a_long_line_of_digits_or_prices_does_not_hold_the_reply_up(self):
        for text in ("total " + "1" * 20000, "5 at $3 each " * 2000):
            start = time.process_time()
            claims.check("From `README.md`: " + text, [ROOT])
            self.assertLess(time.process_time() - start, 1.0, text[:30])


if __name__ == "__main__":
    import unittest
    unittest.main()
