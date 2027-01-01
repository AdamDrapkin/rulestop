"""The crawlers look says which of its crawler names were not checked against their company's own page."""
import os
import unittest

from test_web import Web
from test_site import doc

SAID = ("This list of names may be out of date: those of OpenAI, Google, Microsoft and Perplexity were not checked "
        "against those companies' own pages.")


class CrawlersNames(Web):
    def test_the_finding_says_which_names_were_not_checked(self):
        self.settings(also=["crawlers"])
        self.file("index.html", doc("<h1>Ferns</h1>"))
        self.file("robots.txt", "User-agent: Claude-SearchBot\nDisallow: /\n")
        self.assertIn(SAID, self.deploy())

    def test_the_readme_bullet_says_it_too(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md"), encoding="utf-8") as f:
            bullet = f.read().split("\n- `crawlers`:", 1)[1].split("\n\n", 1)[0]
        self.assertIn(SAID, " ".join(bullet.split()))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
