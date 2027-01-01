# Every check

"Blocks" means an action the check recognises does not happen. "Notes" means it goes ahead and you can read about it later (`watch` in the settings; a pack's `--mode warn` does the same).
A pack is a set of checks you switch on by name. The twelve packs have a page each, listed on the [front page](../README.md#twelve-packs).

To look up your rules for an action: `python3 "$R/scripts/rules.py" for merge`. To list the packs: `python3 "$R/scripts/setup.py" --packs`
([what `$R` is](turn-off.md#run-a-command-yourself)), or ask Claude to set one up.

Three that stay empty or off until you set them: a [second pass](../packs/outreach/README.md#a-second-pass) on a message's exact words, a [reason](../packs/money/README.md#a-reason-for-each-paid-call) for each call to a tool you named as paid, and [files to read first](../packs/read-first/README.md).

## What is there besides the packs

A connected tool is a tool added to your agent, such as email. Hooks are small programs a coding tool runs before and after each action.

| Check | What it does |
|---|---|
| A reason to merge, push or deploy | **Blocks** until the agent has logged why, and shows it your rules for that action. One reason covers one action. A reason that another Claude Code session logged does not count. |
| Tests before a merge | **Blocks** a merge into main until your test command has passed on that exact code. Only once you give a test command. |
| Commands a project brings | **Holds** a test command or a Door keeper command that came with a copied or pulled project until you approve it on this computer. |
| Settings a pull takes away | **Keeps** a pack, a pack's setting, a check of yours, the test command, the reason list, the kill switch (the setting `kill`, which puts every check on watch) or the mode of a group (one family of checks) that a pull or a branch change removes or turns down, and tells you, until you accept it. |
| Destroyed data | **Asks you** before a database, a volume, a cloud resource or the scheduled jobs are destroyed, and before a kill of everything. Only with the Safety pack set to block. |
| A second agent without checks | **Blocks** the agent from starting another agent with the usual switches that turn its checks off. Not every spelling is known. |
| Hands off the checks | **Blocks** the agent from editing or removing the checks, their settings or Claude Code's settings files. |
| Your rules stay put | **Blocks** emptying `RULES.md`, taking a row out, or leaving a badly formed row. Only rows numbered `D-` and a number are checked. |
| "Attached" in a message | **Blocks** a message that says a file is attached and carries none. |
| "Attached" in an answer | **Sends Claude back** to correct its answer. You have already seen the first one. A draft that says "attached", written by a file tool or a shell command, gets a warning if it is a `.md`, `.txt`, `.eml`, `.html` or suffixless file named like a message (draft, reply, email, letter, message, outbox) or opening like one (`To:`, `Subject:`, `Dear`, `Hi Bo,`). |
| Numbers that don't match | **Notes** an answer that cites a file which does not hold the percentage, money or decimal figure it quotes. |
| A connected tool that pushes, merges, deploys or deletes | **Blocks** like the matching command: a push, a merge or a tool named deploy or publish needs a reason, protected files stay protected. |
| A command changed after the check | **Tells you** afterwards, if another plugin or hook changed it: that it ran, or that it was tried and failed. This happens in Claude Code; in the other tools nothing is told. |
| Your own checks | **Blocks or notes**, whatever you write; one made from "unless I ask" words **asks you** first. None until you add one. |
| Git hooks | Offered at setup, off unless you say yes. A second net: git itself refuses a push, or a merge into main, with no logged reason. |

The same checks look at a shell command that a skill or a slash command runs while it loads. A refused one is not run and
the skill loads without its output. This happens in Claude Code from version 2.1.332; older versions run those commands
unchecked, and in the other tools Rulestop hooks no such command, so it is not checked there.
Claude Code 2.1.50 also shows a load error for `hooks/skill.json` and keeps every other check (seen on 23 December 2026).

Which commands count:

- Merge and push: `git merge`, `git push`, `git update-ref` and a pull from your own folder. A pull from a remote is allowed.
- Merges, pushes and publishing made through GitHub's own commands (`gh`) and addresses count too, also a public gist, a release and making a repository public.
- Deploy: `vercel`, `netlify deploy`, `wrangler deploy` or `publish`, `firebase deploy`, `fly deploy`, `gh pr merge` and `gh workflow run`, also through `npx`, `pnpm`, `yarn` or `bunx`.
- `rsync --delete` (Safety) is stopped when it would take files git does not hold, outside a build folder, or files outside the project.
- With a test command, log the reason first; that step runs your tests. Then this one line passes: `git switch main && git merge feature`. The tests must have run on the branch's newest commit, the branch must hold the newest main, and nothing else may be on the line.
- If your main branch has another name, set `main_branch` in `.rulestop/enforcement.json`.

## When a check cannot run

A check can also end in an error while the rest still works. What was refused then stays refused, also where you could
answer: for the check of the rule files and the reason check, a merge, a push, a deploy, a change to the rule files, a
delete, a send and a file named like a key; for the Safety pack, a send and a command with `rm`, `push`, `reset`,
`clean`, `checkout`, `restore`, `stash` or `commit` in it.

Your own checks are tried one by one. One that ends in an error never silences the others: they still run, and what they
refuse stays refused. A call that may change or send something is put to you as a question with the failed check's name,
also a delete or a send, and refused where no question can reach you.

Any other call that may change or send something (anything not known to only read) is put to you as a question, every
time, with the name of the check and what is about to run. Where no question can reach you, it is refused. A check or
pack set to warn or off keeps that setting, and a call that only reads is not asked about.

If the check crashes outright, or does not answer in 9 seconds, a merge, a push, a deploy, a change to the rule files,
a delete, a send, a file named like a key, a hard reset, a forced branch delete and a disk erase are refused until it
works. With no answer in time (not a crash), so is everything else that could change or send something; only a call
that plainly reads still passes. Everything else goes through, unchecked, and you are told so. The refusal says what broke and the way out:
`claude plugin update rulestop@rulestop`, or `claude plugin disable rulestop@rulestop` to go on without checks. In this
state the action is judged from its words alone.

Two cases are outside this. When Python cannot start at all, a project that is set up refuses every checked action. When
Claude Code itself gives up on the hook (10 seconds) or cannot start it, the hooks before an action say
`"onFailure": "block"`, so the action is stopped, whatever it is ([hooks page](https://code.claude.com/docs/en/hooks),
Claude Code 2.1.295 and later; what an older version does with the word is not known). Codex is told the same in its
hooks files (read in its source: 0.173.0 and later; 0.170.0 passes over the word).

Two breaks are outside this too. If `scripts/backstop.py`, the program that starts the check, is itself broken,
Claude Code's Read and Grep tools still read, a key file too, and nothing says so, while its risky shell commands are
refused, and sometimes harmless ones too. If another pack's checks
are broken (not Safety's), a command that only that pack stops can pass without a word; the error is only written to the
log in `.rulestop/log/`.

## A logged reason is not your yes

Claude writes the reason itself. Setup asks whether you want to be asked; on your yes it runs `setup.py --ask`. Later, say to your agent "ask me before each merge, push or deploy". A merge, push or deploy the checks can read then opens Claude Code's permission question. It is off by default. In a run with nobody there to answer, the action does not go through.

## Add your own check

Say what must never happen, in your own words:

```text
Never publish the package from here.
```

Your agent asks one question at most, writes the rule and its check with `setup.py --add-check`, which tries it on made-up lines first, and shows you one sentence: from now on `npm publish` is refused. Changing or removing a check takes your yes, so that an agent cannot loosen what holds it: you are asked, or given a line to run in your own terminal ([which, when](../README.md#your-own-checks)).

<details>
<summary>What gets written, if you want to look</summary>

In `.rulestop/checks.json`:

```json
[
  {"name": "no-publish",
   "tool": "Bash",
   "match": "(^|[;&|\\n]\\s*)(sudo\\s+)?npm\\s+publish(?=\\s|$)",
   "reason": "npm publish is not allowed here.",
   "fix": "Ask the person to publish.",
   "mode": "block"}
]
```

One broken entry is named to you and the others still run. A check on a write (`"tool": "Write|Edit"` with `match`)
reads the file's name and the text. For a check on the text only, add `"text_only": true` ([more](limits.md)).

`block` refuses. `watch` only notes.

</details>

If the file cannot be read, the plugin refuses file edits, sends and most shell commands, and names the file.

Setup and the report also name the rows in `RULES.md` that no check covers. Only `RULES.md` is read, not `CLAUDE.md`.

A check of yours is tied to the words of its rule. When the words change and the check does not follow, or the rule is retired, `rules.py check` and the doctor say so. Folders are compared only where they are written as `name/`; a check that reads a command by pattern has no folder to compare, so read both before your yes. A check made before this tie, or written into a row by hand, is not compared until you run `setup.py --tie NAME`. To keep a new rule that allows what an older one forbids, add `--beside ID`. When the new words of a rule name no folder, changing the check does not tie it to them: read both, then run `setup.py --tie NAME`. A new rule brings a question about an older one only when both are about one folder (written `name/`, or named by a check's files) and just one of the two asks for or allows an act such as delete, empty, clear, move or edit; another verb, such as tidy, or a folder named without its slash, brings none, so read the older rules yourself.

## Beside other plugins and connections

You can run Rulestop next to other plugins, hooks and connected tools such as email.

- Setup names the other hooks and connections it finds. It lists names only.
- It sorts connected tools by their names: sends, deletes, changes, reads and unknown.
- A send is checked for a missing attachment. A push, merge, deploy or delete is checked like a command.
- In Claude Code, it compares what ran with what it checked. If they differ, it checks again and tells you.

What this cannot do is under [what it misses](limits.md#next-to-other-plugins-and-connections).

## When more than one check answers

One call gets one answer. The first line says how many checks refused it, each refusal has its own number, its own "What to do" and the name of who gave it (a pack and check, a check of yours, or the core), and two questions are asked as one. Grok Build shows only a short text, so there you see how many answered and the first of them; the log has the rest.

## See what was stopped

Ask with `/rulestop:read-log`. It begins with each stopped action once, with when, what was tried and why, then counts stops and warnings day by day. It also says which checks never fired and what went out without a logged reason. Commands are written to the log. Keys and passwords in some usual shapes are blanked, but others can be written in full, so treat the log as private. On Mac and Linux the log files are readable by your account only. The plugin sends it nowhere; when Claude reads it for you, that text goes to Anthropic like the rest of your conversation.

## The agent is told what was refused before

When the same check has refused something here at least twice in a week, the next session starts with a line that says which check it was and the way that works. Three lines at most. The refused command itself is never shown, since it may hold a secret. `report.py` shows you the same lines.

Claude Code and Codex say it after a summary of the conversation too. Cursor's old command line, Antigravity and Copilot CLI say it at the start only. Grok Build's terminal, OpenClaw, Hermes Agent and OpenCode do not say it. Tried with made-up input, not in a real session.

## The order, said with your request

The line at the start did not help: with it, 9 of 9 short sessions still ran the action first and were refused. So a second one was added. When your own message asks for a merge, a push, a deploy or a release, and the reason check has refused that here before (twice or more in a week), one line comes with the message: run the reason command by itself first, then the action. It is said once a session, not when the check is off, and it holds no word of an old command. It logs nothing and writes no reason; the agent still writes your request itself.

Tried in nine short Haiku sessions in three made-up projects, the same tasks as before, with the line at the start still there. All nine finished. One ran the action before logging the reason, against nine of nine before. A second met the check later, on a second try of a deploy. That is a small number, one model, one task in each project, and the two rounds were not run side by side.

Claude Code gets this line. Codex, Cursor's old command line, Antigravity, Copilot CLI, Grok Build, OpenClaw, Hermes Agent and OpenCode do not: Rulestop does not hook a message there. It reads English only, and only a plain request such as "push it" or "merge the branch into main". Other words pass without the line.

## Is it working?

In your project folder, `python3 "$R/scripts/doctor.py"` (`R` as in [turn-off.md](turn-off.md#run-a-command-yourself)) says in plain lines whether it is installed, which version, which project and packs, whether the checks answer and have fired, and what to do. `python3 "$R/scripts/would.py" 'git push'` says whether that command would be stopped, by which check and why, and runs nothing.
