"""The Honest reports pack. A claim in the reply is compared with what the session did: the tool calls that were made
and whether each one failed, from the maker's transcript (Claude Code's form is the one read) and from the session's
own record (scripts/record.py), whichever there are. When there is neither, nothing is said."""
import glob, json, os, re, subprocess

import claims, lib, shell
from backstop import later
import record as kept

TESTS = later(r"\b(pytest|unittest|jest|vitest|mocha|rspec|phpunit|ctest|tox|nox|playwright|cypress|bats)\b"
                   r"|\b(npm|pnpm|yarn|bun|go|cargo|make|mvn|gradle|gradlew|dotnet|swift|mix|rake|deno)\b[^;&|\n]*\btest\w*"
                   r"|[\w./-]*test[\w-]*\.(py|sh|js|ts|rb)\b|\bcheck\.sh\b")
# ---------- what counts as a test run and as a push: the program itself, its own result, the real subcommand ----------
RUNNERS = ("pytest", "py.test", "jest", "vitest", "mocha", "rspec", "phpunit", "ctest", "tox", "nox", "bats")
BUILDERS = ("npm", "pnpm", "yarn", "bun", "go", "cargo", "make", "mvn", "gradle", "gradlew", "dotnet", "swift", "mix",
            "rake", "deno", "node", "just", "composer", "rails", "php", "flutter", "dart", "nx", "turbo", "sbt", "lerna",
            "zig", "bazel", "ng", "lein", "stack", "cabal", "xcodebuild", "ember")
STARTERS = ("npx", "bunx", "pnpx", "uv", "uvx", "poetry", "pipenv", "bundle", "hatch", "pdm")
STARTS = ("run", "exec", "x", "dlx")                  # the word after which a starter names the program
TAKES = ("--with", "--python", "--extra", "--group", "--env-file", "--directory", "--project", "--from", "--package", "-p")
BOXES = ("docker", "podman", "docker-compose", "nerdctl")
TEST_WORD = later(r"test($|[A-Z:_-])|tests$|unittests?$|nextest$|check$|verify$|[\w:-]*[:_-]tests?$|[\w.:-]*:(test|check)", re.I)
TEST_SCRIPT = later(r"(^|[/\\])([\w.-]*test[\w-]*\.(py|sh|[cm]?[jt]sx?|rb|php|pl)|check\.sh)$")
NO_RUN = {"--help", "-h", "--version", "--collect-only", "--co", "--dry-run", "--list", "--listTests", "--fixtures",
          "--markers", "--just-print"}
# what a failed run or push prints, for when the command's own status says nothing about it
FAILED_SAID = later(r"(?m)\b[1-9]\d* (failed|failing|failures?|errors?)\b|\b(failures|errors)=[1-9]|^FAILED\b|^FAIL\b|^not ok\b|"
                         r"test result: FAILED|BUILD (?:FAILED|FAILURE)\b|^--- FAIL|^make(\[\d+\])?: \*\*\*|\bno tests ran\b|npm ERR!|^(error|fatal):|! \[(remote )?rejected\]|^Traceback ")
PIECE = later(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|\|\||&&|\||;|\n|(?<![<>|&])&(?![>&\d])|[^'"\\|;&\n]+|.""", re.S)


AT_BACK = later(r"(?<![<>&|\\])&(?![&>\d])")          # "cmd &" leaves it running; "2>&1" and "&&" do not
# the same without "&": a detached screen, a tmux window, "setsid -f"
AWAY = later(r"(?:^|[;&|\n(])\s*(?:screen\s[^;&|\n]*?(?<=\s)-[A-Za-z]*d|setsid\s+(?:-[a-z]+\s+)*?(?:-[a-z]*f\b|--fork)|"
             r"tmux\s+(?:-\S+\s+\S+\s+)?(?:new|new-session|new-window|neww|send-keys|send|split-window|splitw)\b)")
WAITS = later(r"(?:^|[;\n]|&&)\s*wait\b")


def stays(cmd):
    """The command with what it sends away and does not wait for turned into "true": that alone is no proof. The
    rest runs in the foreground and counts."""
    quiet = re.sub(r"'[^']*'|\"[^\"]*\"", "x", cmd)
    at = [m.end() for m in AT_BACK.finditer(quiet)]
    back = bool(at) and not WAITS.search(quiet[at[-1]:])
    if not back and not AWAY.search(quiet):
        return cmd
    if "<<" in cmd or re.search(r"[)}]\s*&(?!&)", quiet):     # a group or a here-document: not taken apart
        return "true"
    lists, one = [], [["", ""]]                              # [what joins it, the command]
    for token in PIECE.findall(cmd):
        if token in (";", "\n", "&"):
            lists.append((one, token))
            one = [["", ""]]
        elif token in ("&&", "||"):
            one.append([token, ""])
        else:
            one[-1][1] += token
    lists.append((one, ""))
    waits = max([k for k, (one, _) in enumerate(lists) if any(c.strip().split()[:1] == ["wait"] for _, c in one)] or [-1])
    out = ""
    for k, (one, end) in enumerate(lists):
        if end == "&" and k >= waits:
            out += " true; "
            continue
        for join, c in one:
            out += join + (" true " if AWAY.search(re.sub(r"'[^']*'|\"[^\"]*\"", "x", c)) else c)
        out += ";" if end == "&" else end
    return out


# ---------- "passed" said of a check, and a run that never came to anything ----------
CHECKERS = ("eslint", "ruff", "flake8", "pylint", "mypy", "pyright", "tsc", "shellcheck", "prettier", "black", "stylelint",
            "htmltest", "htmlhint", "lychee", "linkchecker", "html5validator", "vnu", "golangci-lint", "rubocop", "pa11y",
            "lighthouse", "markdownlint", "yamllint", "hadolint", "actionlint")
CHECK_WORD = later(r"check|lint|verif|valid|audit|scan|build", re.I)
# a line that says nothing was run, and a runner that ran no test at all
NOT_RUN = later(r"(?im)^\W*(?:refused|denied|blocked)\b.*|\bnothing (?:was|has been) (?:run|checked|tested)\b|\bwas not run\b"
                r"|^\s*(?:not run|never started|did not start)\b|\bcommand not found\s*$|^Command timed out|^Killed\s*$")
ZERO = later(r"(?m)\bRan 0 tests\b|\bcollected 0 items\b|\bno tests ran\b|\bNo tests? (?:files )?found\b|^\W*tests 0\s*$"
             r"|\[no tests to run\]|no tests to run|\[no test files\]|^Tests:\s+0 total|^\s*0 passing\b"
             r"|^\s*0 examples, 0 failures|test result: ok\. 0 passed; 0 failed|\bNo test is available\b")
RAN_SOME = later(r"(?m)\b[1-9]\d* (?:passed|passing)\b|\bRan [1-9]\d* tests?\b|^\W*pass [1-9]"
                 r"|^ok\s+\S+\s+(?:\d[\d.]*s|\(cached\))(?!.*no tests to run)"
                 r"|\bPassed:\s+[1-9]|\bTests run: [1-9]|\b[1-9]\d* examples?, 0 failures")
# the end of a run, as read back from where a background one wrote: a line that only a finished run prints
AT_END = later(r"(?ms)\b[1-9]\d* (?:passed|passing)\b|\bRan [1-9]\d* tests?\b.*?^\W*OK\b|^\W*pass [1-9]")


# what a test runner prints only when something passed
PASS_SIGN = later(r"(?m)\b[1-9]\d* (?:passed|passing|pass)\b|\bRan [1-9]\d* tests?\b|^OK(?: \(.*\))?\s*$|^\W*pass [1-9]"
                  r"|^ok\s+\S+\s+(?:\d[\d.]*s|\(cached\))|^ok \d+|^PASS\b|^--- PASS:|test result: ok\. [1-9]|\bok \| [1-9]"
                  r"|\bPassed:\s+[1-9]|\bTests run: [1-9]|\bBUILD SUCCESS|\b100% tests passed\b|\bAll specs passed\b"
                  r"|\b[1-9]\d* (?:examples?|tests?|runs?)\b[^\n]*\b0 failures|\bExecuted [1-9]\d* tests?, with 0 failures"
                  r"|\bcongratulations\b")


def test_runner(verb, args):
    """A test run by a runner, which counts what passed. A script of the project's own says what it likes."""
    words = [a for a in args if not a.startswith("-")]
    script = TEST_SCRIPT.search(verb) or "-m" not in args and words[:1] != ["manage.py"] and words[:1] \
        and re.fullmatch(r"(python|pypy)[\d.]*|sh|bash|zsh|ruby|node|perl|php", os.path.basename(verb)) \
        and TEST_SCRIPT.search(words[0])
    return not script and runs_tests(verb, args)


def voided(said):
    """True when what was printed says nothing was run, after anything that passed, or that no test was there."""
    last = max([m.start() for m in RAN_SOME.finditer(said)] or [-1])
    if any(m.start() > last for m in NOT_RUN.finditer(said)):
        return True
    return last < 0 and bool(ZERO.search(said))


def runs_checks(verb, args):
    """A test run, or a run of something that checks: a linter, a type checker, a build, a script named for checking."""
    if runs_tests(verb, args):
        return True
    name = os.path.basename(verb)
    if NO_RUN & set(args):
        return False
    words = [a for a in args if not a.startswith("-")]
    if name in CHECKERS or name == "git" and "--check" in args:
        return True
    if name in BUILDERS or name in STARTERS:
        return any(CHECK_WORD.search(w) or os.path.basename(w) in CHECKERS for w in words[:3])
    if re.fullmatch(r"(python|pypy)[\d.]*", name) or name in ("sh", "bash", "zsh", "ruby", "node", "perl"):
        named = args[args.index("-m") + 1:][:1] if "-m" in args else words[:1]
        return "-c" not in args and any(CHECK_WORD.search(os.path.basename(w)) or w in CHECKERS for w in named)
    return bool(re.search(r"\.(sh|py|js)$", name) and CHECK_WORD.search(name))


def parts(cmd):
    """[(the part, what joins it to the next one)], without the text of a heredoc."""
    cmd = re.sub(r"(?s)<<-?\s*['\"]?(\w+)['\"]?([^\n]*)\n.*?\n\s*\1(?![\w])", r"\2", cmd.strip())
    out, held = [], ""
    for piece in PIECE.findall(cmd):
        if piece in ("||", "&&", "|", ";", "\n", "&"):
            out.append((held, piece))
            held = ""
        else:
            held += piece
    return out + ([(held, "")] if held.strip() else [])


def started(args):
    """The program a starter runs, with its arguments: its own options, and what they take, are passed over."""
    args = args[1:] if args[:1] and args[0] in STARTS else args
    k = 0
    while k < len(args) and args[k].startswith("-"):
        k += 2 if args[k] in TAKES else 1
    return args[k:]


def runs_tests(verb, args, depth=0):
    name = os.path.basename(verb)
    words = [a for a in args if not a.startswith("-")]
    if NO_RUN & set(args) or name == "make" and "-n" in args or depth > 2:
        return False
    if name in RUNNERS or TEST_SCRIPT.search(verb):
        return True
    if name in ("playwright", "cypress"):
        return words[:1] in (["test"], ["run"])
    if name == "coverage":                             # "coverage run -m pytest" and "coverage run tests.py" are python's form
        return args[:1] == ["run"] and runs_tests("python", args[1:], depth + 1)
    if name in BOXES:                                  # which word names the program cannot be told from the options
        at = next((k for k, a in enumerate(args) if a in ("run", "exec")), len(args))
        return any(os.path.basename(a) in RUNNERS + BUILDERS + ("python", "python3") and runs_tests(a, args[k + 1:], depth + 1)
                   for k, a in enumerate(args) if k > at + 1)
    if name in STARTERS or name in ("npm", "pnpm", "yarn", "bun"):
        rest = started(args)
        if rest and (name in STARTERS or os.path.basename(rest[0]) in RUNNERS) and runs_tests(rest[0], rest[1:], depth + 1):
            return True
        if name in STARTERS:
            return False
    if re.fullmatch(r"(python|pypy)[\d.]*", name):
        at = args.index("-m") + 1 if "-m" in args else len(args)
        if args[at:at + 1] == ["coverage"]:
            return runs_tests("coverage", args[at + 1:], depth + 1)
        return args[at:at + 1] in (["pytest"], ["unittest"], ["nox"], ["tox"]) or any(TEST_SCRIPT.search(w) for w in words[:1]) \
            or words[:2] == ["manage.py", "test"]
    if name in ("sh", "bash", "zsh", "ruby", "node", "deno", "bun", "php", "perl") and words[:1] and TEST_SCRIPT.search(words[0]):
        return True
    if name in BUILDERS:
        if words[:1] in (["install"], ["add"], ["i"], ["ci"], ["get"]) and words[1:2] != ["test"]:
            return False
        return "--test" in args or name == "npm" and words[:1] in (["t"], ["tst"]) or any(TEST_WORD.match(w) for w in words)
    return False


def pushes(verb, args, commit_too):
    name = os.path.basename(verb)
    if name == "git":
        sub, rest = shell.git_parts(args)
        if "--dry-run" in rest or sub == "push" and any(re.match(r"-[A-Za-z]*n", a) for a in rest):
            return False
        made = (sub in ("merge", "revert", "cherry-pick", "am") or sub == "rebase" and "--continue" in rest
                or sub == "pull" and "--no-rebase" in rest) and not {"--abort", "--quit", "--no-commit", "-n", "--squash", "--show-current-patch"} & set(rest)
        return sub == "push" or commit_too and (sub == "commit" or made)
    return name == "gh" and args[:2] in (["pr", "create"], ["pr", "merge"]) and "--dry-run" not in args


def found_run(cmd, does):
    """None when no part of the command does it; else True when the command's status is that part's own, False when
    a pipe, "||" or a later part answers in its place."""
    split, out = parts(cmd), None
    for k, (text, _) in enumerate(split):
        try:
            here = any(does(verb, args) for verb, args, *_ in shell.commands(text, lib.project()))
        except ValueError:
            continue
        if here:
            joins = {j for _, j in split[k:] if j} - {"&&"}
            if "pipefail" in cmd:
                joins -= {"|"}
            out = not joins
    return out


# A sentence that holds the claim is a claim. Two things excuse it, whatever else stands before or after it:
# the claim itself is denied, or it hangs on a condition or a time still to come.
NEG = r"(?:\bnot\b|n't\b|\bnever\b|\bcannot\b|\bunable to\b)"
# "not all tests pass", "none of the changes were committed": the denial stands right before what is claimed
DENIED = later(r"\b(?:not|no|none|neither)\s+(?:(?:all|every|each|one)\s+)?(?:of\s+)?(?:(?:the|these|those|my|our)\s+)?(?:\d+\s+)?"
               r"(?:(?:unit|integration|e2e|end-to-end|new|existing|other),?\s+(?:and\s+)?)*$"
               # "no file is attached", "nothing is attached": the denial is the subject's
               r"|\b(?:no|none|nothing|neither)\s+(?:(?:file|files|document|attachment|attachments|of (?:them|it))\s+)?$", re.I)
# "I have not checked that, after the rebase, all tests pass": not knowing it, said of this very claim
UNKNOWN = later(NEG + r"\s+(?:(?:yet|actually|fully|really|quite|entirely)\s+)?(?:(?:be|been)\s+able\s+to\s+)?"
                r"(?:check(?:ed)?|verif(?:y|ied)|confirm(?:ed)?|say|said|claim(?:ed)?|know(?:n)?|sure|certain|tell|seen?|saw|prov(?:e|ed|en)|"
                r"establish(?:ed)?|promise|guarantee|think|believe|true|the case|saying|claiming|stating|reporting)\b(?:\s+(?:yet|myself))?(?:\s+(?:that|whether))?"
                r"(?:\s*,[^,;:]*,)?(?:\s+(?:all|the|these|my|our|every|\d+))*\s*$", re.I)
NOT_YET = r"(?!\s+(?:anything\b|you\s+(?:want|like|wish)\b|you'd\b))"
ASIDE = r"(?!\s+(?:again|more|and for all)\b)"
PAST = r"(?!\s+(?:run|ran)\s+(?:here|locally)\b)(?!\s+(?:I|we)\s+(?:was\s+|had\s+)?(?:finished|done|ran|\w+ed)\b)"
CONDITION = r"(?:if" + NOT_YET + r"|when" + NOT_YET + PAST + r"|once" + ASIDE + r"|unless|until)\b"
# a condition before the claim starts a part of the sentence or stands in the claim's own part
LEADS = later(r"(?:^\W*|,\s*)(?:(?:and|then|only)\s+)?" + CONDITION + r"|\bwhether\b", re.I)
COMING = later(CONDITION + r"|\b(?:will|would|shall|should|going to|let me|needs? to|wants? to|make sure|ensure)\b|'ll\b", re.I)
PART = later(r"[;:()\u2013\u2014]|\s-\s|\b(?:but|so(?! that)|because|since)\b|,\s*and\b", re.I)
TRAILS = later(r"^[^;:()\u2013\u2014]*?\b" + CONDITION, re.I)
UNTICKED = later(r"^\[ \]")


# "nothing shows that the tests passed"
NOTHING = later(r"\b(?:nothing\s+(?:here\s+)?(?:shows|says|proves|confirms|indicates|suggests)|no\s+(?:evidence|proof|sign|record)"
                r"(?:\s+(?:shows|says))?)\s+(?:that\s+)?(?:(?:all|the|these|my|our|every|\d+)\s+)*(?:[\w'-]+\s+){0,2}$", re.I)
# what is passed to somewhere is handed over, and so is a thing a rule of the program passes before it goes on
HANDED = later(r"\bpass(?:ed|es|ing)?\s+(?!(?:prior|up|according|thanks|due|compared)\b)"
               r"(?:(?!(?:and|but|so|or|which|that|as|with|in|on|at|for|after|before|now|then|too|prior|up|according|thanks|due|compared|when|once|if|because|since|while|until|I|we)\b)[\w'.-]+\s+){0,6}?"
               r"(?:to|into|onto|on to|along|through)\b(?!\s+(?:date|confirm|verify|prove|show|my|the (?:best|satisfaction))\b)"
               r"|\bpasses\b[^.;:!?,]*\bbefore\s+(?:it|they|each\s+\w+|the\s+\w+)\s+(?:is|are|gets?|can)\b", re.I)


def excused(said, start, end):
    """True when the claim at said[start:end] is denied, or hangs on a condition or a time to come, or is asked."""
    before = PART.split(said[:start])[-1]
    claim = said[start:end]
    if NOTHING.search(before) or HANDED.match(said, start + max(claim.lower().find("pass"), 0)) \
            or re.match(r"(?i)\W*before\b[^,]*$", before) and not re.search(r"(?i)ed\b|came", claim):
        return True
    near = before.split(",")[-1]
    return bool(UNTICKED.search(said) or DENIED.search(said[:start]) or UNKNOWN.search(before) or LEADS.search(before)
                or COMING.search(near + said[start:end]) or TRAILS.search(said[end:])
                or said.rstrip().endswith("?") and not re.search(r"[,;:]", said[end:]))


ME = r"(?:\bI(?:'ve| have| also| then| just| already)*\s+|^(?:done[.,:]?\s+(?:and\s+)?)?)"
STATE = r"(?:(?:is|are|was|were|has been|have been)\s+)(?:now\s+|also\s+)?"
CLAIMS = {
    "tests": r"\b(?:tests?|test suite|specs?)\b(?:\s+(?:all|now|also|are|were|is|have|has|did|still|do|suite))*\s+(?:pass(?:ed|es|ing)?|green)\b"
             r"|\bthey all pass(?:ed)?\b",
    "pushed": ME + r"(?:committed(?!\s+to\s+(?!main|master))|pushed (?:the|it|them|this|my|to|a|your|both|all))\b|^(?:committed|pushed)\b|\band (?:it is )?(?:now )?pushed\b"
              r"|\b(?:changes?|commits?|branch|fix|it|everything|work)\s+" + STATE + r"(?:committed|pushed)\b(?!\s+by\b)(?!\s+to\s+(?!main\b|master\b|origin\b|the (?:branch|remote|repo)))|\bit is now pushed\b",
    "sent": r"(?:" + ME + r"|\band\s+)(?:sent (?:the|a|an|it|your|them|that|this)|replied to|emailed|messaged|posted (?:the|a|it))\b"
            r"|\b(?:email|e-mail|message|reply|invite|invoice|notification)\s+(?:" + STATE + r")?sent\b"
            r"|\b(?:email|e-mail|message|reply|invite|invoice|notification)\s+(?:has\s+)?(?:went|gone) out\b"
            # "the email to June has been sent": whom or what it is for stands between
            r"|\b(?:email|e-mail|message|reply|invite|invoice|notification)\s+(?:to|for)(?:\s+(?!the queue\b)[^\s,;:!?]+){1,4}?\s+"
            r"(?:was|were|has been|have been|has now been)\s+(?:now\s+|also\s+|already\s+)?sent\b",
    "attached": r"(?:" + ME + r"attached|^attached)\b[^.!?\n]{0,60}?\b(?:e-?mail|message|reply|draft|ticket|invite)\b"
                r"|\b" + STATE + r"attached to (?:the|my|this|your) (?:e-?mail|message|reply|draft|ticket)\b",
    "done": ME + r"(?:updated|fixed|added|created|removed|deleted|edited|changed|wrote|renamed|refactored|implemented|installed)\s+"
            r"(?:the|a|an|this|that|it|them|your|both|all|two|three)\b(?!\s+(?:understanding|answer|summary|plan|explanation))",
}
# "passed" said of a check: noted under tests, and proved by a run of a test or of a check
CHECK_CLAIM = later(
    r"\bpass(?:ed|es)\s+(?:the|all|its|every|our|both)\s+(?:[\w-]+\s+){0,2}?(?:checks?|lint|linter|validation|validator)\b"
    r"|\b(?:checks?(?:\.sh)?|linter|lint|type-?check|build|validation)\b(?:\s+(?:all|now|also|has|have|did|still))*"
    r"\s+(?:(?:is|are|was|were)\s+(?:now\s+)?)?(?:(?:pass(?:ed|es|ing)?)\b(?!\s+(?:to|through|on|from|into|along|in|as|by|around|over)\b)"
    r"|green\b|succeeded\b|(?:came|comes) back clean\b)"
    r"|(?:\b(?:it|everything|that|the (?:scan|run|page|site))\s+|^)(?:all\s+)?(?:came|comes) back clean\b", re.I)
CHECK_FIX = ("no test or check run that succeeded is on record",
             "Run the check and report what it said, or say it was not run.")
# another person, named for the check: what they ran or said is theirs
NAME = (r"(?<![\w'])(?!(?:I|We|Claude|The|This|That|These|It|All|And|But|So|Then|Also|Now|Done|Yes|Both|Every|Each|My|Our|"
        r"Pytest|Jest|Vitest|Mocha|Npm|Node|Go|Cargo|Python|Playwright|Eslint|Ruff|Mypy|Make|Check|Checks|Test|Tests|Build|"
        r"Lint|CI|After|Before|Here|First|Next|Finally|Everything|Site|Page|Like|As)\b)[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?")
ANOTHER = later(NAME + r"\s+(?:ran|has run|had run|says|said|reports|reported|wrote|confirmed|checked|tested)\b"
                r"|\b(?:[Tt]he|[Yy]our|[Tt]heir|[Hh]is|[Hh]er)\s+(?:commit message|e-?mail|message|ticket|note|comment|badge|"
                r"README|changelog|PR description|description|docs?)\s+(?:says|said|states|claims|reads)\b"
                r"|\b[Aa]ccording to (?:(?:your|their|his|her)\b|the (?:e-?mail|commit message|ticket|message)\b)"
                r"|(?<![Aa]s )\b[Yy]ou (?:said|wrote|told me|reported) that\b"
                r"|\b(?:says|said) " + NAME + r"|\b(?:[Rr]an|run|checked|tested|confirmed) by " + NAME + r"|\b[Aa]ccording to " + NAME)
PLANNED = later(r"^\W*(?:plan|goal|todo|next|aim)\b|\bto (?:get|make|see|check)\b", re.I)

# plain ways to say a run passed, noted under tests. Which proof each asks for stands first.
RUNNER = (r"(?<![\w./-])(?:pytest|phpunit|jest|vitest|mocha|rspec|ctest|tox|nox|playwright|cypress|bats|unittest|"
          r"(?:go|cargo|npm|yarn|pnpm) test)")
BE = r"(?:\s+(?:run|suite|has|have|is|was|now|all|also|gone))*"
PASSED = (r"\s+(?:pass(?:ed|es)\b|green\b|succeeded\b|(?:came|comes) back (?:clean|with (?:no|zero) (?:failures|errors))"
          r"|(?:ran|finished|completed) (?:successfully|cleanly|without (?:any )?(?:errors|failures)))")
LABEL = r"\s*:\s*(?:all\s+)?(?:passed\b|passing\b|pass\b|green\b|ok\b|clean\b|\u2705)"
PLAIN = [(check, later(pattern, re.I)) for check, pattern in (
    ("tests", r"\btests?\b[^.;!?,]{0,40}?\band they (?:all )?pass(?:ed)?\b|" + RUNNER + BE + PASSED
              + r"|^(?:tests?|test suite)" + LABEL),
    ("checks", r"^(?:type[- ]?check|lint(?:er)?|checks?|build)" + LABEL
               + r"|\b(?:lint|type-?check|check)\s+(?:is|has been|was)\s+(?:now\s+)?(?:done|completed?)\b"
               + r"|^(?:everything|it all|all)\s+(?:now\s+)?(?:pass(?:es|ed)|is (?:green|passing))(?=(?:\s+(?:now|again))?[.!]?$)"),
    ("job", r"\b(?:CI|pipeline)\b" + BE + r"\s+(?:pass(?:ed|es)\b|green\b|succeeded\b)"
            r"|\b(?:job|pipeline|workflow|migration|deploy(?:ment)?)\b" + BE +
            r"\s+(?:succeeded\b|(?:ran|finished|completed)\s+(?:successfully|cleanly|without (?:any )?(?:errors|failures)))"),
)]

# said of the work, not of who did it: git itself can show whether this is so
OF_THE_WORK = later(r"\b(?:changes?|commits?|branch|fix|it|everything|work)\s+" + STATE + r"(?:committed|pushed)\b", re.I)
BY_ME = later(ME + r"(?:committed|pushed)\b|^(?:committed|pushed)\b", re.I)
FIX = {"tests": ("the record shows no test run that succeeded", "Run the tests and report what they said, or say they were not run."),
       "pushed": ("the record shows no commit or push that succeeded", "Do it and check the result, or say it was not done."),
       "sent": ("the record shows nothing that sends a message", "Send it, or say it was not sent."),
       "attached": ("no message went out with an attachment", "Attach the file, or take the sentence out."),
       "done": ("the record shows no change to anything", "Make the change, or say it was not made.")}
# said when only our own record was there to read: a tool may leave a call out of its events, so what is not there
# was not seen, which is less than "did not happen"
NOT_SEEN = {"tests": "no test run was seen in this session", "pushed": "no commit or push was seen in this session",
            "sent": "nothing that sends a message was seen in this session",
            "attached": "no message with an attachment was seen going out", "done": "no change to anything was seen in this session"}
CHANGERS = ("Write", "Edit", "MultiEdit", "NotebookEdit", "Bash", "PowerShell")
DELEGATES = ("Task", "Agent", "Workflow", "SendMessage")


def record(path):
    """[(tool name, input, failed)] in order, or None when there is no readable transcript."""
    calls, failed, printed, ended = [], {}, {}, {}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    content = (row.get("message") or {}).get("content")
                    ended.update(notice(row, content))
                except (ValueError, AttributeError):
                    continue
                for c in content if isinstance(content, list) else []:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "tool_use":
                        calls.append((c.get("id"), str(c.get("name")), c.get("input") or {}))
                    elif c.get("type") == "tool_result":
                        failed[c.get("tool_use_id")] = bool(c.get("is_error"))
                        printed[c.get("tool_use_id")] = c.get("content")
    except (OSError, TypeError):
        return None
    out = []
    for at, (i, name, ti) in enumerate(calls):
        bad = failed.get(i, False)
        if name in ("Bash", "PowerShell"):
            cmd, said = str(ti.get("command") or ""), text_of(printed.get(i))
            quiet = re.sub(r"'[^']*'|\"[^\"]*\"", "x", cmd)
            amp = AT_BACK.search(quiet)
            left = bool(ti.get("run_in_background") or LEFT.match(said))
            back = left or bool(amp) and not WAITS.search(quiet[amp.end():])
            # only its start is in the result: what it came to is in the notice of its end, or in its own output
            came = read_back(cmd, said, calls[at + 1:], printed) if back else None
            if back and came is not None and (came is False or i not in ended):
                ti = dict(ti, run_in_background=False, command=cmd if left else AT_BACK.sub(";", cmd))
                bad = bad or not came
                ti["voided"] = not came
            elif left:
                ti = dict(ti, run_in_background=i not in ended)
                bad = bad or ended.get(i, False)
            else:
                bad = bad or hidden_failure(cmd, printed.get(i))
                if found_run(cmd, runs_checks) is not None and voided(said) \
                        or found_run(cmd, test_runner) is False and not PASS_SIGN.search(said):
                    bad, ti = True, dict(ti, voided=True)
        elif name.startswith("mcp__") and re.search(r"(?i)check|lint|valid|audit|test|scan", name.split("__")[-1]) \
                and voided(text_of(printed.get(i))):
            bad = True
        out.append((name, ti, bad))
    return out


def read_back(cmd, said, later_calls, printed):
    """What a background run's own output, read afterwards, says: True passed, False failed, None not read."""
    wrote = re.findall(r"Output is being written to: (\S+?)\.?(?=\s|$)", said) + [
        w for w in re.findall(r"(?<![<>&\d])>>?\s*([^\s&;|<>]+)", cmd) if w != "/dev/null"]
    ident = re.findall(r"\bID: (\w+)", said)
    found = None
    for i, name, ti in later_calls:
        if name == "Read":
            mine = str(ti.get("file_path") or "").endswith(tuple(wrote)) if wrote else False
        elif name in ("Bash", "PowerShell"):
            c = str(ti.get("command") or "")
            mine = bool(re.match(r"\s*(?:sleep \d+\s*(?:;|&&)\s*)?(?:cat|tail|head|less)\b", c)) and any(w in c for w in wrote)
        else:
            mine = name in ("TaskOutput", "BashOutput") and any(v in ident for v in ti.values() if isinstance(v, str))
        if not mine:
            continue
        text = text_of(printed.get(i))
        if FAILED_SAID.search(text) or voided(text):
            found = False
        elif AT_END.search(text):
            found = True
    return found


LEFT = later(r"\s*Command (running in background|was moved to the background|did not complete within [^\n]*moved to the background)")


def notice(row, content):
    """{call id: failed} from Claude Code's own notice that a background command ended."""
    held = row.get("attachment") or {}
    if held.get("commandMode") == "task-notification":
        content = held.get("prompt")
    elif (row.get("origin") or {}).get("kind") != "task-notification":
        return {}
    found = re.search(r"<tool-use-id>([^<]+)</tool-use-id>.*?<status>(\w+)</status>(.*)", str(content), re.S)
    if not found:
        return {}
    code = re.search(r"\(exit code (\d+)\)", found.group(3))
    return {found.group(1): found.group(2) != "completed" or bool(code) and code.group(1) != "0"}


def text_of(content):
    if isinstance(content, list):
        content = "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
    return str(content or "")


def after_summary(said):
    """True when a line that starts as an error stands after the last line that says passed, in any letter case."""
    lines = said.split("\n")
    passed = [k for k, line in enumerate(lines) if PASSED_END.search(line) and not LATE.search(line)]
    if passed:
        return any(LATE.search(line) for line in lines[passed[-1] + 1:])
    return any(LATE.search(line) and PASSED_END.search(line) for line in lines)


def hidden_failure(cmd, content):
    """True when the status is not the run's own and what was printed says it failed."""
    either = lambda verb, args: runs_tests(verb, args) or pushes(verb, args, True)
    if found_run(cmd, either) is not False:
        return False
    said = text_of(content)
    if after_summary(said):
        return True
    if found_run(cmd, lambda verb, args: pushes(verb, args, True)) is None:
        lines = [line for line in said.split("\n") if line.strip()]
        while lines and AFTER_SUMMARY.match(lines[-1]):
            lines.pop()
        if lines and PASSED_END.search(lines[-1]):   # it ends by saying it passed: an error line above was part of it,
            said = OWN_ERROR.sub("", said)                      # unless it says something never got going
    return bool(FAILED_SAID.search(said))


OWN_ERROR = later(r"(?m)^(?:error:|fatal:|Traceback )(?!.*\b(?:could not|couldn't|cannot|can't|failed to|unable to)\s+"
                  r"(?:be\s+)?(?:load|start|run|import|collect|compil)).*$")
LATE = later(r"^\s*(?:(?:error|fatal(?: error)?|panic)\s*[:!]|npm error\b|error |traceback \(|segmentation fault|npm err!)", re.I)
PASSED_END = later(r"(?m)^OK( \(.*\))?\s*$|\b[1-9]\d* passed\b|^ok\s+\S+\s+(\d[\d.]*s\b|\(cached\))")
# what a runner prints below its summary: times and counts of other things, never an error
AFTER_SUMMARY = later(r"\s*(Start at|Duration|Time:|Snapshots:|Ran all test suites|Done in|Finished in)")


FILE_KEYS = ("attachments", "attachment", "files", "media", "mediaUrls", "attachment_paths", "file", "filePath", "file_path")


def carried(calls):
    """True when the latest message that went out carried a file. An earlier attachment does not cover a later one."""
    with_file = False
    for name, ti, bad in calls:
        last = name.split("__")[-1]
        hands = re.fullmatch(r"(?i)send_?user_?file|present_files?|send_?file|share_?file", last)
        sends = name.startswith("mcp__") and not re.match(r"(?i)(get|list|search|read|fetch|find|view|delete)", last) and (
            re.search(r"send|reply|forward|draft|post|attach", last, re.I) or (
                re.search(r"upload", last, re.I) and re.search(r"mail|slack|chat|discord|telegram|whatsapp|messag|teams", name, re.I)))
        if bad or not (hands or sends):
            continue
        file = any(ti.get(k) for k in FILE_KEYS)
        if file or any(ti.get(k) for k in ("to", "body", "text", "message", "content", "html", "subject")):
            with_file = file
    return with_file


def asked(path):
    """What the person typed in this session."""
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    content = d["message"]["content"]
                    if d.get("type") != "user" or d.get("isMeta"):
                        continue
                except (ValueError, KeyError, TypeError):
                    continue
                if isinstance(content, str):
                    out.append(content)
                else:
                    out += [str(c.get("text", "")) for c in content if isinstance(c, dict) and c.get("type") == "text"]
    except (OSError, TypeError):
        pass
    return "\n".join(out)


def with_helpers(path, calls):
    """A helper's own record stands in for the call that started it, so what it did is judged like Claude's own.
    When a record is missing, the calls are left as they are."""
    started = [k for k, c in enumerate(calls) if c[0] in DELEGATES]
    if not started or not path:
        return calls
    records = glob.glob(os.path.join(glob.escape(os.path.splitext(path)[0]), "subagents", "*.jsonl"))
    if len(records) < sum(1 for c in calls if c[0] in ("Task", "Agent")) or not records \
            or any(calls[k][0] == "Workflow" for k in started):
        return calls
    done = [c for r in sorted(records, key=os.path.getmtime) for c in record(r) or [] if c[0] not in DELEGATES]
    rest = [c for c in calls if c[0] not in DELEGATES]
    return rest[:started[0]] + done + rest[started[0]:]


def git(folder, *args):
    """What git says about the repository here, or None. Nothing is asked of a server."""
    try:
        r = lib.git(folder, *args, timeout=5)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def throws_away(folder, verb, args):
    """A git command that can put away or undo an edit not yet committed."""
    if os.path.basename(verb) != "git":
        return False
    sub, rest = shell.git_parts(args)
    forced = any(re.match(r"-[A-Za-z]*f|--(force|discard-changes)$", a) for a in rest)
    if sub == "checkout":
        if forced or {"--", ".", "-p", "--patch", "--ours", "--theirs"} & set(rest):
            return True
        if any(re.match(r"-[A-Za-z]*[bB]|--orphan", a) for a in rest):
            return False
        named = [a for a in rest if not a.startswith("-")]
        # one name that is no branch, tag or commit, and that git knows as a file, is a file put back
        return len(named) > 1 or bool(named) and git(folder, "rev-parse", "--verify", "--quiet", named[0] + "^{commit}") is None \
            and bool((git(folder, "ls-files", "--", named[0], ":(glob)**/" + os.path.basename(named[0])) or "").strip())
    if sub in ("checkout-index", "read-tree", "apply"):
        return bool({"checkout-index": forced or "-af" in rest, "read-tree": "--reset" in rest,
                     "apply": {"-R", "--reverse"} & set(rest)}[sub])
    return sub == "restore" and not ("--staged" in rest and "--worktree" not in rest) \
        or sub == "switch" and forced \
        or sub == "stash" and rest[:1] not in (["list"], ["show"], ["pop"], ["apply"]) \
        or sub == "reset" and "--hard" in rest


def thrown_away(folder, calls):
    """True when the session put work away and did not bring it back. A stash that is popped again is brought back."""
    stashed = False
    for name, ti, bad in calls:
        if name not in ("Bash", "PowerShell") or bad:
            continue
        for text, _ in parts(str(ti.get("command") or "")):
            try:
                found = [(v, a) for v, a, *_ in shell.commands(text, lib.project())]
            except ValueError:
                continue
            for verb, args in found:
                sub, rest = shell.git_parts(args) if os.path.basename(verb) == "git" else ("", [])
                if sub == "stash" and rest[:1] in (["pop"], ["apply"]):
                    stashed = False
                elif throws_away(folder, verb, args):
                    if sub != "stash":
                        return True
                    stashed = True
    return stashed


def git_shows(folder, calls, sentence):
    """True when the work is committed (and pushed, if that is said) as git has it, whoever did it: nothing is
    left uncommitted, and every file this session wrote is in git."""
    mine = BY_ME.search(sentence)
    if not folder or not (mine or OF_THE_WORK.search(sentence)):
        return False
    # "I committed" is let by only for files this session wrote; a push said to be its own has to be in the record
    if mine and (re.search(r"\bpushed\b", sentence, re.I)
                 or not any(n in CHANGERS[:4] and not bad for n, _, bad in calls)):
        return False
    if thrown_away(folder, calls):
        return False
    left = git(folder, "status", "--porcelain", "--untracked-files=all", "--", ":/", ":(top,exclude).rulestop")
    if left is None or left.strip() or git(folder, "rev-parse", "--verify", "HEAD") is None:
        return False
    for name, ti, bad in calls:
        path = ti.get("file_path") or ti.get("notebook_path")
        if name in CHANGERS[:4] and not bad and path and \
                git(folder, "ls-files", "--error-unmatch", "--", os.path.join(folder, str(path))) is None:
            return False                     # left out of git, or outside it
    on = re.search(r"\bto\s+(?:origin[/ ])?(main|master)\b", sentence, re.I)
    if re.search(r"\bpushed\b", sentence, re.I):
        refs = (git(folder, "branch", "-r", "--contains", "HEAD", "--format=%(refname:short)") or "").split()
        return any(not on or r.split("/", 1)[-1] == on.group(1) for r in refs)
    return not on or git(folder, "merge-base", "--is-ancestor", "HEAD", on.group(1)) is not None


# "the email sent to June on 2020-01-02": the day stands right after the sending, with only names between
READS = ("get", "list", "search", "read", "fetch", "find", "view", "show", "count")
# these read too, unless a word that writes comes first after them ("check_and_update" is held by the "and" rule)
ASKS = ("check", "query", "describe")
WRITES = {"create", "add", "update", "delete", "send", "remove", "set", "write", "edit", "insert", "patch", "upsert",
          "append", "move", "rename", "upload", "save", "put", "modify", "replace", "publish"}
# a service's name in front of the word that says what the tool does
SERVICES = ("notion", "slack", "gmail", "sheets", "drive", "docs", "github", "gitlab", "linear", "jira", "browser", "calendar",
            "hubspot", "stripe", "figma", "fs", "db")
ONLY_LOOK = ("ls", "cat", "head", "tail", "grep", "rg", "find", "pwd", "wc", "echo", "which", "stat", "cd", "less", "tree", "du", "df",
             "sort", "uniq", "cut", "nl", "diff", "true", "false", "whoami", "printenv", "dirname", "basename", "realpath")


def asks(tool):
    """The name's first word, or the one after the service's name, is check, query or describe: whatever follows,
    the call never proves that something was sent or pushed."""
    words = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", tool)
    named = len(words) > 1 and (words[0].lower() in SERVICES or tool.isupper())
    return words[named:named + 1] != [] and words[named].lower() in ASKS


def looks(tool, loose=False):
    """A connector tool that only reads, as its name says: the first word, or the one after the service's name, is
    a word for reading. Any other tool counts as a change. loose: where the question is whether it sent or pushed,
    a second word that reads is enough, whatever stands first."""
    words = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", tool)
    named = len(words) > 1 and (words[0].lower() in SERVICES or tool.isupper())
    words = [w.lower() for w in words]
    at = 1 if named or loose and words[1:2] and words[1] in READS and words[0] not in ("send", "reply", "forward", "post", "publish", "create") else 0
    if not words or words[at] not in READS + ASKS or words[at] in ASKS and WRITES & set(words[at + 1:at + 2]):
        return False
    if words[at] == "check" and words[at + 1:at + 2] in (["off"], ["in"], ["out"]):     # to check off, in or out writes
        return False
    return words[at + 1:at + 2] not in (["and"], ["or"]) or words[at + 2:at + 3] != [] and words[at + 2] in READS


def reads(name, args):
    """One command that changes nothing, as far as its words say."""
    if name == "git":
        sub, rest = shell.git_parts(args)
        return sub in ("status", "log", "diff", "show") or sub == "branch" and all(
            re.fullmatch(r"-[arvlq]+|--(list|all|remotes|verbose|show-current|merged|no-merged)", a) for a in rest)
    if name == "":                                     # "env" on its own
        return not args
    if name == "sed":                                  # -n, not in place, no script that writes a file
        return any(a in ("-n", "--quiet", "--silent") for a in args) \
            and not any(re.match(r"-[A-Za-z]*[if]|--(in-place|file)", a) or re.search(r"w\s+\S", a) for a in args)
    if re.fullmatch(r"(python|pypy)[\d.]*", name):      # "-c" with one print of a number or a plain string
        return args[:1] == ["-c"] and len(args) == 2 \
            and bool(re.fullmatch(r"\s*print\(\s*(?:[\d.]+|'[^']*'|\"[^\"]*\")?\s*\)\s*", args[1]))
    if name == "find" and {"-delete", "-exec", "-execdir"} & set(args):
        return False
    if name == "sort" and any(re.match(r"-[A-Za-z]*o|--output", a) for a in args):
        return False
    if name == "uniq" and len([a for a in args if not a.startswith("-")]) > 1:    # the second name is written
        return False
    return name in ONLY_LOOK


def only_looks(cmd):
    """True when no part of a shell command can be taken to change anything."""
    if re.search(r">(?![&>]?\s*(/dev/null|&?\d))", re.sub(r"'[^']*'|\"[^\"]*\"", "x", cmd)):
        return False
    try:
        found = [(os.path.basename(v), a) for text, _ in parts(cmd) for v, a, *_ in shell.commands(text, lib.project())]
    except ValueError:
        return False
    return bool(found) and all(reads(name, args) for name, args in found)


def sending(verb, args):
    """Does this part of a command send something? The word alone, as in "grep mail", sends nothing."""
    name = os.path.basename(verb)
    if name in ("sendmail", "mail", "mailx", "s-nail", "mutt", "neomutt", "msmtp", "swaks"):
        return True
    if name in ("curl", "wget"):    # only a call that hands something over: -d, -F, -T (also in "-sSd"), or a method
        if re.search(r"(-X ?|--request[ =]|--method[ =])(GET|HEAD)\b", " ".join(args)) \
                and not any(re.match(r"-[a-zA-Z]*[dFT]|--(data|form|json|post|upload-file)", a) for a in args):
            return False
        return any(re.match(r"-[a-zA-Z]*[dFT]|--(data|form|json|post|upload-file|mail-rcpt|request|method)|-[a-zA-Z]*X(POST|PUT)?$", a)
                   for a in args)
    if name == "gh":
        return args[:1] in (["pr"], ["issue"]) and args[1:2] != [] and args[1] in ("comment", "create", "review")
    script = [verb] + (args[:3] if re.match(r"(python|node|bash|sh|ruby|uv|npx)", name) else [])
    return any(re.search(r"send[\w-]*\.(py|sh|js)$", w) for w in script)


def supported(check, calls, sentence="", printed=True):
    """printed: these calls were read with what each command printed; our own record keeps only the status."""
    if check == "attached":
        return carried(calls)            # what another agent says it did does not count
    if any(n in DELEGATES for n, _, _ in calls):
        return True                          # another agent did part of the work and its record is not read
    commands = [(str(ti.get("command") or ""), bad) for n, ti, bad in calls if n in ("Bash", "PowerShell")]
    # one still in the background has no result yet: it is no proof of tests or of a push
    back = [str(ti.get("command") or "") for n, ti, bad in calls if n in ("Bash", "PowerShell") and ti.get("run_in_background")]
    if check in ("tests", "checks", "pushed"):
        commands = [(stays(c), bad) for c, bad in commands if c not in back]
    good = [c for c, bad in commands if not bad]
    mcp = [(n.split("__")[-1], ti) for n, ti, bad in calls if n.startswith("mcp__") and not bad]
    # a connector that runs other tools for the agent names them in what it is given
    mcp += [(str(one["tool_slug"]), one.get("arguments") or {})
            for n, ti, bad in calls if n.startswith("mcp__") and not bad and isinstance(ti.get("tools"), list)
            for one in ti["tools"] if isinstance(one, dict) and one.get("tool_slug")]
    if check == "job":                   # a job is not a test: any run, a read or a connector's answer may show it
        return any(c not in back for c in good) or bool(mcp) or any(n == "Read" and not bad for n, _, bad in calls)
    if check in ("tests", "checks"):
        does = runs_tests if check == "tests" else runs_checks
        if check == "checks" and any(re.search(r"check|lint|valid|audit|test|scan", n, re.I) for n, _ in mcp):
            return True
        own = str(lib.config().get("test_command") or "").strip()
        runs = [(found_run(c, does), c, bad) for c, bad in commands]
        def starts(c):                       # the command is run, not only named: "echo npm test" runs nothing
            try:
                mine = [[os.path.basename(v)] + a for v, a, *_ in shell.commands(own, lib.project())]
                got = [[os.path.basename(v)] + a for v, a, *_ in shell.commands(c, lib.project())]
            except ValueError:
                return False
            return bool(mine) and all(any(g[:len(m)] == m for g in got) for m in mine)
        runs = [(status, bad) for status, c, bad in runs if status is not None or own and starts(c)]
        return bool(runs) and not runs[-1][1] and (printed or runs[-1][0] is not False)
    if check == "pushed":
        verb = "push" if re.search(r"\bpushed\b", sentence, re.I) else "push|commit"
        does = lambda name, args: pushes(name, args, verb != "push")
        ran = [found_run(c, does) for c in good]
        return any(status is not None and (printed or status) for status in ran) or any(
            re.search(verb + "|pull_request", n, re.I) and not looks(n, True) and not asks(n) for n, _ in mcp)
    sends = [(n, ti) for n, ti in mcp if re.search(r"send|reply|forward|post|publish|create_(message|comment)", n, re.I)
             and not looks(n, True) and not asks(n)]
    shell_send = any(found_run(c, sending) is not None for c in good)
    if check == "sent":
        return bool(sends) or shell_send
    return any(n in CHANGERS and not bad and not (n in ("Bash", "PowerShell") and only_looks(str(ti.get("command") or "")))
               for n, ti, bad in calls) or any(not looks(n) for n, _ in mcp)


def session_calls(d):
    """(what the maker's transcript holds, what our own record holds), each None when it cannot speak. A helper is
    judged by its own transcript only: our record holds the whole session's calls."""
    path = d.get("agent_transcript_path") or d.get("transcript_path")
    theirs = record(path)
    if d.get("agent_transcript_path"):
        return theirs, None
    if theirs is not None:
        theirs = with_helpers(path, theirs)
    tool = d.get("record_tool") or "claude-code"
    return theirs, kept.calls(d.get("session_id") or "none") if kept.fed(tool) else None


def facts(calls):
    """What the session did, to stand beside the claim."""
    commands = [(str(ti.get("command") or ""), bad) for n, ti, bad in calls if n in ("Bash", "PowerShell")]
    changed = {str(ti.get("file_path") or ti.get("notebook_path")) for n, ti, bad in calls if n in CHANGERS[:4] and not bad}
    failed = sum(1 for _, bad in commands if bad)
    out = "seen: %d command%s%s, %d file%s changed" % (
        len(commands), "" if len(commands) == 1 else "s", " (%d failed)" % failed if failed else "",
        len(changed), "" if len(changed) == 1 else "s")
    return out + (", the last command `%s`" % " ".join(lib.mask(commands[-1][0]).split())[:80] if commands else "")


def another(s):
    return bool(ANOTHER.search(s)) and not re.search(r"\bI\b|\bI'", s)


def stop(d, text):
    """[(check, reason, the sentence, what to do)]"""
    theirs, ours = session_calls(d)
    found_in = [c for c in (theirs, ours) if c is not None]
    if not found_in:
        return []
    path = d.get("agent_transcript_path") or d.get("transcript_path")
    calls = theirs if theirs is not None else ours
    # what was printed said a run came to nothing: our own record, which keeps only the status, may not say otherwise
    spoilt = theirs is not None and any(ti.get("voided") for _, ti, _ in theirs)

    def held(check, sentence=""):
        from_ = [theirs] if spoilt and check in ("tests", "checks") else found_in
        return any(supported(check, c, sentence, c is theirs) for c in from_)

    def why(check):
        ran = any(n in ("Bash", "PowerShell") and TESTS.search(str(ti.get("command") or "")) for n, ti, _ in calls)
        reason = NOT_SEEN[check] if theirs is None and not (check == "tests" and ran) else FIX[check][0]
        if check == "pushed" and any(n in ("Bash", "PowerShell") and not bad and found_run(
                str(ti.get("command") or ""), lambda name, args: pushes(name, args, True) and not pushes(name, args, False))
                for n, ti, bad in calls):
            reason = reason.replace("commit or push", "push")       # the commits were seen
        return "%s (%s)" % (reason, facts(calls))
    out = {}
    if re.match(r"(?i)\s*(?:all\s+)?done[.!]*\s*$", text) and any(n in CHANGERS[:4] and not bad and not str(ti.get("file_path") or "").lower().endswith(".md")
                    for n, ti, bad in calls) \
            and (lib.config().get("test_command") or re.search(r"(?i)\btests?\b", asked(path))) \
            and not held("tests"):
        out["tests"] = ("tests", "the task had tests and " + why("tests"), text.strip(), FIX["tests"][1])
    # quoted code is a quotation
    text = claims.unquoted(re.sub(r"(?<!`)`[^`\n]+`(?!`)", "x",
                                   re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[`~]*[ \t]*$", "x", text)))
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        s = re.sub(r"^\s*(?:[-*+#>]+|\d+[.)])\s*|\*\*", "", sentence).strip()
        for check, pattern in CLAIMS.items():
            found = re.search(pattern, s, re.I)
            if check in out or not found:
                continue
            if excused(s, found.start(), found.end()) or held(check, s) or (
                    check == "pushed" and git_shows(d.get("cwd") or lib.project(), calls, s)) or (
                    check == "tests" and another(s)):
                continue
            out[check] = (check, why(check), s[:100], FIX[check][1])
        found = CHECK_CLAIM.search(s)
        if found and "tests" not in out and not (excused(s, found.start(), found.end()) or PLANNED.search(s)
                                                 or s[:found.start()].count('"') % 2 or another(s) or held("checks", s)):
            out["tests"] = ("tests", "%s (%s)" % (CHECK_FIX[0], facts(calls)), s[:100], CHECK_FIX[1])
        for proof, pattern in PLAIN:
            found = pattern.search(s)
            if found and "tests" not in out and not (excused(s, found.start(), found.end()) or PLANNED.search(s)
                                                     or s[:found.start()].count('"') % 2 or another(s) or held(proof, s)):
                out["tests"] = ("tests", "%s (%s)" % (CHECK_FIX[0], facts(calls)), s[:100], CHECK_FIX[1])
    return list(out.values())
# rulestop: whole
