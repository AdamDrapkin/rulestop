"""A delete after a cd. Commands are text handed to the check; nothing is run."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class Cd(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def stopped(self, commands, check):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "safety/" + check)

    def passes(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_unknown_folder_refuses_relative_delete(self):
        self.stopped(["cd && rm -rf docs", "cd ~ && rm -rf docs", 'cd "$HOME" && rm -rf docs', 'cd "$HOME/docs" && rm -rf "$PWD"',
                      'cd "$X" && rm -rf build', 'cd "$X"; rm -rf build', 'cd $(cat where) && rm -rf build', 'cd `cat where` && rm x',
                      'pushd "$X" && rm -rf build', "popd && rm -rf build", "cd - && rm -rf build", 'cd "$X" && cd sub && rm -rf build',
                      'cd "$X" && find . -name "*.o" -delete', 'cd "$X" && git clean -fdx', 'cd "$X" && git rm -rf src',
                      'cd "$X" && ls | xargs rm -rf', 'cd "$X" && rm -rf *', 'cd "$X" && rm -rf "$PWD"/build',
                      'cd ~/nowhere-x; cd build || true; rm -rf x', 'cd "$X" || true; rm -rf build', 'if true; then cd "$X"; fi; rm -rf build',
                      'cd .. ; cd nowhere-y; rm -rf x', 'cd ..; test -f z && cd src; rm -rf x', 'true || cd ..; rm -rf x',
                      'eval "cd $X"; rm -rf build', 'bash -c \'cd "$X" && rm -rf build\'', 'cd "$X" && bash -c "rm -rf build"'],
                     "delete-outside")

    def test_followed_or_contained_cd_passes(self):
        self.passes(['cd "$X" && rm -rf %s/build' % self.p, '(cd "$X"); rm -rf build', '(cd .. && ls); rm -rf build',
                     'cd "$X" | cat; rm -rf build', 'cd "$X" && ls; cd %s && rm -rf build' % self.p,
                     'x=$(cd .. && pwd); rm -rf build', "pushd src && popd && rm -rf build", "cd src && cd - && rm -rf build",
                     "cd src || exit 1; rm -rf x", "cd src || { echo no; exit 1; }; rm -rf x", "cd src; rm -rf x",
                     'cd "$X" && ls'])

    def test_message_says_why(self):
        r = self.bash('cd "$X" && rm -rf build')
        self.assertIn("cannot follow", r.stdout + r.stderr)
        self.assertIn("full path", r.stdout + r.stderr)

    def test_everyday_passes(self):
        self.sh("git init -q . 2>/dev/null; mkdir -p build packages/app web api scripts tmp src target dist")
        self.put(os.path.join(self.p, "scripts", "clean.sh"), 'cd "$(dirname "$0")/.." && rm -rf dist\n')
        self.passes(['cd build && rm -rf x', 'cd "$(git rev-parse --show-toplevel)" && rm -rf dist',
                     'cd "$(dirname "$0")" && rm -rf out', 'cd "$(dirname "$0")/.." && rm -rf dist',
                     'cd packages/app && rm -rf node_modules && npm ci', '(cd web && rm -rf .next)',
                     'pushd api && rm -rf coverage && popd', 'cd "$PWD" && rm -rf tmp', 'cd src && cd - && rm -rf build',
                     # $(pwd) is in the next test
                     # ten more from ordinary build scripts
                     'cd $(git rev-parse --show-toplevel) && rm -rf build', 'ROOT=$(git rev-parse --show-toplevel)\ncd "$ROOT" && rm -rf dist',
                     'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\ncd "$SCRIPT_DIR/.." && rm -rf out',
                     'cd $(mktemp -d) && rm -rf build', 'tmp=$(mktemp -d)\ncd "$tmp" && rm -f a.o && cd - && rm -rf build',
                     'bash scripts/clean.sh', 'set -e\ncd build\nrm -rf CMakeFiles CMakeCache.txt', 'cd target || exit 1\nrm -rf debug',
                     'for f in a b; do (cd packages/app && rm -rf node_modules); done', 'mkdir -p build && cd build && rm -rf * && cmake ..',
                     'if [ -d web ]; then cd web && rm -rf .cache; fi', 'cd "${CLAUDE_PROJECT_DIR}" && rm -rf tmp'])

    def test_special_folders_that_leave_the_project(self):
        self.stopped(['cd "$(dirname "$0")/../.." && rm -rf x', 'cd "$(git rev-parse --show-toplevel)/.." && rm -rf x',
                      'cd "$(mktemp -d)" && cd .. && cd "$X" && rm -rf x', 'd=$(mktemp -d); d=$X; cd "$d" && rm -rf x',
                      'cd "$(mktemp -d)" && rm -rf ../../x'], "delete-outside")

    def test_pwd_is_the_folder_the_command_stands_in(self):
        self.sh("mkdir -p build")
        self.passes(['cd "$(pwd)/build" && rm -f a.o', "rm -rf $(pwd)/build", 'rm -rf "$(pwd)/build"', "rm -rf `pwd`/build"])
        self.stopped(['cd "$X" && rm -rf $(pwd)/build', 'cd "$X" && rm -rf "$(pwd)"', 'cd "$X" && rm -rf "$(pwd)"/*',
                      "cd && rm -rf $(pwd)/docs", 'cd "$HOME" && rm -rf $(pwd)/docs', 'cd "$HOME/docs" && rm -rf "$(pwd)"',
                      'D=$(mktemp -d); cd "$X" && rm -rf `pwd`/build', "cd .. && rm -rf $(pwd)/other",
                      'source ./env.sh; rm -rf "$(pwd)"/x', '. ~/env.sh && rm -rf $(pwd)/x'], "delete-outside")

    def test_typed_dirname_passes_plain_names_only(self):
        self.sh("mkdir -p build scripts")
        self.put(os.path.join(self.p, "scripts", "own.sh"), 'cd "$(dirname "$0")/.." && rm -rf "$PWD/dist"\n')
        self.passes(['cd "$(dirname "$0")" && rm -rf out', 'cd "$(dirname "$0")/.." && rm -rf dist', "bash scripts/own.sh"])
        here = 'cd "$(dirname "$0")/.." && '
        self.stopped([here + c for c in ('rm -rf $(pwd)/docs', 'rm -rf "$PWD"', 'rm -rf *', 'rm -rf .', 'rm -rf ../x',
                                         'find . -delete', 'git clean -fdx', 'ls | xargs rm -rf', 'cd "$PWD" && rm -rf docs',
                                         'cd .. && rm -rf docs')], "delete-outside")

    def test_chdir_and_set_folder_variables(self):
        self.stopped(['chdir "$X" && rm -rf docs', 'PWD=~; rm -rf "$PWD"/docs', 'export OLDPWD=/x; cd - && rm -rf docs',
                      'HOME=$X; cd && rm -rf docs', 'export HOME=$X; cd ~ && rm -rf docs'], "delete-outside")

    def test_sourced_file_and_function_lose_pwd(self):
        self.passes([". .venv/bin/activate && rm -rf build", "source venv/bin/activate && rm -rf *.egg-info",
                     'source x; cd "$(git rev-parse --show-toplevel)" && rm -rf dist'])
        self.stopped(['source x; rm -rf "$PWD"/docs', '. ./env && rm -rf "$PWD"', 'f(){ cd /usr; }; cd build; f; rm -rf "$PWD"',
                      'f(){ cd build; }; f; rm -rf $(pwd)/docs'], "delete-outside")
# rulestop: whole
