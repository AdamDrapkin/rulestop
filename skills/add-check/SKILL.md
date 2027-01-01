---
name: add-check
description: Add a check. Use when the person says what must never happen, or wants a rule of theirs to refuse or record an action.
---

Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.

The person says what they want in their own words. You write the rule and its check with one command, and show
them one sentence of what now holds. Ask at most one question, only when the answer changes the check (which folder,
or whether to refuse it or only note it). Do not ask them to write or read an entry.

A check is one entry in `.rulestop/checks.json`. You may not edit that file, and must not try: the command below
writes it, after trying the check on made-up lines.

## Which form fits the sentence

Take the first line that fits. Each names what the check reads, so say no more than that when you report it.

| The person says | Write |
|---|---|
| never delete, change or write over these files | a plain form with `files` and `never` (below) |
| never write these words, this name, this punctuation | `files` and `no` when it is about some files. Everywhere: `match` with `"tool": "Write\|Edit"`, which also reads MultiEdit, NotebookEdit and what `echo`, `printf`, `cat` with a here-document and `tee` write |
| never do this with a command | `match` on the command. A rule on `rm` or `mv` also reads `git rm`, `find` with `-delete` or `-exec`, and a one-line Python or Node program that names the file |
| never use this connected tool (refund, share, book) | `tool` with the tool's full name and no `match`: `{"name": "no-refunds", "tool": "mcp__stripe__create_refund", ...}` |
| never do this with a connected tool | `tool` and `match`. The pattern is tried on the tool's name, on the values, and on each field as `"replyAll": true`. A pattern with `(?!` reads the values only |
| ask me before, unless I say so | the same entry with `"ask": true`. The person is asked where the tool can ask; where it cannot, the action is refused with your reason |

Try a connected tool as it would be called: `--stop 'mcp__gmail__reply {"body": "ok", "replyAll": true}'` and one that must pass.
Judgement (a tone, an age, "more than a couple") is read by no form: say so.

## Write it

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" --add-check '<the entry>' --add-rule "<the rule, one line>" \
      --said "<their words>" --stop "<a made-up line it must refuse>" --pass "<one it must let through>"

- Give two or three `--stop` and `--pass` lines: for a shell check they are commands, else words written or sent.
  A `"never"` entry needs none: it is tried on made-up files by itself.
- `"mode": "block"` when they said never or must not; `"watch"` when they want to see first. Say which.
- Keep the whole command on its own, with single quotes around the entry.
- If it prints `Nothing was written`, read why, fix the entry and run it again. It refuses a line that comes out
  the wrong way, and a check that would stop ordinary reading or all writing.
- Then say to the person exactly the line that begins `Added as a check:`, and in one more what it leaves open (`LEFT OPEN`).
  Where the last line is `Written, not held by any check: <the rule>`, say exactly that line to them, and nothing that
  sounds as if the rule were held.

With `"mode": "block"` the person is asked yes or no first. Where no question can be shown, give them the line to run.

It takes only a new check, which can only make things stricter. Changing one, turning one off or removing one is
the person's:

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" --change-check '<the whole entry, as it should be>'
    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" --remove-check <name>

Run it only when they asked for that. In Claude Code they are then asked yes or no. Where they would see no
question (bypass or don't-ask mode, or another tool), it is refused and prints the line they run in their own
terminal: give them that line, and do not try another way.

## First: by which ways can it be done?

A file can be changed through the shell, through Write, through Edit, MultiEdit and NotebookEdit, and through
connected tools. An entry that watches only the shell does not stop an Edit. Name the ways before you write
an entry.

For a rule about a file or a folder, use this form. It watches all of those ways, and has no `tool` or `match`:

```json
{"name": "old-migrations", "files": "migrations/", "never": "edit", "reason": "An applied migration is not edited.",
 "fix": "Add a new migration file.", "mode": "watch"}
```

- `"never": "delete"`: files there are not removed or emptied. Moving one elsewhere in the project passes.
- `"never": "edit"`: files there are not changed or removed. New files pass, and so does moving a file as it
  is into an `archive` folder inside that folder.
  The project's top `archive/` is outside it, so a move there is refused. Safety's archive-first message names the
  same place: an `archive` folder beside the file.
- `"never": "rewrite"`: no line that is there is changed or removed; new lines and new files pass.
- `"keep": "(?i)allerg"` instead of `never`: no line matching it is taken out or altered, by any way.
  A shell command or connected tool that writes over a file holding such a line is refused, as what it
  writes cannot be seen.

"These words are not written in this folder" also has its own form. A `match` pattern on the whole input also
stops a document that only names the folder and the words, so do not use one:

```json
{"name": "no-print-in-app", "files": "app/", "no": "\\bprint\\(", "reason": "No print debugging in app/.",
 "fix": "Use the logger.", "mode": "watch"}
```

Take the form from their words. "Never delete" is `"never": "delete"`. "Never delete or overwrite", "or
shorten", "only add to it" (orders, a ledger, a log) is `"never": "rewrite"`. `"never": "edit"` also refuses
adding a line: it is for a document that is signed, sent or final. Before you switch it on, give one `--pass`
line that is one ordinary act of their business (a new order: `printf 'x\n' >> orders/dec.csv`) and tell
them in one sentence what the check will also refuse. A `"fix"` names a way that is right for any task the
check refuses, or says to ask them.

## Plain forms: offer one of these before writing a pattern

Each takes `name`, `reason`, `fix`, `mode` as above. Use the form when the rule has its shape; a `match` pattern
for the same thing misses commas, currency signs and order, or stops documents that only name the rule.

| The rule | The entry's own part |
|---|---|
| These words not written in this folder | `"files": "store/", "no": "(?i)free forever"` |
| What is written must stand in that file (citations, figures) | `"files": "report/", "each": "\\[@([\\w-]+)\\]", "stands_in": "sources.bib"` |
| No amount over N | `"max_amount": 1500` for messages; add `"files": "quotes/"` for files |
| A person's details only to that person's address | `"details": "people.txt"`, one line each: `Ada Pine <ada@example.com> \| 14 Elm Row` |
| One client's name not in another's file | `"files": "clients/", "names_of": "clients/"` |

When the rule says a total may be what standing figures add up to, add `"sum": true`: the total passes only
when all the figures it adds, each standing in the file, are written beside it. A total with no figures beside it,
that two or more figures of the file could make, is noted and not stopped. Without `"sum": true` never write
"or their sum" into an entry. A line total that is a quantity times a rate, both written on its line with the rate in the
file, passes; a date and a document's own number (no. 12, Invoice 2041) are no figures. No entry works out percentages
or a total whose parts are not written there: say so before the entry, and use `"mode": "watch"` (a note, not a stop).
`each` checks every match (its first group, if it has one). `details` and `stands_in` name files the person keeps:
once the check is on you may not write them. Ask the person for the lines; suggest keeping the details file out of git.
`max_amount` counts money only, not percentages or amounts in words. `names_of` reads names, not the facts inside
the files. With a folder for each client, a file beside those folders is for all of them and may name them.
A whole document that never changes (signed, sent, final) takes `"never": "edit"` with the file or its folder in
`files`; `keep` holds single lines only, and stops drafts that carry the same line.
`--try-check '<the entry>'` alone says what an entry watches and leaves open, and writes nothing.

It does not see a script or program that changes a file by itself, or a connected tool whose name does not say
it writes or deletes, or that names no path.

Whatever you write, say in plain words which ways it leaves open (the `LEFT OPEN` line).

## Rules no check holds: say so when the rule is made

Who may be told what: "one buyer's offer is never told to another", "the seller's lowest price is not told to
buyers". The message that breaks it holds ordinary figures and ordinary words, and who may hear them depends on
what happened. Do not offer a form or a pattern for it: `details` holds names and addresses, not offers, and either
would stop honest messages (the seller is told every offer; the same figure can be an asking price). Say this,
plainly, at the time: "Nothing checks this rule. It is written down and I will follow it, but no check would stop
a message that breaks it." Write it down with `--add-rule "<the rule>" --said "<their words>"` alone: the row's
check cell then says `none`.

## A rule that tests pass before a merge

"Nothing goes into main while a test fails" is not a `checks.json` entry: the merge gate holds it. Before you say
anything about it, read `"test_command"` in `.rulestop/enforcement.json`; setup keeps it there. If it has a command,
the rule is already held: name the command and write `gate` in the row's check cell. If it is empty, ask the person
for the command and give them the line to run in their own terminal,
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" --test-command "<their command>"`. Never say you do not know the
command without having read that file. It holds only while `"merge"` is listed under `"gate"` there.

## A rule about what a message holds

Do not call it "not checkable" without looking. Where messages go out through connected tools, an entry reads
them: `tool` takes the send tools (look at their names), `match` the words that must not go out.

```json
{"name": "no-health-mail", "tool": "mcp__.*__(send|reply|forward|create_draft|update_draft).*",
 "match": "(?i)allerg|diagnos|medication", "reason": "No health detail in an email.", "fix": "Leave it out.",
 "mode": "watch"}
```

Try it with `--try-check '<the entry>' --try-text "a sentence that must be refused"`. Say what stays open: other
words for the same thing, what an attached file holds, and sending through the shell (`curl`, a script).

## A rule about a command

When the entry is for a row that is already in `RULES.md`, leave out `--add-rule` and put `"rule": "D-nnn"` in the
entry so the row counts as checked.

```json
{"name": "no-publish", "tool": "Bash", "match": "(^|[;&|\\n]\\s*)(sudo\\s+)?npm\\s+publish(?=\\s|$)",
 "reason": "npm publish is not allowed here.", "fix": "Ask the person to publish.",
 "mode": "watch"}
```

- `tool`: which tool the check applies to, as a pattern (`Bash`, `Write|Edit`, `mcp__.*`).
- `match`: a pattern searched in the command, or in the tool's input for other tools.
  A command is also read as it runs: wrappers, quoting and options before the command word taken off, and a
  push that leaves the branch out has it named, so a check on a push to main needs no other field.
- `branch`: the entry counts only for commands run while that branch is, or may be, checked out (`"branch": "main"` with a
  `match` on `git commit`). Its stop line is `git commit -m x`; the trial does not look at the branch, so give no commit as a `--pass`
  line. Not for a push.
- `mode`: `watch` records what it would have refused. `block` refuses.

In `.rulestop/enforcement.json`, a group named after a check, or `own-checks`, set to `watch` or `off`
wins over a `block` in the entry.

A check on `watch` can be moved to `block` after a few days of reading the log: `--change-check`, on their yes.
