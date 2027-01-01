---
name: setup-rules
description: Set up my rules. Use when the person wants to turn on rule checks in this project.
---

Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.

1. Tell the person what will be created: `RULES.md` and a `.rulestop/` folder. Nothing is overwritten, so do
   not wait for an answer first.
2. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py"` now. Add `--test-command "<their command>"` only if
   they already named one, and `--git-hooks` only if they already asked for it. Do not make a command up.
3. Then ask, at the end of your answer, three things, one plain question each: what command runs their tests (it
   has to pass before a merge; they may have none), and the two questions setup printed: whether git itself
   should refuse a push or a merge with no reason, and whether they want to be asked before each one. Say what
   each adds, and add no recommendation of your own. When they choose packs, ask in the same question whether those
   packs shall stop the agent or only leave a note. Switch one on only on their yes: `setup.py --git-hooks`, `setup.py --ask`. For a test command give them the line to run in their own terminal,
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" --test-command "<their command>"`: once the checks are on,
   you are refused if you set it.
4. Say what is now stopped, leaving out any reason setup printed as not asked for: a merge, push or deploy with no written reason, changes to the check
   settings, removing a row from `RULES.md` or leaving a broken one, and a message that claims an
   attachment it does not have. With a test command, a merge into main also waits for the tests to pass
   on the code being merged. With none, say plainly that merges are not tested.
5. If setup printed rules that nothing checks, name them to the person and offer to make one a check.
   A reason you log is your own note, never their yes.
   Whenever the person says, in their own words, what must never happen: ask at most one question, then write
   the rule and its check yourself as the add-check skill says (`setup.py --add-check '<entry>' --add-rule "<rule>"`,
   with `--stop` and `--pass` made-up lines), and show them one sentence of what now holds.
   Their words choose the form: "never delete or overwrite" is `"never": "rewrite"` (a line may still be
   added), not `"never": "edit"`. Say in one sentence what the check will also refuse, and before it is
   switched on try one ordinary act of their business as a `--pass` line.
6. If setup printed that a rule of theirs reads like keeping old files (archive, keep, do not delete),
   show them the rule, the folders it would cover and the archive folder, and ask. Only on their yes, run
   the printed `setup.py --archive-first` command with the folders they named. No yes, no change: the rule
   stays listed as one nothing checks.
7. Setup also prints other hooks before actions, and connections, by name only. Pass on what it printed. Then
   run `setup.py --connections <tool names>` with the names of the connected tools you have in this session
   (the ones starting `mcp__`), and tell them which kinds are checked. Never open their connection files to
   show addresses or keys. If setup asks about tools whose names do not say what they do, ask the person in one
   question now, and for each answer run `setup.py --tool <name>=sends` (or `=deletes`, `=changes`, `=reads`). Do not
   guess an answer. If another hook could change a command, offer the git hooks.
8. If role files were copied, say that they stay when the plugin is removed, and give them the printed
   `--remove-roles` line.
9. Say how to switch it off, which is theirs to do: set `"kill": true` in `.rulestop/enforcement.json`.
   You are refused if you try to, so that a check is never loosened without them.
10. Last, if setup printed it, ask: "Shall I look at how your files are set up?" On a yes, use the organize
   skill. On a no, run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/organize.py" offer no`, so that nobody asks again.

## Roles

Ready-made agent files: list them with `setup.py --roles`. Copy only the ones the person asks for, with
`--role <name>` (or `--role all`). Nothing that is already there is overwritten.

## Packs

At set-up, ask in the chat, as one question: what do your agents do here: code; websites; messages to people; paid
tools; long jobs with handovers? Several answers are allowed. Then name the packs that fit, one plain line each, with
Safety offered to everyone: code gives Honest reports, Tickets, Slips and Read first; websites, Web pages; messages to
people, Outreach; paid tools, Money; long jobs with handovers, Handover, Door keeper, Disk care and Night watch. Ask for one yes
and switch on only those.

Packs are ready-made checks. List them with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" --packs`.
Switch one on, only on that yes or when the person asks, with `--pack safety`, `--pack honest-reports`, `--pack money`, `--pack outreach`, `--pack web-pages`, `--pack handover`, `--pack door`, `--pack tickets`, `--pack slips`, `--pack disk-care`, `--pack read-first` or `--pack night-watch`. In a project that
was not set up yet, this also sets it up, without asking a reason for merges, pushes or deploys.
Web pages, Handover and Read first need file names from the person, in `.rulestop/packs.json`; their pages in `packs/` show the lines. The person edits it.
You may not switch a pack off or weaken it: give the person the command (`setup.py --pack-off <name>`,
or `--pack <name> --mode warn`) to run in their own terminal, from the project folder.
