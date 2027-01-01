# Honest reports pack

<img src="../../docs/gifs/honest-reports.gif" width="480" alt="The agent replies that it fixed the price page and all tests pass, after only reading a file. The reply is sent back: no change and no successful test run are on record.">

<sub>Real output, replayed. The business is made up. The reply and the record are written for the picture; the send-back is the plugin's own words. Waits are cut.</sub>

Switch on, from your project folder: `python3 "$R/scripts/setup.py" --pack honest-reports` ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)). It starts on `warn`: you see a note, the reply stands.
It starts there because it reads plain sentences and will sometimes be wrong; watch it for a few days first.
Send untrue replies back to be fixed: `--pack honest-reports --mode stop`.
Switch off, yourself: `python3 "$R/scripts/setup.py" --pack-off honest-reports`. The agent is refused switching it off or back to warn.

## A note, not a finished lock

This pack starts as a note: it stops nothing. It is not a finished lock. Its last check still found honest sentences that it notes, so
if you turn the stop on (`--mode stop`), expect honest replies to be sent back. Two examples:
- "Priya says the tests pass, but I have not run them." Any "I" in the sentence drops the excuse for another person's report.
- "Only an order that passes the stock check is shipped." A description of how a product or a process works is read as a claim.

Also:
- A check another person ran is not free in every case: when the sentence also says "I", it is read.
- "Tests: 12 passed" and "The full suite passes" are not read.
- A tool call with no result counts as a success. With the stop on, a reply is held twice, then it stands. "after" is not among the
  excusing words.
- A looking tool named in capitals, or with a service name in front that is not listed, is not known as looking, so a claim of a change
  passes after it.

## It catches
A reply that says tests passed, something was committed, pushed, sent or attached to a message, or "I changed X",
when the session's transcript shows no such thing that succeeded. "Attached" counts only after a mail or chat tool
call that carried a file, or a tool that handed you the file; a shell command that sends a file is not seen. A short form such as "I changed app.py" is not read.

What counts as proof:
- A command left running in the background (ended with `&` and not waited for, or started with a detached `screen`, a
  `tmux` window or `setsid -f`) is no proof of tests or of a push until Claude Code's
  notice that it ended well is in the transcript. Its own output, read afterwards, counts too (see "The check passed").
- A connector tool only looked when its name says so: its first word, or the one after the service's name, is get,
  list, search, read, fetch, find, view, show or count; check, query and describe too, unless a word that writes (create, add, update, delete,
  send and the like) comes right after, or `check` is followed by off, in or out (`check_off_item`, `check_in_guest`).
  A tool named only `query` counts as a look. A name that begins with check, query or describe (after the service's
  name) never proves that something was sent or pushed. Any other connector tool counts as a change. A shell command
  made only of `ls`, `cat`, `grep`, `sed -n`, `git status` and the like changed nothing either.
- "Committed" is not taken from git's own state after `git restore`, a `git checkout` of a file or with `-f`,
  `git switch -f`, a `git stash` that was not popped again, `git reset --hard`,
  `git checkout-index -f`, `git read-tree --reset` or `git apply -R` in the session.
- A sentence that holds the claim is a claim, whatever stands before or after it ("once again", "as I said", "no
  doubt", "according to the log", a date). Two things excuse it. The claim is denied: "not all tests pass", "none of the
  changes were committed", "I have not checked that all tests pass". Or it hangs on a condition or a time to come: if,
  when, once, unless, until, whether, will, would, should, going to, let me, need to, make sure. A question is not a
  claim. Also free: what a named person, "your email" or "the commit message" says; "nothing shows that"; what is
  passed to or into something ("the step passes the token to the server").
- A short piece in single backticks is a quotation and is not read. A fenced block is left out too: it opens and closes with its own
  marks (three or more backticks or `~`), each at the start of a line.

"The check passed":
- Plain forms are read too: "Tests: passed" or a tick, "I ran the tests and they pass", "pytest passed", "Jest came back
  with no failures", "Lint: clean", "The lint check is done", "Everything passes". For CI, a pipeline, a job, a migration
  or a deployment ("CI is green", "the job ran successfully") any command that succeeded, a file read or a connector call
  is enough, so these are noted only when the session has none of those.
- A test runner seen through a pipe (or `;`, or `||`) passed only when the output holds its own count or OK line. A
  linter may stay quiet.
- An error line above the summary voids it too when it says something could not load, start, run, import or compile.
  Other error lines above are taken as what a test printed.
- "passed the site check", "all checks pass", "the build succeeded", "it came back clean" and the like need a run of a
  test or a check that succeeded: a test runner, a linter or type checker, a build, a script named for checking
  (check, lint, verify, valid, audit, scan, build), or a connector tool named for one.
- A run is not passed when its output says nothing was run (a line starting REFUSED, DENIED or BLOCKED, "nothing
  was run", "command not found") with nothing passing after it, or when no test ran ("Ran 0 tests", "collected 0
  items", "# tests 0", "No tests found", "[no test files]", "0 examples, 0 failures", cargo's "0 passed; 0 failed",
  "No test is available"). The command ending well does not change that.
- A background run is proved by Claude Code's notice that it ended, or by reading its own output afterwards (Read,
  `cat`, `tail`, `head`, TaskOutput) and finding a passed count there. That notice was not checked against a saved
  real record.
- Free: "not run", "failed", a plan, a question, words in quotes or code marks, a check another person ran and is
  named for ("Sam ran it and the check passed"), unless the sentence also says "I".

Which tools: what a command printed is read only from Claude Code's transcript. In Codex, Copilot CLI,
Grok Build (and Cursor's file), OpenCode, Antigravity, OpenClaw and Hermes Agent only Rulestop's own record may be there, which keeps whether a call failed and
not what it printed: a refused run or a run of no tests that ends well is not seen there. How far each tool was tried
is in [the table](../../docs/other-tools.md); those runs are older than this change.

## It misses
- A check claim in other words ("it is all fine"). A tool's name taken for a person's ("Vite ran it and it passed").
- Any successful test or check run counts for any check claim, also one of another thing, and also before a later edit.
- A check script whose name does not say so, or a refusal worded otherwise.
- A background run still going that has already printed a passed count for one part of it.
- Claims worded otherwise, or in another language. The plain forms above are some, not all.
- A reply is sent back at most twice in a turn.
- A job, CI or pipeline claim after any command that succeeded, also one that has nothing to do with it.
- A false claim in a sentence that also says something is passed to or into something.
- Other ways to leave a command running or to only look are not all known: such a command is taken as a run that was
  waited for, or as a change.
- A claim with such a condition word beside it is not looked at, also when the word is about something else in the
  same part of the sentence.
- A file put back by writing an old copy over it (`git show HEAD:a.py > a.py`) is not seen as throwing work away.
- A run that printed an error and whose last line (times and counts aside) then said "OK", "N passed" or Go's "ok"
  is taken as passed, when the command does not also commit or push. A line after it that starts as an error, in any
  letter case, voids it. One above it voids it only in the words above: a second suite that failed otherwise is missed.
- "Done." on its own is looked at only for tests, and only when a file that is not Markdown was changed and the task had
  tests (a test command is set, or you spoke of tests).
- Work handed to another agent: then nothing is said (except about an attached file).
- Tests that passed before a later edit. A test command it does not know.
- A command that succeeded but did something else (a push of another branch, a message to another person).
- After a file did go out, a claim about another one that does not name it clearly, and a claim worded as about an earlier time ("after I attached the report").

The reply is already on screen when this runs. The separate attachment check of the core can still send a reply back.

## Do the tests bite?
"All tests pass" can be true and say little. `scripts/bites.py` changes one Python file in small ways (a comparison turned round, a returned value changed, a line left out), runs your tests on each, and lists the changes that no test noticed. You run it, or ask the agent to; it is no check and works with this pack off:

```sh
python3 "$R/scripts/bites.py" shop.py --minutes 5
```

It works in a private copy that is removed at the end, and never writes in your project. It runs only a test command that you approved on this computer: `"test_command"` in `.rulestop/enforcement.json`, then `python3 "$R/scripts/setup.py" --approve-command` in your own terminal. What it does not show is in [the list of misses](../../docs/limits.md).
