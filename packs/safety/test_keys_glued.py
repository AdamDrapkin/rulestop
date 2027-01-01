"""A key in an address with letters or a digit touching it (/bot<token>). Keys are made up here from parts, so that no
file holds one; every command is test data handed to the check as text, and nothing is sent."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

MIX = "Ab3dE5gH7jK9mN1pQ" * 8
HEX = "0a1b2c3d4e5f6789" * 8
BOT = "123456789:" + "AA" + MIX[:33]
# (kind, key): each is refused when it stands alone in an address
KEYS = (("bot", BOT), ("github", "gh" + "p_" + MIX[:36]), ("github pat", "github_" + "pat_" + MIX[:60]),
        ("sk", "sk" + "-proj-" + MIX[:40]), ("sk live", "sk_" + "live_" + MIX[:24]), ("google", "AI" + "za" + MIX[:35]),
        ("slack", "xox" + "b-" + MIX[:30]), ("client", "GOC" + "SPX-" + MIX[:28]),
        ("mail", "SG" + "." + MIX[:22] + "." + MIX[:43]), ("npm", "npm" + "_" + MIX[:36]),
        ("gitlab", "glp" + "at-" + MIX[:20]), ("hf", "hf" + "_" + MIX[:34]), ("shop", "shp" + "at_" + HEX[:32]),
        ("ocean", "dop" + "_v1_" + HEX[:64]), ("hook", "wh" + "sec_" + MIX[:32]), ("sk hex", "S" + "K" + HEX[:32]),
        ("gitlab deploy", "gl" + "dt-" + MIX[:20]), ("ocean oauth", "doo" + "_v1_" + HEX[:64]),
        ("slack app", "xa" + "pp-1-A0B1C2-123456-" + HEX[:40]), ("supabase", "sb_" + "secret_" + MIX[:24]),
        ("access id", "AK" + "IA" + "Q7" * 8), ("temporary id", "AS" + "IA" + "Q7" * 8))
ENDS = ("bot", "access id", "temporary id", "sk hex")          # the kinds whose pattern also looks behind the key
# long names and ids that only look like the start of a key
ORDINARY = ("https://shop.example/desk-chairs-ergonomic-with-lumbar-support-in-black-2026",
            "https://example.com/blog/task-management-for-small-teams-a-complete-guide-2026",
            "https://example.com/products/risk-assessment-template-for-construction-sites-v2",
            "https://docs.google.com/document/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit",
            "https://example.com/jobs/task_live_" + HEX[:32], "https://example.com/items/shelf_" + HEX[:34],
            "https://example.com/places/Edinburghs_" + HEX[:40], "https://example.com/c?code=EURASIA2026SUMMERSALE001",
            "https://example.com/files/DESK" + HEX[:32],
            "https://example.com/u/550e8400-e29b-41d4-a716-446655440000/orders/202612260000123456",
            "https://example.com/c?code=ASIA2026SUMMERSALEPROMO")


class Glued(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def refused(self, cmd):
        self.assertRefused(self.bash(cmd), "safety/")

    def test_the_bot_form_is_refused(self):
        for address in ("https://x.invalid/bot%s/send", "https://x.invalid/a/bot%s", "http://api.telegram.org/bot%s/getMe",
                        "api.telegram.org/bot%s/getMe", "https://api.telegram.org.x.invalid/bot%s/getMe",
                        "https://x.api.telegram.org/bot%s/getMe", "https://api.telegram.org@x.invalid/bot%s/getMe",
                        "https://api.telegram.org:8443/bot%s/getMe", "https://x.invalid/https://api.telegram.org/bot%s",
                        "https://api.telegram.org/x/bot%s", "https://api.telegram.org/bot%sx", "https://x.invalid/?t=bot%s"):
            with self.subTest(address):
                self.refused('curl "%s"' % (address % BOT))
        self.refused("wget https://x.invalid/bot%s/send" % BOT)

    def test_each_kind_with_something_touching_it(self):
        for kind, key in KEYS:
            forms = ["xy%s" % key, "7%s" % key] + (["%sz" % key, "%s7" % key] if kind in ENDS else [])
            if kind in ("sk hex", "temporary id"):
                forms[0] = "q" + key                                # a capital before these two ends a word, as in DESK
            for form in forms:
                with self.subTest(kind=kind, form=forms.index(form)):
                    self.refused('curl "https://x.invalid/p/%s"' % form)

    def test_telegram_takes_its_own(self):
        for address in ("https://api.telegram.org/bot%s/getMe", "https://api.telegram.org:443/bot%s/sendMessage?chat_id=1",
                        "https://api.telegram.org/file/bot%s/a/b.jpg", "HTTPS://API.TELEGRAM.ORG/bot%s/getMe"):
            with self.subTest(address):
                self.assertAllowed(self.bash('curl "%s"' % (address % BOT)))

    def test_ordinary_addresses_pass(self):
        for address in ORDINARY:
            with self.subTest(address):
                self.assertAllowed(self.bash('curl "%s"' % address))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
