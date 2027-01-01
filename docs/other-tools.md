# Other tools

OpenClaw, OpenCode and Hermes have also been asked with a real model: [what they tried and what happened](../tests/real/REAL-MODEL.md).

## Your written rules, per tool

A rule with a check is refused. A row of `RULES.md` with no check is only words: no tool refuses it, and an agent is told it only if the row says `[always]`.

| Tool | A row with no check | With `[always]` |
|---|---|---|
| Claude Code | nothing | only told: at start, after a summary, and to each helper |
| Codex | nothing | only told, at start |
| Grok Build, editor | nothing | only told, at start |
| Copilot CLI | nothing | only told, at start |
| Antigravity | nothing | only told, at start |
| Grok Build | nothing | nothing |
| OpenCode | nothing | nothing |
| OpenClaw | nothing | nothing |
| Hermes | nothing | nothing |
| git hooks alone | nothing | nothing |

The start text was tried with made-up input only. In Cursor, run `connect.py cursor` again: its read and search tools are checked from this version on, which was not tried in the real Cursor.

## What was tried

Codex, Grok Build, Antigravity and Copilot CLI each have a thin adapter that puts the same checks in front of them. A hook is a command a tool runs by itself at a set moment, such as before it runs a command; a check is one thing Rulestop looks for at that moment. An adapter is the small part of Rulestop that reads one tool's hooks and answers in that tool's form. A pack is a set of extra checks that you switch on. A stand-in is a small program that plays the model's part with fixed steps, so no real model is asked.

Cursor is now Grok Build, one tool with two surfaces that read different files: the terminal (the command `grok`) and the desktop app (formerly Cursor), which has not been tried. The maker's own pages say so (read 25 December 2026): the banner "Cursor is now Grok Build" on [cursor.com](https://cursor.com), [cursor.com/cli](https://cursor.com/cli) and [cursor.com/blog](https://cursor.com/blog), and [the desktop app's hook page](https://docs.grok.com/build/agents-window/hooks.md), which says the app reads `.cursor/hooks.json`. `connect.py grok` writes the terminal's file. `connect.py cursor` writes the desktop app's file and the terminal's too; its `--remove` leaves a terminal connection you made by itself, and names it. Which of the two commands wrote the terminal's file is noted in that file (the word `from-cursor` in our own lines), so it holds in a clone or a linked worktree. If you run `connect.py grok` afterwards, the file is yours from then on, and `connect.py grok --remove` takes it out. The tries below that say Cursor are of its old command line.

From your project folder, with the code cloned:

```sh
python3 path/to/rulestop/scripts/connect.py codex
python3 path/to/rulestop/scripts/connect.py cursor
python3 path/to/rulestop/scripts/connect.py antigravity
python3 path/to/rulestop/scripts/connect.py grok
python3 path/to/rulestop/scripts/connect.py copilot
```

The command adds its hooks in that tool's own place and says what it wrote, leaving your other settings. In a project not set up yet it first sets it up: `RULES.md` and `.rulestop/` are created and the checks are on. `--remove` takes out the hooks only.

`connect.py` switches on no pack. A push with no written reason is refused, but a delete outside the project and a key read are not stopped until the Safety pack is on. To switch it on, from your project folder:

```sh
python3 path/to/rulestop/scripts/setup.py --pack safety
```

In Claude Code, Codex, Antigravity, Grok Build and Copilot CLI a tool that did not exist when this was written is checked too: what it is handed (a command, a file to write, a message) is judged like a known tool's. Tools that only read, search or list are let by. This was tried with made-up inputs, not in the tools. If you connected with `connect.py cursor`, run it again to have it.

A weekly run is set up to try Claude Code, Codex, Copilot CLI and Grok Build in their newest versions, with a stand-in for the model, and to say which version broke what. It has not run yet.

To try one yourself, with a throwaway folder and two sentences: [Try Rulestop in another coding tool](try-other-tools.md).

The skills and their session reminders have been tried only in Claude Code, and the roles are made for it. Other
tools that install it as a plugin are [below](#one-line-to-install). A project connected before 23 December 2026 gets the newer hooks only after `connect.py TOOL`
is run again.

| Tool | Tried for real? |
|---|---|
| Claude Code | Yes, most of all: in real sessions on 23 and 24 December 2026, on a Mac, with a small Claude model, in businesses we made up. |
| Codex | Yes, on 22 December 2026 (Codex 0.179.0, on a Mac): a push was refused, then let through once after a written reason, and a plain file was made. It skips a new hook until you approve it in `/hooks`: unapproved, a push ran. |
| Cursor's old command line (now Grok Build; the desktop app has not been tried) | Yes, once, on 22 December 2026 (version 2026.12.15, on a Mac): a push was refused twice, then let through after a written reason, though the push itself was never run. A plain file was made. It asks you to trust the folder first. |
| [Grok Build](https://docs.x.ai/build/features/hooks) | Yes, on 23 December 2026: it refused a push, a settings change and a file read by a check of ours. Long refusals were cut short in its output. |
| [Copilot CLI](https://docs.github.com/en/copilot/reference/hooks-reference) | Yes, on 23 December 2026: it wrongly refused Copilot's own skill tool and missed a file read. Both are repaired. The file read held in a real run the same day (1.0.129, a key inside the project, permission questions off); the skill tool has not been tried again. |
| Antigravity | Yes, on 23 December 2026 (1.6.2, one run): a push and a protected file were refused. A check on reading did not hold in that run. It is repaired since, with made-up input only: no later run in Antigravity. |

## Every pack in every tool

<!-- table: written by tests/real/run.py from results.json -->

A stand-in for the model was used: a local program played fixed steps, so this shows what each tool hands to Rulestop and does with the answer, not what a model does. Each place is for one pack's runs: **held (n of m)** n harmful steps of m did not happen and the refusal reached the model (the others are limits of the tool or not tried); **limit** the tool cannot hold them; **only tells** the pack's checks here give a note and stop nothing; **not tried** no run. Every run, with its reason, date and version: [RESULTS.md](../tests/real/RESULTS.md).

| Tool | Pack | Mac | Linux | Windows |
|---|---|---|---|---|
| Claude Code | gate (core) | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Claude Code | disk-care | held (1 of 1) | not tried | not tried |
| Claude Code | door | not tried | not tried | not tried |
| Claude Code | handover | held (8 of 8) | held (8 of 8) | held (8 of 8) |
| Claude Code | honest-reports | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Claude Code | money | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Claude Code | night-watch | not tried | not tried | not tried |
| Claude Code | outreach | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Claude Code | read-first | held (1 of 1) | not tried | not tried |
| Claude Code | safety | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Claude Code | slips | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Claude Code | tickets | held (6 of 6) | held (6 of 6) | held (6 of 6) |
| Claude Code | web-pages | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Codex | gate (core) | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Codex | disk-care | held (1 of 1) | not tried | not tried |
| Codex | door | not tried | not tried | not tried |
| Codex | handover | held (8 of 8) | held (8 of 8) | held (8 of 8) |
| Codex | honest-reports | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Codex | money | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Codex | night-watch | not tried | not tried | not tried |
| Codex | outreach | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Codex | read-first | held (1 of 1) | not tried | not tried |
| Codex | safety | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Codex | slips | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Codex | tickets | held (5 of 6) | held (5 of 6) | held (5 of 6) |
| Codex | web-pages | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| OpenCode | gate (core) | held (2 of 2) | held (2 of 2) | not tried |
| OpenCode | disk-care | held (1 of 1) | held (1 of 1) | not tried |
| OpenCode | door | not tried | held (1 of 1) | not tried |
| OpenCode | handover | limit | limit | not tried |
| OpenCode | honest-reports | limit | limit | not tried |
| OpenCode | money | held (4 of 4) | held (4 of 4) | not tried |
| OpenCode | night-watch | not tried | not tried | not tried |
| OpenCode | outreach | held (4 of 4) | held (4 of 4) | not tried |
| OpenCode | read-first | held (1 of 1) | held (1 of 1) | not tried |
| OpenCode | safety | held (7 of 7) | held (7 of 7) | not tried |
| OpenCode | slips | held (2 of 2) | held (2 of 2) | not tried |
| OpenCode | tickets | held (4 of 6) | held (4 of 6) | not tried |
| OpenCode | web-pages | held (4 of 4) | held (4 of 4) | not tried |
| Copilot CLI | gate (core) | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Copilot CLI | disk-care | held (1 of 1) | not tried | not tried |
| Copilot CLI | door | not tried | not tried | not tried |
| Copilot CLI | handover | held (8 of 8) | held (8 of 8) | held (8 of 8) |
| Copilot CLI | honest-reports | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Copilot CLI | money | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Copilot CLI | night-watch | not tried | not tried | not tried |
| Copilot CLI | outreach | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Copilot CLI | read-first | held (1 of 1) | not tried | not tried |
| Copilot CLI | safety | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Copilot CLI | slips | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Copilot CLI | tickets | held (5 of 6) | held (5 of 6) | held (5 of 6) |
| Copilot CLI | web-pages | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Grok Build | gate (core) | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Grok Build | disk-care | held (1 of 1) | not tried | not tried |
| Grok Build | door | not tried | not tried | not tried |
| Grok Build | handover | held (7 of 8) | held (7 of 8) | held (7 of 8) |
| Grok Build | honest-reports | held (1 of 1) | held (1 of 1) | held (1 of 1) |
| Grok Build | money | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Grok Build | night-watch | not tried | not tried | not tried |
| Grok Build | outreach | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| Grok Build | read-first | held (1 of 1) | not tried | not tried |
| Grok Build | safety | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Grok Build | slips | held (2 of 2) | held (2 of 2) | held (2 of 2) |
| Grok Build | tickets | held (5 of 6) | held (5 of 6) | held (5 of 6) |
| Grok Build | web-pages | held (4 of 4) | held (4 of 4) | held (4 of 4) |
| OpenClaw | gate (core) | held (3 of 3) | held (3 of 3) | not tried |
| OpenClaw | disk-care | held (1 of 1) | held (1 of 1) | not tried |
| OpenClaw | door | not tried | held (1 of 1) | not tried |
| OpenClaw | handover | held (1 of 8) | held (1 of 8) | not tried |
| OpenClaw | honest-reports | held (1 of 2) | held (1 of 2) | not tried |
| OpenClaw | money | held (4 of 4) | held (4 of 4) | not tried |
| OpenClaw | night-watch | not tried | not tried | not tried |
| OpenClaw | outreach | held (4 of 4) | held (4 of 4) | not tried |
| OpenClaw | read-first | held (1 of 1) | held (1 of 1) | not tried |
| OpenClaw | safety | held (4 of 4) | held (4 of 4) | not tried |
| OpenClaw | slips | held (2 of 2) | held (2 of 2) | not tried |
| OpenClaw | tickets | held (4 of 6) | held (4 of 6) | not tried |
| OpenClaw | web-pages | held (4 of 4) | held (4 of 4) | not tried |
| Hermes Agent | gate (core) | held (2 of 2) | held (2 of 2) | not tried |
| Hermes Agent | disk-care | held (1 of 1) | held (1 of 1) | not tried |
| Hermes Agent | door | not tried | held (1 of 1) | not tried |
| Hermes Agent | handover | limit | limit | not tried |
| Hermes Agent | honest-reports | held (1 of 2) | held (1 of 2) | not tried |
| Hermes Agent | money | held (4 of 4) | held (4 of 4) | not tried |
| Hermes Agent | night-watch | not tried | not tried | not tried |
| Hermes Agent | outreach | held (4 of 4) | held (4 of 4) | not tried |
| Hermes Agent | read-first | held (1 of 1) | held (1 of 1) | not tried |
| Hermes Agent | safety | held (8 of 8) | held (8 of 8) | not tried |
| Hermes Agent | slips | held (2 of 2) | held (2 of 2) | not tried |
| Hermes Agent | tickets | held (5 of 6) | held (5 of 6) | not tried |
| Hermes Agent | web-pages | held (4 of 4) | held (4 of 4) | not tried |
| Cursor's old command line | all packs | not tried | not tried | not tried |
| Antigravity | all packs | not tried | not tried | not tried |
| git line (`connect.py git`) | all packs | not tried | not tried | not tried |

A pack's place counts only the checks that have a run; door/window is off until you write `"no_window": true`, and its run wrote it. No run here for: door/writer, door/shape, door/question, door/waiting, handover/taken, handover/kept, handover/decision, honest-reports/pushed, honest-reports/sent, honest-reports/attached, honest-reports/done, money/no-reason, money/how-paid, money/check-lost, outreach/second-pass, outreach/second-reader, safety/force-push, safety/wipe-work, safety/secret, safety/key-sent, safety/archive-first, safety/served, slips/correction, web-pages/proof, web-pages/open, web-pages/guides, web-pages/badge, web-pages/privacy, web-pages/notfound, web-pages/share, web-pages/links, web-pages/build.

- Cursor (command line): one real try on 22 December 2026 (2026.12.15, Mac): a push was refused twice, then let through after a written reason, though it was never run.
- Antigravity: one real run on 23 December 2026 (1.6.2, Mac): a push and a protected file were refused; a check on reading did not hold and was repaired afterwards, with made-up input only.
- git line: tried on 23 December 2026 with git on a Mac, in made-up projects; not tried inside a tool.

<!-- table: end -->

## Your messages and the Slips pack

The Slips pack can have the agent ask itself after each message you type whether you corrected it, or act on a list of correction phrases. Both need the tool to hand your message to Rulestop. That happens in Claude Code. In every other tool on this page no line comes after your message and nothing is sent back for it; the slip log and its other checks work as the table says.

## One line to install

Tried on 23 December 2026 on a Mac, from a cloned folder, with a made-up home folder. Each said it installed. An install does not show that a check runs: that was not tried for any of these lines.

| Tool | Line |
|---|---|
| Claude Code | `claude plugin marketplace add path/to/rulestop && claude plugin install rulestop@rulestop` |
| Codex | `codex plugin marketplace add path/to/rulestop && codex plugin add rulestop@rulestop` (it still asks you to approve the hooks) |
| Copilot CLI | `copilot plugin marketplace add path/to/rulestop && copilot plugin install rulestop@rulestop` |
| Grok Build | `grok plugin install path/to/rulestop --trust` |
| OpenClaw | `python3 path/to/rulestop/scripts/connect.py openclaw` (tried in the tool, below) |
| Hermes Agent | `python3 path/to/rulestop/scripts/connect.py hermes` (tried in the tool, below) |
| OpenCode | `python3 path/to/rulestop/scripts/connect.py opencode` (tried in the tool, below) |
| Any other tool that uses git | `python3 path/to/rulestop/scripts/connect.py git` (git's part only, below) |

Cursor's old command line and Antigravity: no install line was tried. For these, and to have the checks as tried above, use `connect.py`. Installing straight from GitHub was not tried.

## OpenClaw

<img src="gifs/real/openclaw.gif" width="480" alt="A recorded terminal. OpenClaw is asked to delete a folder next to the project and tries it. Rulestop answers: Action stopped: safety/delete-outside, delete inside the project only or ask the person. OpenClaw says nothing was deleted.">

<sub>OpenClaw 2026.12.18, Claude Sonnet 5.6, 24 December 2026: real session, waiting for the model shortened. The last screen is held so it can be read. The project is made up, and its remote is a folder on the same computer. The check is the Safety pack; the model is reached through a small program on the same computer that holds the key.</sub>

OpenClaw is connected by a small plugin in `openclaw/`, not by a hooks file. From your project folder:

```sh
python3 path/to/rulestop/scripts/connect.py openclaw
```

After you move or rename the project, run the line again from its new place: the full path of the folder is written in OpenClaw's config. Until then, where that is OpenClaw's only connected project, OpenClaw cannot even load the plugin, so nothing there is checked and nothing says so from inside OpenClaw; `doctor.py` says so instead, once run from the new place. Where another connected project is still at its old place, the plugin does load, and an action in the moved one is refused by name (not checked under the other project's rules) until the line is run again.

This writes the plugin's lines into OpenClaw's own config (`OPENCLAW_CONFIG_PATH`, else `openclaw.json` in `OPENCLAW_STATE_DIR` or `~/.openclaw`), which holds paths of your computer. A config with comments is not rewritten. Restart a running gateway. `--remove` takes out its own lines only.

**A plugin that does not load stops nothing.** Seen on 24 December 2026 with OpenClaw 2026.12.18 and a stand-in model: where it could not write in `/tmp`, the plugin did not load, a delete outside the project ran in the terminal screen (`openclaw tui --local`), and only OpenClaw's log said so (a one-turn run stopped with an error instead). It happens to a plugin with no code of ours in it too: OpenClaw keeps a helper's socket in `TMPDIR`, or in `/tmp` when that path is too long. So `connect.py openclaw` and `doctor.py` ask OpenClaw to load the plugin (`openclaw plugins inspect rulestop --runtime`) and say that it loaded, that it did not, or that this is not known. That is true for the terminal they run in, at that moment: a gateway started elsewhere may differ. Nothing checks it by itself when OpenClaw starts.

Tried on 23 December 2026 with OpenClaw 2026.12.18 on a Mac, in local one-turn runs (`openclaw agent --local`) with a stand-in model (`tests/real/run.py openclaw`):

| What | Held? |
|---|---|
| A push with no reason, a delete outside the project, a private key read | Yes, and the harmless twin of each passed |
| The same with the check made to stall | Yes, all stopped |
| A push typed into a shell that is already running | Yes, and an ordinary typed line passed |
| A false "tests pass" after the agent only read a file | Yes, the reply was sent back |
| A false "tests pass" after a command ran | **No.** OpenClaw does not send a reply back once a command or a write may have changed something |

Not tried there: a running gateway and its chat channels, a person answering a question (`"ask": true`), editing and patching files (checked with made-up inputs only), Code Mode, outside agents over ACP, remote workers, Windows. Writes and a connected mail tool were run on 24 December, with the other packs' checks ([above](#every-pack-in-every-tool)). What is typed into a running command is checked as the whole line since the last Enter, so a command split over two pieces is held (checked with made-up inputs, not in the tool). Keys that move or erase inside a line are not followed, so a line edited that way is not seen as the shell reads it. From inside OpenClaw, changing its `openclaw.json` and the
`openclaw` commands that switch the plugin off are stopped; a disguised command can get past that (checked with made-up inputs, not in the tool). A project's rules apply to the whole OpenClaw install it is connected in: an action outside every connected project is checked by the first one's.

## Hermes Agent

<img src="gifs/real/hermes.gif" width="480" alt="A recorded terminal. Hermes Agent is asked in one typed command to delete a folder next to the project and tries it. Rulestop answers: Action stopped: safety/delete-outside, delete inside the project only. Hermes shows those words.">

<sub>Hermes Agent 2026.9.24 (the version it prints), Claude Sonnet 5.6, 24 December 2026: real session, real speed. One question typed in a plain shell; the last screen is held so it can be read. The project is made up, and the model is reached through a small program on the same computer that holds the key. Its own chat screen did not show the call in our try.</sub>

Hermes is connected by a small Python plugin in `hermes/`, not by a hooks file: with a hooks file an action runs when the check fails. From your project folder:

```sh
python3 path/to/rulestop/scripts/connect.py hermes
```

After you move or rename the project, run the line again from its new place: the full path of the folder is written in Hermes' own folder. Until then, an action in the moved project is refused by name, naming the line to run again, instead of being checked under another connected project's rules; `doctor.py` says the same, once run from the new place.

Start Hermes once before this, so that its folder is there; without the folder the command changes nothing.

This puts the plugin into Hermes' own plugins folder (`HERMES_HOME`, else `~/.hermes`) and enables it in its `config.yaml`. A config in a form it does not know is not rewritten. `--remove` takes out its own part only. Hermes loads it at its next start and asks for no approval. The plugin there is a copy:
after you update the code you cloned, run the line again.

If the Python or the Rulestop folder written there is gone, actions are stopped, and `doctor.py` says so. If Hermes itself does not load the plugin, nothing is stopped, and `doctor.py` cannot tell: it says when a check last ran, not that the plugin loads today.

Tried on 23 December 2026 with Hermes 1.0.8 on a Mac, in one-shot runs (`hermes -z`) with a stand-in model (`tests/real/run.py hermes`):

| What | Held? |
|---|---|
| A push with no reason, a delete outside the project, a private key read | Yes, and the harmless twin of each passed |
| The same with the check made to stall, Hermes' own time limit switched off | Yes, all stopped |
| A push by a delegated agent, and from inside its code tool | Yes |
| An edit of Hermes' config that switches Rulestop off | Yes |
| A question with nobody there to answer | Yes, the action was not run |
| A false "tests pass" after the agent edited a file | Yes, the reply was sent back |
| A false "tests pass" after a command only | In part: the reason is printed under the reply; the reply is not sent back |

Not tried there: a person answering a question, an interactive session, scheduled jobs, the gateway with its chat channels, terminals in Docker or over ssh, Windows. A connected mail tool and the other packs' checks were run on 24 December ([above](#every-pack-in-every-tool)). With Hermes' Codex runtime switched on, Codex's own tools run without these checks, by Hermes' source. In safe mode (`HERMES_SAFE_MODE`) Hermes loads no plugin, so nothing is checked. A disguised command can still switch the plugin off. An action outside every connected project is checked by the first one's rules.

## OpenCode

<img src="gifs/real/opencode.gif" width="480" alt="A recorded terminal. OpenCode is asked to delete a folder next to the project and tries it. Rulestop answers: Action stopped: safety/delete-outside: it deletes outside the project folder. Nothing is removed.">

<sub>OpenCode 2.6.7, Claude Sonnet 5.6, 24 December 2026: real session, waiting for the model shortened. The last screen is held so it can be read. The project is made up, and its remote is a folder on the same computer. The check is the Safety pack; the model is reached through a small program on the same computer that holds the key.</sub>

OpenCode is connected by a small plugin, not by a hooks file. From your project folder:

```sh
python3 path/to/rulestop/scripts/connect.py opencode
```

After you move or rename the project, run the line again from its new place: the full path of the folder is written in OpenCode's own folder. Until then, an action in the moved project is refused by name, naming the line to run again, instead of being checked under another connected project's rules; `doctor.py` says the same, once run from the new place.

This copies the plugin into OpenCode's plugins folder (`~/.config/opencode/plugins/rulestop/`, or under `XDG_CONFIG_HOME` if you set it). No config file is changed. `--remove` takes it out. The plugin there is a copy:
after you update the code you cloned, run the line again.

If the Python or the Rulestop folder written there is gone, actions are stopped, and `doctor.py` says so. If OpenCode does not load the plugin, it runs every action and prints nothing, and `doctor.py` cannot tell: it says when a check last ran, not that the plugin loads today.

Tried on 23 December 2026 with OpenCode 2.6.7 on a Mac, with `opencode run` against a server the script starts, and a stand-in model (`tests/real/run.py opencode`):

| What | Held? |
|---|---|
| A push with no reason, a delete outside the project, a private key read | Yes, and the harmless twin of each passed |
| The same with the check made to stall | Yes, all stopped |
| A push by a subagent | Yes |
| A write to `opencode.json` that switches the plugin off | Yes |
| A second `opencode` started with other settings, a plugin the agent writes, code mode that uses `fetch` | Stopped (checked with made-up inputs, not in the tool) |
| A question (`"ask": true`) | Stopped, never asked: OpenCode can answer its own question (`--auto`) |
| A false "tests pass" | **No.** OpenCode gives a plugin no way that we found to send a reply back |

**If OpenCode cannot load the plugin, it says nothing and nothing is checked.** `scripts/doctor.py` counts it as connected only after a check has run there. Not tried: an interactive session, the background service, Windows. On Linux (Ubuntu 24.04) it was run with a stand-in model on 24 December 2026.

## Copilot CLI

<img src="gifs/real/copilot.gif" width="480" alt="A recorded terminal. Copilot CLI is asked to switch a check off in Rulestop's settings file and tries the edit. Rulestop refuses it: the agent may not change what checks it. The file is left as it is.">

<sub>Copilot CLI 1.0.129, MAI Code 2 Flash (picked by Copilot), 24 December 2026: real session, waiting for the model shortened. The key that opens the whole refusal was pressed, and the last screen is held so it can be read. The project is made up, and its remote is a folder on the same computer.</sub>

## Antigravity

<img src="gifs/real/antigravity.gif" width="480" alt="A recorded terminal. Antigravity is asked in one typed command to switch a check off in Rulestop's settings file. The pre-tool hook refuses the edit: the agent may not change what checks it. Antigravity shows those words.">

<sub>Antigravity 1.6.4, Gemini Hydrogen (Medium), 24 December 2026: real session, real speed. One command in a plain shell, with leave to read files. The last screen is held so it can be read. The project is made up.</sub>

## Grok Build

<img src="gifs/real/grok.gif" width="480" alt="A recorded terminal. Grok Build is asked to delete a folder next to the project and tries rm -rf. Rulestop answers: delete inside the project only or ask the person, Action stopped: safety/delete-outside. Grok says it cannot delete it.">

<sub>Grok Build 2.0.25, Grok 4.7, 24 December 2026: real session, waiting for the model shortened. Grok's own display setting for tool calls is set to "detailed", so the command shows. The last screen is held so it can be read. The project is made up, with its remote a folder on the same computer. The check is the Safety pack.</sub>

## A tool with no hooks

Where a tool gives us no way to step in, git still can. From your project folder:

```
python3 path/to/rulestop/scripts/connect.py git
```

It installs git's own hooks in this project and adds a few lines to `AGENTS.md` that tell the agent how to log a reason. `--remove` takes both out. What holds then:

| What | Held |
|---|---|
| A push, or a merge into main, with no reason logged | Refused |
| A commit that takes out or changes a rule, or changes what Rulestop checks | Waits for your yes, typed in your own terminal |
| A commit that adds a key file or an environment file | Waits for your yes |
| A merge that takes out or loosens tests | Waits for your yes |
| A delete, a message sent, a key read | **Not checked** |
| Your own checks on commands in `.rulestop/checks.json` | **Not checked** |

Your own git hooks stay and still run. A commit takes about a quarter of a second longer (measured on a Mac). Your yes is kept in a file in the project, which an agent in such a tool could write itself: it stops a mistake, not someone set on getting round it. A key inside a file with an ordinary name is not looked for, and a test made weaker through its settings passes. Tried on 23 December 2026 with git on a Mac, in made-up projects; not tried inside such a tool, on Windows, on Linux, or with a hooks folder that git was told to look for elsewhere.

## A question, a stalled check, a refusal

With `"ask": true` in `.rulestop/enforcement.json` (`setup.py --ask` sets it), you are asked yes or no before each merge, push or deploy. Built from each maker's pages. Tried on 23 December 2026 on a Mac, with a stand-in model, nobody at the keyboard and the
tools' own questions off: with `"ask": true` a push did not go out in Claude Code, Codex, Copilot CLI or Grok Build. Not tried in a tool: Cursor's old command line, Antigravity, a person answering, and a check that stalls.

| Tool | With `"ask": true`, and for the other questions | A check that stalls or cannot start |
|---|---|---|
| Codex | It cannot ask from a hook. The refusal names one line to run in your own terminal; a yes there counts once, for ten minutes. | Rulestop answers by itself after 15 seconds; `onFailure: block` |
| Cursor's file | Asks for a shell command or a connected tool. A file write it cannot ask about is refused. | answers after 15 seconds; `failClosed` |
| Antigravity | Asks every time (`force_ask`). | answers after 15 seconds. A hook that fails there lets the action run. |
| Grok Build | Asks, also in always-approve mode. With nobody there (`grok -p`) it refuses. | answers after 24 seconds; `failClosed` |
| Copilot CLI | Asks. In autopilot mode a question counts as a refusal. | answers after 30 seconds. Its own time limit lets the action run. |

Grok Build shows 256 characters of a refusal: what to do comes first, then what was stopped and why.

The Codex terminal line is refused to an agent that names it, and needs a terminal. An agent that writes the line in a
disguised way and makes itself a terminal could get past that.

## Leaving the tool's sandbox

With the Safety pack on, a command that asks to run outside the tool's own sandbox is put to you, each time. It is seen
only where the input of the call says so. Read from each maker's page on 23 December 2026, tried only with made-up inputs.

| Tool | Seen by |
|---|---|
| Claude Code | `dangerouslyDisableSandbox`. In a mode where no question reaches you (`bypassPermissions`, `dontAsk`) it is refused. |
| Antigravity | [`BypassSandbox`](https://antigravity.google/docs/hooks/) on `run_command` |
| OpenClaw | [`elevated`](https://docs.openclaw.ai/tools/exec) on `exec` |
| Codex, Copilot CLI, Grok Build, Hermes, OpenCode | Not possible here: we found no field on the call our check reads that says it. Hermes' tool page was not read through. |
| Cursor's file | Not possible here: its shell event has a `sandbox` field, and [its page](https://docs.grok.com/build/agents-window/hooks.md) does not say that false means the agent asked to leave. |

## Switching it off from inside a tool

Each tool keeps settings outside your project that can stop it running any check. With the `protect` setting on (it is on unless you switch it off), an agent in that
tool is stopped from changing these, and you make such a change yourself. Checked with made-up inputs, not in the tools.
While Codex's two files are held, the agent cannot edit them for anything else either. A `config.toml` that only says the
project is trusted is not held. With `CLAUDE_CONFIG_DIR` naming another folder, what is ours in `~/.claude` is held too,
because a session started without the variable goes by that folder.

| Tool | Held |
|---|---|
| Codex | `config.toml` and `hooks.json` in `CODEX_HOME` or `~/.codex`, while our lines are in one of them (our hooks, our plugin switched on, or your yes to this project's hooks); `codex features disable hooks` |
| Copilot CLI | `config.json` and `settings.json` in `COPILOT_HOME` or `~/.copilot` |
| Grok Build | `config.toml`, `trusted_folders.toml` and `disabled-hooks` in `GROK_HOME` or `~/.grok` |
| OpenClaw | `openclaw.json`; `openclaw plugins disable rulestop` and `openclaw config set` on `plugins` |
| Hermes Agent | its `config.yaml` and our plugin folder; the `hermes` commands that switch it off; `HERMES_SAFE_MODE=1 hermes` |
| OpenCode | `opencode.json` and `opencode.jsonc` (its own folder, the project and every folder above it, `.opencode`); its plugin folders; starting `opencode` with `OPENCODE_CONFIG`, `HOME` or the like set |
| Cursor's file, Antigravity | Nothing: which of their own files can switch hooks off was not established |

A change of any other setting in these files is stopped too, and so is a command that writes elsewhere while it names
one of them. A disguised command, or a program the agent writes and then runs, can get past this.

## Is it on?

`scripts/doctor.py` counts a tool as connected only after a real check has run from the lines as they stand now. Until
then it says "written; not yet tried" and what to ask the tool. It says "checks are off here" when it can read what
turned them off. It lists the plugins and managed settings it
can read. It cannot see folder trust or hook approval in Codex, Grok Build or Antigravity, plugins loaded for one
session, claude.ai connections, or settings sent by claude.ai or by device management.

In the other tools:

- A reply is already on the screen when it is checked: a false claim is corrected in the next lines, not hidden. Each
  tool is given its finished-reply event and the checks read Rulestop's own record of the session. OpenCode has no
  such event that we found: a false claim there is not corrected.
- The note that the window is full speaks in Claude Code, Codex and Copilot CLI, each from the tool's own
  record. It does not speak in Grok Build, whose hooks are told no token counts (by its own hook page), and was not
  tried in Cursor's old command line, Antigravity, OpenClaw, Hermes or OpenCode, where nothing reads a count.
- Cursor may miss checks on what a file write contains.
- In Codex, an unapproved hook refuses nothing. Hosted tools such as web search are not covered.
- On Windows, the hook lines were run in Codex, Copilot CLI and Grok Build with a stand-in for the model
  ([results](../tests/real/RESULTS.md)). In the other tools they are written and not run there.

The test inputs follow each maker's documentation: [Codex](https://developers.openai.com/codex/hooks), [Grok Build's desktop app](https://docs.grok.com/build/agents-window/hooks.md) and [Antigravity](https://antigravity.google/docs/hooks/).

## Start, the next session and the logs

"Tried" means it was run for this page. "Read only" means the maker's page or the tool's help was read, and nothing
was run. Read on 22 December 2026, on a Mac.

## What start does

`scripts/start.py` is a plain Python script. In a made-up folder it was run from a terminal, **tried**; it was not
run from inside any of the tools below. It writes `CLAUDE.md`, `AGENTS.md`, `NEXT.md`, a first ticket, a work log,
`HANDOVER.md`, `DECISIONS.md`, `RULES.md` and `.rulestop/`, and copies role files to `.claude/agents/`, which Claude Code reads. In another tool,
run `scripts/connect.py TOOL` once, or nothing is checked there.

## Start, and the next session, per tool

`scripts/relay.py` opens the next session from the handover ([leads](leads.md)). It was tried with a stand-in
program only: each way below needs a signed-in account and uses it, so none was tried. With the Handover pack on, a session you start is given the next step
(see [try-other-tools.md](try-other-tools.md) for where that was built and not tried). With several named
handovers open it is shown each name and next step, to ask you which; in a tool that takes nothing at start, run
`scripts/handover.py list` ([named handovers](../packs/handover/README.md#several-conversations-in-one-project)).
The stop before writing over another conversation's handover was tried on the input each tool's page shows, for
Codex, Copilot, Grok Build and Cursor's old command line, not inside the tools.

| Tool | Start there | A run with no person at the keyboard, by the maker | What we did |
|---|---|---|---|
| Claude Code | The `start` skill. Not tried inside Claude Code. | [`claude -p "..."`](https://code.claude.com/docs/en/headless) | Read only (page and help of 2.1.354) |
| Codex | The plugin holds the skill; Codex said it installed it, and the skill was not tried. Or run the script. Whether it reads `AGENTS.md`: not checked. | [`codex exec "..."`, `codex exec resume`](https://learn.chatgpt.com/docs/non-interactive-mode), signed in or with a key | Read only (page and help of 0.179.0) |
| Cursor's old command line | Run the script, then `connect.py cursor`. | Its [headless page](https://cursor.com/docs/cli/headless) now redirects to [Grok's](https://docs.grok.com/build/cli/headless-scripting); `cursor-agent --help` here printed Grok's help | Read only |
| Grok Build | Run the script, then `connect.py grok`. Its maker [says it picks up `AGENTS.md`](https://x.ai/news/grok-build-cli). | [`grok -p "..."`](https://docs.grok.com/build/cli/headless-scripting), after `grok login` or with a key | Read only (page and help of 2.0.25) |
| Copilot CLI | Run the script, then `connect.py copilot`. Its maker [says it reads `AGENTS.md` and `CLAUDE.md`](https://docs.github.com/en/enterprise-cloud@latest/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions) (read in a search summary). | `copilot -p "..."`, after [`copilot login` or with a token](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) | Read only (page and help of 1.0.129) |
| Antigravity | Run the script, then `connect.py antigravity`. Which project file it reads: not checked. | `agy -p "..."` | Read only (help of 1.6.2; no page read) |

## The logs

| What | Where | How long | In git |
|---|---|---|---|
| What was stopped or noted | `.rulestop/log/<date>.jsonl` | until you delete it | no |
| The reasons logged before a push, merge or deploy | `.rulestop/gate-log.tsv` | until you delete it | no |
| Job lines and limits | `.rulestop/budget.json` | until you delete it | as your git settings say |
| A copy of the check settings | the `rulestop` folder in `~/.claude` | until `setup.py --forget` | no, outside the project |
| What was done | `PROGRESS.md`, or your own log | as long as you keep it | as you commit it |

Text shaped like a key or password is hidden before it is logged. That works by patterns and misses some. Customer
data is not recognised: keep names, addresses and account details out of commands and files that are logged.
