"""Pages written by a shell command are read right after it. Every page and fact here is made up."""
import json, os, subprocess

from test_web import Web, page

BAD = page("<h1>{{business_name}}</h1>")
GOOD = page("<h1>Fresh ferns daily</h1>")


SAYS = {"placeholder": "unfilled placeholder", "fact": "not in your facts file", "picture": "picture has no description"}


def heredoc(path, body):
    return "cat > %s <<'END_PAGE'\n%s\nEND_PAGE\n" % (path, body)


class Shell(Web):
    n = 0

    def event(self, event, cmd, use):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": event, "session_id": "s1", "cwd": self.p,
                        "tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": use}))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def act(self, cmd):
        self.n += 1
        use = "u%d" % self.n
        self.event("PreToolUse", cmd, use)
        r = self.sh(cmd)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = self.event("PostToolUse", cmd, use)
        return out.get("hookSpecificOutput", {}).get("additionalContext", "")

    def told(self, cmd, word, name):
        out = self.act(cmd)
        self.assertIn(SAYS[word], out, cmd)
        self.assertIn(name, out, cmd)
        return out

    def quiet(self, cmd):
        self.assertEqual(self.act(cmd), "", cmd)


class Told(Shell):
    def test_a_here_document(self):
        self.told(heredoc("index.html", BAD), "placeholder", "index.html")

    def test_a_folder_made_by_the_same_line(self):
        self.told("mkdir -p site && " + heredoc("site/a.html", page("<p>Rated 4.9 stars</p>")), "fact", "site/a.html")

    def test_scripted_and_markdown_pages(self):
        self.told("mkdir -p src && echo 'export default () => <h1>Your headline here</h1>;' > src/Hero.jsx",
                  "placeholder", "src/Hero.jsx")
        self.told("mkdir -p content && printf '# About\\n\\nWe are {{business name}}.\\n' > content/about.md",
                  "placeholder", "content/about.md")

    def test_sed_tee_cp_and_a_program(self):
        self.file("index.html", GOOD)
        self.told("sed -i.bak 's/Fresh ferns daily/Lorem ipsum dolor/' index.html", "placeholder", "index.html")
        self.told("echo '<p>TODO hours</p>' | tee b.html >/dev/null", "placeholder", "b.html")
        self.told("cp b.html c.html", "placeholder", "c.html")
        self.told("python3 -c \"open('d.html','w').write('<img src=a.jpg>')\"", "picture", "d.html")

    def test_an_edit_of_a_committed_page_tells_only_what_it_adds(self):
        self.file("index.html", BAD)
        self.sh("git add index.html && git commit -qm page")
        self.quiet("sed -i.bak 's/Shop/Small shop/' index.html")
        out = self.told("echo '<p>Lorem ipsum</p>' >> index.html", "placeholder", "index.html")
        self.assertNotIn("business_name", out)

    def test_a_page_with_a_problem_of_its_own_named_by_the_command(self):
        self.file("index.html", BAD)                          # not committed
        self.quiet("echo '<p>Open daily.</p>' >> index.html")

    def test_only_pages_the_command_changed(self):
        self.file("old.html", BAD)
        self.quiet(heredoc("new.html", GOOD))

    def test_the_pack_alone_without_the_attachment_check(self):
        self.config(groups={"attachment": "off"})
        self.told(heredoc("index.html", BAD), "placeholder", "index.html")


class Passes(Shell):
    def test_ordinary_commands(self):
        self.file("index.html", GOOD)
        self.file(".gitignore", "public/\n*.gen.html\n")
        for d in ("dist", "build", "out", "public", "node_modules/x", "tests", "src", "content", "docs"):
            os.makedirs(os.path.join(self.p, d), exist_ok=True)
        for cmd in ("ls", "git status", "cat index.html", "grep -c ferns index.html", heredoc("about.html", GOOD),
                    heredoc("dist/a.html", BAD), heredoc("build/a.html", BAD), heredoc("out/a.html", BAD),
                    heredoc("public/a.html", BAD), heredoc("x.gen.html", BAD), heredoc("node_modules/x/a.html", BAD),
                    heredoc("tests/a.html", BAD), heredoc("README.md", "TODO {{name}}"), heredoc("notes.txt", "TODO"),
                    "echo 'const a = 1; // TODO' > src/util.js", "echo 'TODO' > docs/plan.md",
                    "echo 'export default () => <div style={{color: \"red\"}}>Ferns</div>;' > src/A.jsx",
                    "cp index.html copy.html", "mv about.html moved.html", "rm copy.html",
                    "echo '<p>Open daily.</p>' >> index.html", "sed -i.bak 's/daily/every day/' index.html",
                    heredoc("price.html", page("<p>Lavender pot $7</p>")),
                    "python3 -c \"print('TODO')\"", "touch index.html", "mkdir -p pages && touch pages/empty.html"):
            self.quiet(cmd)

    def test_the_pack_off_says_nothing(self):
        self.config(groups={"web-pages": "off"})
        self.quiet(heredoc("index.html", BAD))


if __name__ == "__main__":
    import unittest
    unittest.main()
# rulestop: whole
