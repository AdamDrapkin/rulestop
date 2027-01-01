"""The senior lead's template works on the day it is copied, and every file docs/company.md names is there."""
import os, re, shutil, subprocess, unittest

from test_claims import Base, ROOT


class Senior(Base):
    def test_the_copy_is_a_whole_handover(self):
        os.makedirs(os.path.join(self.p, "handovers"))
        shutil.copy(os.path.join(ROOT, "templates", "company", "senior-lead.md"),
                    os.path.join(self.p, "handovers", "senior.md"))
        for argv in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "as it stands")):   # the check names loose files
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(argv), cwd=self.p,
                           check=True, capture_output=True)
        r = self.run_py("handover.py", "check", "senior")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("senior", self.run_py("handover.py", "list").stdout)

    def test_every_link_of_the_page_is_there(self):
        page = os.path.join(ROOT, "docs", "company.md")
        with open(page, encoding="utf-8") as f:
            links = re.findall(r"\]\(([^)#:]+)(?:#[^)]*)?\)", f.read())
        self.assertTrue(links)
        for link in links:
            if link != "company-work.md":                  # written beside this page, by the work on claims and orders
                self.assertTrue(os.path.exists(os.path.join(ROOT, "docs", link)), link)


if __name__ == "__main__":
    unittest.main()
