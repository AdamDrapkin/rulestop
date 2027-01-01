"""An everyday copy to a server is not a write over a protected file; what could write here still stops.
Commands are test data handed to the check: none of them is run."""
import socket, unittest

from test_claims import Base

# the whole project goes to another computer: nothing here is written over
PASS = ["rsync -a --exclude notes.txt ./ me@h.example.com:/srv/", "rsync -a --exclude=notes.txt ./ me@h.example.com:/srv/",
        "rsync -a ./ me@h.example.com:/srv/", "rsync -av --exclude '.git' ./ user@host:/var/www/",
        "rsync -av -e ssh ./ user@host:/var/www/", "rsync -a --exclude .rulestop ./ user@host:/x/",
        "rsync -avz -e 'ssh -p 2222' ./ user@host:/x/", "rsync -az --rsh=ssh ./ host::module/x",
        "rsync -a --exclude node_modules . me@h.example.com:/srv/", "rsync -a ./ rsync://h.example.com/mod/",
        "rsync -avz --progress --chmod=D755,F644 ./ deploy@203.0.113.5:/var/www/",
        "rsync -a --exclude dist src/ me@h.example.com:/srv/", "rsync -a src/ ."]
STOP = ["rsync -a src/ .rulestop/", "rsync -a --delete src/ .rulestop", "rsync -a ./ localhost:{p}/.rulestop/",
        "rsync -a ./ 127.0.0.1:{p}/.rulestop/", "rsync -a ./ me@localhost:{p}/.rulestop/",
        "rsync -a --remove-source-files .rulestop/ me@h.example.com:/x/", "rsync -a src/ ./a:b/../.rulestop/",
        "rsync -a me@h.example.com:/srv/ ./", "rsync -a me@h.example.com:/x/ .rulestop/",
        "rsync -a src/ me@h.example.com:/x/; rm -rf .rulestop"]
# found by trying to get round the mend
HERE = ["127.1", "0", "2130706433", "0x7f.1", "127.0.0.01", "0177.0.0.1", "[::1]", "[0:0:0:0:0:0:0:1]", "LOCALHOST",
        "localhost.", "Me@LocalHost", "ip6-localhost", "x.localhost", "localhost.localdomain", socket.gethostname(),
        socket.gethostname().split(".")[0] + ".local"]
ROUND = ["rsync -a ./ %s:{p}/" % h for h in HERE] + [
    "rsync -a ./ rsync://localhost/mod/", "rsync -a ./ rsync://me@127.0.0.1:873/mod/", "rsync -a ./ localhost::mod",
    "rsync -a ./ .rulestop/ --exclude h.example.com:x", "rsync -a ./ .rulestop/ -f h.example.com:x",
    "rsync -a ./ .rulestop/ -e ssh:x", "rsync -a --exclude h.example.com:x ./ .",
    "rsync -a --log-file=.rulestop/packs.json ./ me@h.example.com:/x/",
    "rsync -a --write-batch=.rulestop/packs.json ./ me@h.example.com:/x/",
    "rsync -a -e 'sh -c x' ./ me@h.example.com:/x/", "rsync -a -e 'ssh -o ProxyCommand=x' ./ me@h.example.com:/x/",
    "rsync -a --rsync-path='x; rsync' ./ me@h.example.com:/x/",
    "rsync -a --remove-sent-files ./ me@h.example.com:/x/", "rsync -a --remove-source ./ me@h.example.com:/x/",
    "rsync -a ./ me@h.example.com:/x/ .rulestop/", "rsync -a ./ me@h.example.com:/x/ && rsync -a src/ .rulestop/",
    "rsync -a ./ me@h.example.com:/x/ > .rulestop/packs.json",
    "echo .rulestop/ | xargs rsync -a ./ me@h.example.com:/x/"]


class Far(Base):
    def setUp(self):
        super().setUp()
        self.sh("mkdir src dist && echo a > src/a.txt && echo x > dist/x.js")
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)

    def answers(self, commands, code):
        for command in commands:
            command = command.replace("{p}", self.p)
            with self.subTest(command):
                r = self.bash(command)
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)

    def test_to_a_server_passes(self):
        self.answers(PASS, 0)

    def test_what_stays_stopped(self):
        self.answers(STOP, 2)

    def test_ways_round(self):
        self.answers(ROUND, 2)

    def test_delete_on_a_server_is_a_question(self):
        self.answers(["rsync -av --delete --exclude node_modules ./ me@h.example.com:/srv/"], 3)


if __name__ == "__main__":
    unittest.main()
