"""The files a site will serve, read before a deploy and on asking. Every key is made up and put together here; no
deploy is run: the commands are only handed to the check."""
import base64, json, os, re, subprocess, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT, Base

SERVED = os.path.join(ROOT, "packs", "safety", "served.py")
AWS = "AKIA" + "Q7" * 8
BODY = "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7" + "aB3d" * 4
PEM = "-----BEGIN PRIVATE" + " KEY-----\n" + BODY + "\n-----END PRIVATE" + " KEY-----\n"
KEYS = [AWS, "ghp_" + "a1B2" * 9, "sk-ant-api03-" + "aB3d" * 10, "sk_live_" + "a1B2" * 6, "AIza" + "a1B2c" * 7,
        "xoxb-" + "1234567890-" * 2 + "abcdEFGH", "GOCSPX-" + "a1B2" * 7, "SG." + "a1" * 11 + "." + "b2C" * 14 + "d", "npm_" + "a1B2" * 9,
        "glpat-" + "a1B2" * 5, "hf_" + "aB" * 17, "whsec_" + "a1B2" * 8, "https://hooks.slack.com/services/T0A1/B0C2/" + "a1B2" * 6,
        "123456789:AA" + "a1B" * 11, "SK" + "0a1b" * 8, "sb_secret_" + "a1B2" * 6, "ASIA" + "Q7" * 8, "doo_v1_" + "0a1b" * 16, "sk-" + "0a1b" * 8]


class Served(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        self.set(served_folders=["dist"])
        self.write("dist/index.html", "<!doctype html><title>Sage</title><p>Ferns</p>")

    def set(self, **values):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["safety"].update(values)
        self.put(path, json.dumps(d))

    def write(self, name, body):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(body if isinstance(body, bytes) else body.encode())

    def ask(self, *args):
        r = subprocess.run([sys.executable, "-B", SERVED] + list(args), cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r

    DEPLOY = "netlify deploy --prod --dir dist"

    def test_off_until_a_folder_is_named(self):
        self.write("dist/app.js", 'k="%s"' % AWS)
        self.set(served_folders=[])
        self.assertAllowed(self.bash(self.DEPLOY))

    def test_every_known_key_shape_is_found_and_never_shown(self):
        for key in KEYS:
            for text in ('const k="%s";' % key, "a\\n%s\\nb" % key, "KEY=%s" % key):       # also after a written-out line break
                with self.subTest(text[:24]):
                    self.write("dist/app.js", text)
                    r = self.ask("dist")
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertIn("dist/app.js", r.stdout)
                    self.assertNotIn(key, r.stdout)
        r = self.bash(self.DEPLOY)
        self.assertRefused(r, "safety/served")
        self.assertNotIn(KEYS[-1], r.stderr)

    def test_every_shape_the_repository_knows_has_its_quick_word(self):
        sys.path[:0] = [os.path.dirname(SERVED)]
        import served
        self.assertEqual([what for what, _, hints in served.shapes() if hints is None], [],
                         "a shape is new or was changed: give it a line in HINTS in served.py (it is found all the same, slowly)")
        # and without its line it is still found
        known = [(w, p, None) for w, p, h in served.shapes() if h != ("PRIVATE KEY",)]
        for key in KEYS:
            self.assertTrue(served.keys("x\\n%s;" % key, known), key[:6])

    def found(self, name, body, word):
        self.write(name, body)
        r = self.ask("dist")
        self.assertEqual(r.returncode, 1, "%s: %s" % (name, r.stdout))
        self.assertIn(word, r.stdout)
        os.remove(os.path.join(self.p, name))
        return r

    def test_private_keys(self):
        for body in (PEM, json.dumps({"private_key": PEM}), PEM.replace("PRIVATE", "RSA PRIVATE").replace(
                "KEY-----\nMII", "KEY-----\nProc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,00\n\nMII"),
                "PuTTY-User-Key-File-3: ssh-ed25519\nPrivate-Lines: 1\nAAAA\n"):
            self.found("dist/deep/er/id.txt", body, "a private key")

    def test_settings_files(self):
        for name in (".env", ".env.local", ".env.production", "prod.env"):
            self.found("dist/" + name, "COLOUR=red\n", "(.env)")

    def test_source_maps(self):
        def made(**more):
            return json.dumps(dict({"version": 3, "sources": ["src/a.js"], "sourcesContent": ["let a"], "mappings": ""}, **more))
        self.found("dist/a.js.map", made(sourcesContent=["// setup\n" + "ghp_" + "a1B2" * 9]), "a repository token")
        self.found("dist/a.js.map", made(sourcesContent=["x", PEM]), "a private key")
        self.found("dist/a.js.map", made(sources=["webpack:///./.env?abcd"]), "a source map made from a settings file (.env)")
        self.found("dist/a.js.map", made(sources=["/home/alice/shop/a.js"]), "home folder")
        self.found("dist/a.js.map", made(sourceRoot="/home/alice/shop/"), "home folder")
        inside = base64.b64encode(made(sourcesContent=[AWS]).encode()).decode()
        self.found("dist/a.js", "let a\n//# sourceMappingURL=data:application/json;charset=utf-8;base64," + inside, "in the source map inside it")

    def test_home_folders(self):
        for body in ('"/Users/alice/shop/src/a.js"', "C:\\Users\\alice\\shop\\a.js", '"C:\\\\Users\\\\alice\\\\shop"', "file:///home/alice/x.html",
                     "at /home/alice/shop/node_modules/x/y.js", "\ufeffC:/Users/alice/x"):
            r = self.found("dist/a.js", body, "home folder")
            self.assertNotIn("alice", r.stdout)
        self.found("dist/photo.png", b"\x89PNG\r\n\x00\x00/Users/alice/Desktop/pot.psd\x00", "home folder")
        was, self.env = self.env, dict(self.env, HOME="/srv/people/alice")
        self.found("dist/a.js", 'root="/srv/people/alice/shop"', "home folder")
        self.env = was

    def test_utf16(self):
        self.found("dist/a.txt", ("k=" + AWS).encode("utf-16"), "an access key id")

    def test_a_listed_one_is_let_through_and_only_that(self):
        self.write("dist/docs.html", "<code>%s</code>" % AWS)
        mark = re.search(r"\(mark (\w+)\)", self.ask("dist").stdout).group(1)
        self.assertRefused(self.bash(self.DEPLOY), mark)
        self.set(served_allowed=[mark])
        self.assertAllowed(self.bash(self.DEPLOY))
        self.assertIn("1 on your list let through", self.ask().stdout)
        self.write("dist/docs.html", "<code>%s</code>" % ("AKIA" + "Q8" * 8))
        self.assertRefused(self.bash(self.DEPLOY), "safety/served")

    def test_what_is_not_read_is_named(self):
        self.write("dist/huge.js", b"x" * (11 * 1024 * 1024))
        self.assertIn("NOT READ dist/huge.js: too large, 11 MB", self.ask("dist").stdout)
        self.assertEqual(self.ask("--max-mb", "20", "dist").stdout.count("NOT READ"), 0)
        r = self.bash(self.DEPLOY)
        self.assertAllowed(r)
        self.assertIn("dist/huge.js (too large, 11 MB)", r.stdout)

    @unittest.skipIf(os.name == "nt", "Windows has no pipes in a folder, and links need rights")
    def test_links_and_pipes_are_named(self):
        self.write("else/where.txt", "x")
        os.symlink(os.path.join(self.p, "else"), os.path.join(self.p, "dist", "linked"))
        os.symlink("nowhere", os.path.join(self.p, "dist", "lost.txt"))
        os.mkfifo(os.path.join(self.p, "dist", "pipe"))
        said = self.ask("dist").stdout
        for name in ("linked", "lost.txt", "pipe"):
            self.assertIn("NOT READ dist/" + name, said)

    def test_a_packed_file_is_named_unless_its_unpacked_one_is_there(self):
        self.write("dist/index.html.gz", b"\x1f\x8b")
        self.write("dist/all.zip", b"PK")
        said = self.ask("dist").stdout
        self.assertIn("NOT READ dist/all.zip: packed", said)
        self.assertNotIn("index.html.gz", said)

    def test_when_the_time_is_over_the_rest_is_named(self):
        self.write("dist/a.png", b"x")
        code = ("import sys; sys.path.insert(0, %r); import served\n"
                "g = served.look(['dist'], seconds=1e-9); print(g['read'], sorted(n for n, w in g['unread'] if 'time' in w))" % os.path.dirname(SERVED))
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "0 ['dist/a.png', 'dist/index.html']", r.stderr)

    def test_a_folder_that_is_not_there_is_said(self):
        self.set(served_folders=["out"])
        r = self.bash(self.DEPLOY)
        self.assertAllowed(r)
        self.assertIn("the folder out is not there", r.stdout)
        self.assertEqual(self.ask().returncode, 2)

    def test_a_build_in_the_same_line_cannot_be_read_before(self):
        self.write("package.json", '{"scripts": {"deploy": "npm run build && netlify deploy --prod", "build": "vite build"}}')
        for cmd in ("npm run build && netlify deploy --prod", "npm run deploy", "hugo && netlify deploy --prod", "netlify deploy --build --prod"):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "also builds what it deploys")

    def test_a_folder_called_build_is_no_build(self):
        self.write("build/a.html", "x")
        self.set(served_folders=["build"])
        for cmd in ("netlify deploy --prod --dir build", "npx netlify deploy --dir build", "vercel build --prod", "vercel deploy ./build",
                    "cp a.txt build && netlify deploy --prod", "firebase deploy --only hosting", "cd build && vercel --prod"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))
        self.write("build/b.html", AWS)
        self.assertRefused(self.bash("netlify deploy --prod --dir build"), "an access key id")

    def test_a_connected_deploy_tool_and_other_programs(self):
        self.write("dist/a.js", AWS)
        self.assertRefused(self.hook("mcp__host__deploy_site", {"site": "sage"}), "safety/served")
        for cmd in ("vercel --prod", "firebase deploy", "wrangler deploy", "cd dist && netlify deploy --prod"):
            self.assertRefused(self.bash(cmd), "safety/served")

    # what ordinary builds hold; none of it may be found
    ORDINARY = {
        "about.html": '<a href="/home/about/">About</a> <img src="/home/assets/app.js">', "lib.js": 'var h="-----BEGIN PRIVATE KEY-----\\n"+b+"\\n-----END PRIVATE KEY-----"',
        "jose.js": 'if(p.indexOf("-----BEGIN RSA PRIVATE KEY-----")!==0)throw 1', "spin.css": ".sk-folding-cube-container-wrapper-inner-element{color:red}.sk-circle-fade-dot-2-of-12-in-the-row-again{top:1px}.sk-LoadingSpinner_wrapper__2kP9x-inner{}",
        "sri.html": '<script integrity="sha384-oqVuAfXRKap7fdgcCY5uykM6+R9GqQ8K/uxy9rx7HNQlGYl1kPzQho1wx4JwY8wC"></script>',
        "fb.js": '{apiKey:"%s",authDomain:"sage.firebaseapp.com"}' % KEYS[4], "map.html": '<script src="https://maps.googleapis.com/maps/api/js?key=%s"></script>' % KEYS[4],
        "aws.html": "<code>AKIAIOSFODNN7EXAMPLE</code>", ".env.example": "API_KEY=\nCOLOUR=red\n", "paths.html": "<code>/Users/username/project</code> C:\\Users\\you\\x",
        "ci.js": '"/home/runner/work/sage/sage/node_modules/x"', "api.js": 'fetch("/api/Users/42/orders");fetch("/users/anna/")', "env.js": "process.env.TOKEN;import.meta.env",
        "hash.a1b2c3d4e5f6a7b8.js": "a='d41d8cd98f00b204e9800998ecf8427e'", "ids.json": '{"id":"550e8400-e29b-41d4-a716-446655440000","SKU":"SK0000123"}',
        "pic.svg": '<image href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"/>',
        "pub.pem": "-----BEGIN PUBLIC KEY-----\nMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE\n", "a.js.map": '{"version":3,"sources":["webpack:///./src/home/a.js","../../src/env.ts"],"sourcesContent":["go(\\"/home/shop/src/\\")"]}',
        "token.js": 'const token="next-page-token-placeholder";t.password="Enter your password"', "pk.js": 'Stripe("pk_live_%s")' % ("a1B2" * 6),
        "font.woff2": bytes(range(256)) * 40, "time.html": "Open 08:30:AAA batteries 12345678:AAA", "empty.env": "", "sitemap.xml": "<loc>https://sage.example/home/shop/src/</loc>"}

    def test_ordinary_files_are_not_found(self):
        self.assertGreaterEqual(len(self.ORDINARY), 20)
        for name, body in self.ORDINARY.items():
            self.write("dist/" + name, body)
        r = self.ask("dist")
        self.assertEqual((r.returncode, "found" in r.stdout.replace("Nothing found", "")), (0, False), r.stdout)
        self.assertAllowed(self.bash(self.DEPLOY))

    def test_ordinary_actions_pass_with_a_key_lying_in_the_folder(self):
        self.write("dist/app.js", 'k="%s"' % AWS)
        lines = ["ls dist", "npm run build", "npm test", "git status", "git add src", "npx vite build", "npm run dev", "python3 -m http.server -d dist",
                 "netlify status", "netlify deploy --help", "vercel ls", "vercel logs", "firebase emulators:start", "wrangler dev", "rm -rf dist",
                 "du -sh dist", "netlify dev", "git log --grep deploy", "echo netlify deploy", "cat deploy.md", "vercel env ls", "fly status",
                 'python3 "%s" dist' % SERVED]
        self.assertGreaterEqual(len(lines), 20)
        self.assertEqual([c for c in lines if self.bash(c).returncode], [])
        self.assertAllowed(self.hook("mcp__host__get_deploy_logs", {"site": "sage"}))
# rulestop: whole
