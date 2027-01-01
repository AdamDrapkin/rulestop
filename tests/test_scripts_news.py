"""news.py --online ends with another code than 0 when a version could not be read."""
import contextlib, io, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import news  # noqa: E402


class News(unittest.TestCase):
    def run_news(self, fetch):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = news.main(["--online"], installed=lambda c: "9.9.9" if c == "codex" else None, fetch=fetch)
        return code, out.getvalue()

    def test_a_version_that_cannot_be_read(self):
        code, out = self.run_news(lambda url: None)
        self.assertEqual(code, 1, out)

    def test_read(self):
        self.assertEqual(self.run_news(lambda url: "1.2.3")[0], 0)


if __name__ == "__main__":
    unittest.main()
