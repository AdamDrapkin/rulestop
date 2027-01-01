"""An order that setup.py would skip without a word is refused, and nothing is written."""
import unittest

from test_start import Start, files


class Orders(Start):
    def test_two_orders_of_which_one_would_be_skipped_change_nothing(self):
        for args in (("--pack", "safety", "--role", "all"), ("--roles", "--pack", "safety"), ("--roles", "--role", "lead"),
                     ("--packs", "--pack", "safety"), ("--try-check", "x", "--pack", "safety"), ("--forget", "--pack", "safety"),
                     ("--role", "lead", "--remove-roles"), ("--forget", "--role", "lead"),
                     ("--remove-git-hooks", "--pack", "safety"), ("--tool", "mcp__a__b=sends", "--pack", "safety"),
                     ("--connections", "mcp__a__b", "--pack", "safety")):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 2, "%s %s" % (args, r.stdout))
            self.assertIn("Nothing was changed", r.stdout)
            self.assertIn("Run each on its own", r.stdout)
            self.assertEqual(files(self.p), {}, args)

    def test_each_alone_still_works(self):
        for args in (("--roles",), ("--packs",), ("--role", "lead", "--role", "checker"), ("--forget",)):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, "%s %s" % (args, r.stdout + r.stderr))


if __name__ == "__main__":
    unittest.main()
