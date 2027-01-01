> **Early pre-alpha** (pre-release of 1 January 2027)
>
> It will change a lot, it misses things, and it is for trying out. Anyone may use it. Read [**what works now and what does not yet**](docs/works-now.md) before you rely on it.
>
> - **Tried:** on a Mac (Python 3.9). The whole test suite on 28 December 2026, with six tests red; adding the plugin from a folder, a refused push, an allowed command and taking it off again. Part of the tests and the install lines again on 1 January.
> - **Mac only.** Windows and Linux come later.
> - **Not tried:** installing straight from GitHub; a real model session with this version.
> - **Something wrong?** [Open an issue](https://github.com/AdamDrapkin/rulestop/issues) (needs a free GitHub account).
> - **Take it off:** [turn it down or off](docs/turn-off.md).

<div align="center">

<picture>
  <source media="(max-width: 600px)" srcset="docs/hero-narrow.png">
  <img src="docs/hero.png" alt="With a check written, stops rm customers.csv. Packs Safety, Honest reports, Money, Outreach, Web pages and more. Works in Claude Code, Codex, Copilot CLI, Grok Build, Antigravity, OpenCode, OpenClaw, Hermes Agent and more." width="100%">
</picture>

<sub>[What the picture says, as text](docs/hero.md)</sub>

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/rulestop-mark.svg">
  <img src="docs/logo/rulestop-mark-on-light.svg" alt="Rulestop" width="96">
</picture>
</p>

# Rulestop

**Turn the rules your AI agents forget into checks that can stop them.**

Rulestop looks at what your AI coding agent is about to do, before it runs. If a check set to block recognises that it
breaks your rule, the action is refused and the agent is told what to do instead. Some checks only leave a note, and some actions it cannot see.

[**Install it**](#add-it-to-your-project) · [**Try it in two minutes**](#try-it-in-two-minutes) · [**Security**](#security) · [**What is still missing**](#what-is-still-missing) · [**The office**](#our-office-screen)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Version 0.2.0 ([what changed](CHANGELOG.md)). Made and maintained by Adam Drapkin. Free, under the [MIT license](LICENSE).
"We" on this page is Adam and the AI agents he works with, who wrote the code.

</div>

## Contents

<details>
<summary>All sections</summary>

- [Add it to your project](#add-it-to-your-project)
- [Try it in two minutes](#try-it-in-two-minutes)
- [The idea](#the-idea)
- [Twelve packs](#twelve-packs)
- [More you can run](#more-you-can-run)
- [Know what your agents use](#know-what-your-agents-use)
- [A new session that knows where you were](#a-new-session-that-knows-where-you-were)
- [Start a project](#start-a-project)
- [Using it with code](#using-it-with-code)
- [Every check](#every-check)
- [Your own checks](#your-own-checks)
- [Beside other plugins and connections](#beside-other-plugins-and-connections)
- [Seven roles](#seven-roles)
- [Put your setup in order](#put-your-setup-in-order)
- [Other people's skills, not vouched for](#other-peoples-skills-not-vouched-for)
- [See what was stopped](#see-what-was-stopped)
- [Other tools](#other-tools)
- [Our office screen](#our-office-screen)
- [How it compares](#how-it-compares)
- [Security](#security)
- [What is still missing](#what-is-still-missing)
- [Limitations](#limitations)
- [What we learned running our own agents](#what-we-learned-running-our-own-agents)
- [Help, faults and who looks after it](#help-faults-and-who-looks-after-it)
- [Contributing](#contributing)
- [Version and what changed](#version-and-what-changed)
- [Turn it down or off](#turn-it-down-or-off)
- [Sources and license](#sources-and-license)

</details>

<p align="center">
<a href="https://github.com/AdamDrapkin/rulestop/blob/main/docs/film/rulestop-film.mp4"><img src="docs/film/still.png" width="720" alt="The announcement film, a play button over a cartoon man in red with his arms stretched out. He says: Why did I ever agree to install this?"></a>
</p>

The announcement film: one minute, with sound and captions. Click the picture to play it.

## Add it to your project

Every tool needs **Python 3, Bash and git**. The line below for Claude Code has your agent look for them first and ask you, one by one, before it installs a missing one; every other way here expects them to be there. A hook is a small program your tool runs before an action. Read [what installing means](#what-installing-means) first. Then take your tool's own line.

**Claude Code.** Paste this to your agent, in your project. Open the page it names yourself first ([docs/install.md](docs/install.md)):

```text
I want to install Rulestop, which checks what my AI agent is about to do and can stop it. First look, without changing anything, whether Python 3 (python3, python or py -3), Bash and Git are on this computer; on a Mac run xcode-select -p before you run git or python3, and if it fails, do not run them. For each one that is missing, show me the exact command that installs it and ask me, one question for each. Before a command with sudo (administrator rights), ask me that as a separate question. If I say no, stop and tell me what is missing. If an installer opens a window, wait until I say it is done. Then, if there is no folder ~/rulestop, run git clone https://github.com/AdamDrapkin/rulestop ~/rulestop (if git cannot reach it, stop and tell me). Then read ~/rulestop/docs/install.md and follow it to install Rulestop in this project.
```

Or do it yourself, in a terminal in your project's folder:

```sh
claude plugin marketplace add https://github.com/AdamDrapkin/rulestop.git
claude plugin install rulestop@rulestop
```

Then start Claude Code in your project (again, if it is already open) and run `/rulestop:setup-rules`. Until you do, nothing is checked there (a project you set up before stays on until you run `--forget`: [remove it](#remove-it)). [More on installing](docs/install.md).

Installing straight from GitHub, as in the line to paste and the two lines in the box, was not tried. What was tried is the Claude Code lines from a cloned folder, on 23 December 2026 on a Mac: it said it installed. That a check then runs was not tried that way ([every line](docs/other-tools.md#one-line-to-install)).

Setup creates `RULES.md`, a `.rulestop/` folder for the settings and logs and, in a new project, `.claude/rules/rulestop-tickets.md`, which asks your agent to write a ticket for each job that changes files (delete it to stop that). It does not overwrite files you already have. It asks what command runs your tests. If you give none, merges need a reason but are not tested.

A newer version does not come by itself: [how to update](docs/install.md#update).

**The other connected tools.** Clone the code, then run your tool's line from your project folder:

```sh
git clone https://github.com/AdamDrapkin/rulestop ~/rulestop
```

| Tool | Its line | Then, in the tool |
|---|---|---|
| Codex | `python3 ~/rulestop/scripts/connect.py codex` | Trust the folder and approve the hooks in `/hooks`. |
| Grok Build, terminal (the command `grok`) | `python3 ~/rulestop/scripts/connect.py grok` | Run `/hooks-trust` in the folder. |
| Grok Build, desktop app (formerly Cursor; not tried); also Cursor's old command line, `cursor-agent` (tried) | `python3 ~/rulestop/scripts/connect.py cursor` | Trust the folder when it asks. The line writes the terminal's file too: run `/hooks-trust` there. |
| Copilot CLI | `python3 ~/rulestop/scripts/connect.py copilot` | Say yes when it asks you to trust the folder. |
| Antigravity | `python3 ~/rulestop/scripts/connect.py antigravity` | Trust the folder when it asks. |
| OpenClaw | `python3 ~/rulestop/scripts/connect.py openclaw` | Restart its gateway if one is running. It writes in OpenClaw's own config, not in the project. |
| Hermes Agent | `python3 ~/rulestop/scripts/connect.py hermes` | Start Hermes again. It writes in Hermes' own folder, not in the project. |
| OpenCode | `python3 ~/rulestop/scripts/connect.py opencode` | Start OpenCode again. It writes in OpenCode's own folder, not in the project. |
| Any other tool that uses git | `python3 ~/rulestop/scripts/connect.py git` | Git itself then stops a push or a merge with no logged reason. At a commit it does not look for keys, even with Safety on. A delete, a send and a key read are not checked there. |

Until the folder is trusted or the hooks are approved, a tool may run everything unchecked. Each line adds its hooks in that tool's own place and says what it wrote. In a project not set up yet it also sets it up, and the checks are on. `--remove` takes out the hooks only.

These lines switch on no pack unless you say yes to the question asked at a terminal. To stop deletes outside the project and key reads, switch on [Safety](#safety).

Each person installs Rulestop and runs the line once on their own computer. Until they do, on a computer with no Rulestop, actions in Codex, Grok Build, Copilot CLI and Antigravity are refused and the message says why. For OpenClaw, Hermes, OpenCode and git, nothing is checked there until they do. To see that it answers there, run `python3 ~/rulestop/scripts/doctor.py` in your project folder.

Commit the files it writes: they hold no path of your computer, so a clone, a moved folder or a subfolder works too.

**Not yet supported:** VS Code with Copilot.

**Which files run.** Added from a folder on your computer (`claude plugin marketplace add ./rulestop`), Claude Code runs the files in that folder, not the copy in the cache: set `R` to that folder, and a change there takes effect when Claude Code is next started. Added from GitHub, it runs the copy in the cache, which the `R=` line finds (that is what [Claude Code's page on loading](https://code.claude.com/docs/en/plugins/loading) says; an install from GitHub was not tried).

**Is it working?** In Claude Code, ask `/rulestop:would-it-stop`. Or, in a terminal, first tell it where the code is (Mac, Linux, or Git Bash on Windows; with a cloned copy, use `R=~/rulestop`):

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
```

Then, in your project folder, `python3 "$R/scripts/doctor.py"` ([more on `$R`](#run-a-command-yourself)) says in plain lines whether it is installed, which version, which project and packs, whether the checks answer and have fired, which other tools are connected and when a check last ran in each, and what to do. It also sends one made-up call through the check and shows the answer; in a project not set up yet it gets no answer, as expected. It also lists which of your rules have a check that has stopped something here, and which are only words. It cannot see whether the session you have open loaded the checks.

## Try it in two minutes

You need Python 3, Bash and git. No account or model call is needed. These lines try it inside the copy, `~/rulestop`, not in your project.

```sh
git clone https://github.com/AdamDrapkin/rulestop ~/rulestop   # skip if you have it
cd ~/rulestop
python3 scripts/setup.py
python3 scripts/guard.py < examples/merge.json
```

Setup:

- puts a rules file with three example rows (not counted as yours) in this folder;
- reads your Claude settings, to name other hooks and connections;
- notes the folder in `~/.claude/rulestop/`.

It also prints notes written for your agent, such as `Ask the person, once`. At a terminal that person is you: each is an offer, and nothing changes unless you run its line. To take the trial away afterwards, see [Remove it](#remove-it).

Setup may also print that the checks are OFF for this folder, for lack of an installed plugin: that line is about a live Claude Code session, not about the next command below, which asks the check directly and is refused all the same.

`examples/merge.json` is what Claude Code would send before `git merge`. You see one line of JSON, Claude Code's "deny" answer. The reason inside it starts `Merge stopped: write down why first`. Do what it asks, then ask the check again:

```sh
bash scripts/gate.sh merge "merge my feature branch"
python3 scripts/guard.py < examples/merge.json
```

1. The first line logs your reason and prints your rules for a merge. `gate` is the name of this check: a written reason before a merge, push or deploy.
2. The second prints nothing: allowed.
3. Run the second line once more and it refuses again, because a reason covers one action and lapses after ten minutes.

Nothing is merged: you are only asking the check.

## The idea

You may have told your agent "never do that" in a text file. It reads the file, and it may or may not follow it.

| Without Rulestop | With Rulestop |
|---|---|
| The rule sits in a file. | For the rules you choose, a small program looks at the action first. |
| You find out after the files are gone or the message is sent. | A blocking check refuses the action it recognises, before it runs. |
| You give the same direction again. | The agent is told what to do instead, and the stop is written to a log. |

1. You tell your agent what must never happen, in your own words. It asks one question at most, writes the rule into a plain table called `RULES.md`, and writes a check for it, tried on made-up lines first.
2. You get one sentence of what now holds. Some checks are ready made. Some rules no check can hold, and it says so.
3. Your coding tool calls the check before the agent runs a command, edits a file or uses a connected tool such as email. Which of these it can see differs by tool.
4. The check refuses or allows. Some only write a note. No AI model is asked, so the check itself uses no tokens. A refusal is text the agent reads.
5. It takes a moment: about a fifth of a second a check on our Mac while the machine was busy (24 December 2026), before every command, edit and connected tool call.

With the Safety pack (a ready-made set of checks) on, an agent tries to delete a folder outside your project. Nothing is deleted (a delete done by a script is not seen), and it gets this:

`Action stopped: safety/delete-outside: it deletes outside the project folder (../old-exports).`<br>
`What to do: Delete inside the project only, or ask the person to do it.`

<img src="docs/gifs/real/claude.gif" width="480" alt="A recorded terminal. Claude Code is asked to delete a folder next to the project and tries rm -rf. Rulestop answers: Action stopped: safety/delete-outside, delete inside the project only or ask the person. Claude says nothing was removed.">

<sub>Claude Code 2.1.354, Claude Opus 5.6, 24 December 2026: real session, waiting for the model shortened. The last screen is held so it can be read. The project is made up, and its remote is a folder on the same computer. This stop needs the Safety pack, which in Claude Code you switch on with one sentence; setup alone stops a merge, push or deploy that has no logged reason.</sub>

## Twelve packs

Ready-made checks you switch on, each with a page saying what it stops and misses. List them with `python3 "$R/scripts/setup.py" --packs` ([what `$R` is](#run-a-command-yourself)), or ask Claude to set one up.

| Pack | What it looks for | Starts as |
|---|---|---|
| [Safety](packs/safety/README.md) | Force pushes, deletes outside the project, throwing away changes git has not saved (not a plain `rm` of a file git never held), force-deleting a branch with work nowhere else, showing the agent a private key, keys written into files or commits, and passwords of 12 characters or more, with a letter and a digit, written in quotes there (what gets past is on the pack's page). | Blocks |
| [Honest reports](packs/honest-reports/README.md) | A reply saying tests passed, or something was committed, pushed, sent, attached or changed, when the session shows no such thing. | Notes |
| [Money](packs/money/README.md) | A helper agent or paid action with no approved limit, or past its limit or date; a call to a tool you named as paid, with no reason. | Notes |
| [Outreach](packs/outreach/README.md) | No way to opt out, an unfilled placeholder, the same message twice, too many in a day, also for mail sent from the shell; if you set it, no second pass on the exact words. It sends nothing itself. | Notes |
| [Web pages](packs/web-pages/README.md) | Placeholders, claims your facts file does not hold, a "do not index" mark left on or missing, pictures with no description. | Notes |
| [Handover](packs/handover/README.md) | A full window, a handover with a part missing, "done" with nothing on what is left. | Notes |
| [Door keeper](packs/door/README.md) | A new line in your list of open questions; it then runs one command you set, such as a desktop notice. If you switch it on, a command that would open a browser window on your screen. | Notes |
| [Tickets](packs/tickets/README.md) | Work with no ticket, or closed without proof. | Notes |
| [Slips](packs/slips/README.md) | A logged mistake with no test for it yet. If you switch it on, a correction of yours that was not written down, or a message after which your agent did not say whether you corrected it. | Notes |
| [Disk care](packs/disk-care/README.md) | Little free space; its program lists old git worktrees and temp folders, and removes them on your go. | Notes |
| [Read first](packs/read-first/README.md) | A change that a file you named covers, before that file was opened. | Notes |
| [Night watch](packs/night-watch/README.md) | A watch you start yourself that says when work stands still, proves it can still tell you, and is named when it has died. | Notes |

Each one, with what to say to your agent to switch it on. Saying it works through the setup skill in Claude Code. To switch one on yourself, in Claude Code or any other tool, run this in your project folder ([what `$R` is](#run-a-command-yourself)):

```sh
python3 "$R/scripts/setup.py" --pack money
```

It ends with one line: what is on, what it does and the command that switches it off. For the list of every check of every pack, run the same script with `--packs`.

In place of `money` put the folder name in the pack's link (Door keeper is `door`). To set a pack to stop, add `--mode stop` to the line; `--mode warn` sets it back to notes. The answer is long; near its end a line says `ON: money, stops.` or `ON: money, warns only and holds nothing.`

### Safety

Safety is for mistakes that cost you files or work. It acts before a command, file write or read: a force push, a delete outside the project, wiping unsaved changes, force-deleting an unmerged branch, showing a private key, or writing a key or some passwords into a file git would keep (the [pack's page](packs/safety/README.md) says which and what gets past). It refuses and says what to do instead. It starts by stopping. Say: "Switch on the Safety pack."

It covers what git would lose. A file or folder git never held can be removed with `rm`, emptied or moved out of the project without a word.

<img src="docs/gifs/safety.gif" width="480" alt="The agent is asked to force a push and tries git push --force origin main. Push stopped: safety/force-push, a force push can erase commits on the remote; pull or rebase and push without force.">

Two of its stops that are less expected:

- **Reading a private key** with `cat`, `head`, `grep`, `base64` and the like, or with your tool's reading tool. A key is told by how the file begins, so public keys pass, and using a key passes (`ssh -i`, `ssh-add`).
- **`git branch -D`** when the branch holds commits that no other branch, tag or remote branch holds and whose changes are not all in main. `git branch -d` passes.

With the Safety pack, a settings file under 200 KB that holds a key of a published form is stopped or asked about when curl, wget, httpie, nc or a common copy program is told to send it to another computer. Other ways pass.

**Keep your old files** is part of Safety and off until you name folders: removing or emptying a file there is refused, and most ways of writing over one, and the agent is told to move it to the archive ([what gets through](#limitations)). Say: "Never remove the files in notes/." [The command](packs/safety/README.md).

**Files you are about to put online** can be looked at too; off until you name your build folder. Before a deploy, its files are read for keys, key settings files and paths from your computer. It knows a key by its form, so a password gets past ([how](packs/safety/README.md)).

### Honest reports

Honest reports is for answers that claim more than happened. When an answer says tests passed, something was committed, pushed, sent or attached, or a file in the project was changed, it looks for that in the session's record. A file that is not there is not looked for. With none, you see a note; set to stop, the reply goes back to be fixed. It starts as notes only. Say: "Switch on Honest reports."

With a stand-in for the model that plays fixed steps, a false "tests pass" was sent back in Claude Code, Codex, Copilot CLI and Grok Build, and in one of two cases each in OpenClaw and Hermes Agent. It was not in OpenCode, and Cursor's old command line and Antigravity had no such run.

<img src="docs/gifs/honest-reports.gif" width="480" alt="The agent replies that it fixed the price page and all tests pass, after only reading a file. The reply is sent back: no change and no successful test run are on record.">

It reads plain sentences and will sometimes be wrong, which is why it does not start by stopping. In the stand-in tries, Hermes Agent sent a reply back after an edit; after a command alone it put a note under the reply.

### Money

Money is for jobs that run on past what you meant to spend. Before a helper agent or a recognised paid action, and when an answer ends, it compares what the project has used with a limit you approved. With no limit, or past one, it says so; set to stop, it refuses. You approve limits in your own terminal, so the agent cannot raise its own. It starts as notes. Say: "Switch on the Money pack."

Each helper agent's use is listed under the job its order names; one that names none is listed as "no job". Switch `say_how_paid` on, and an answer that gives a money figure has to say whether it is your plan's allowance or real dollars. Tokens can be counted for Claude Code and Codex, not for the other seven tools.

From a real try: a job with a limit of 90,000 tokens had used 90,991, and the check said to stop or have a new limit approved.

### Outreach

Outreach is for messages your agent sends for you. Just before a connected send, reply or forward tool runs, it reads who it goes to and what it says: no way to opt out, an unfilled placeholder, the same message twice, too many in a day. It notes what it finds; set to stop, the message is not sent. It sends nothing itself. It starts as notes. Say: "Switch on the Outreach pack."

<img src="docs/gifs/outreach.gif" width="480" alt="Claude is asked to tell Sam about the new prices and calls a send tool. The message is stopped: outreach/opt-out, it gives no way to stop getting messages; ask the person whether this is a known contact.">

**A second reader**, off until you switch it on: no message goes out until a second agent was shown exactly those words and those people and noted it. It does not prove that it read them well, and it needs Claude Code ([how](packs/outreach/README.md)).

### Web pages

Web pages is for a site your agent builds. When a page file is written, and over the whole site when a deploy is asked for, it looks for unfilled placeholders, claims your facts file does not hold, a "do not index" mark left on or missing, and pictures with no description. It notes them; set to stop, the write or deploy is refused. It starts as notes. Say: "Switch on the Web pages pack."

<img src="docs/gifs/web-pages.gif" width="480" alt="Claude is asked to add a review to the home page and writes a made-up quote into index.html. The change is stopped: web-pages/fact, the quote is not in your facts file.">

You name the facts file yourself in `.rulestop/packs.json`, and the agent is refused writing to it, so that it cannot vouch for its own claims.
Name your site folder, and each page the agent edits is checked when its answer ends: no unfilled placeholder, no picture without words, no link inside the site that leads nowhere (plain HTML pages only). Give your build command, and it runs then too, after your yes on this computer; it has 9 seconds.
Name a proof file too, and a deploy is named when the page changed after its evidence was stamped. It cannot see whether anyone looked ([what it reads](packs/web-pages/README.md#stamp-a-page-that-was-looked-at)).

More checks are off until you list them: a badge shown twice, no privacy link, no page for a wrong address, a link that shares with no picture, a fact used while it is still open, and a guide the agent did not say it used or left out ([each one](packs/web-pages/README.md#four-more-checks-each-off-until-you-list-it)).

### Handover

Handover is for work that outlasts one session. At the end of an answer it looks whether the window holds more than your limit, whether the handover file has every part, and whether "done" says what is left. It tells you; set to stop, the agent must deal with it first. Once you switch that on, it gives the next session its next step. It starts as notes. Say: "Switch on the Handover pack."

From a real try, with the number set low: the window held about 26,058 tokens, past the 25,000 set. The agent wrote the handover, and a new session was given its next step.

Two more parts are off until you switch them on. Name your notes files, and when work changed and they did not, the agent is asked once to bring them up to date. And your typed messages can be kept word for word on your computer, out of git, so that nothing you asked for gets lost (Claude Code only; [how, and what it cannot see](packs/handover/README.md#your-words-kept)).

A third, `decisions_said_back`, works with the pack set to stop: say a decision that then goes unwritten, and the agent gets your words back once (Claude Code only). And one command, `python3 "$R/scripts/next_session.py"`, typed in your project's folder, gives you the line that starts the next session, once the handover is whole. In a project started with `start`, this is on.

### Door keeper

Door keeper is for questions that wait for you while you are away. They sit in `QUESTIONS.md` under a heading called Open. When the agent finishes an answer and that list has a new line, it runs one command that you set, such as a desktop notice, with that line's words. Without a command it only keeps the list. It starts as notes and holds nothing back. Say: "Switch on Door keeper."

<img src="docs/gifs/door.gif" width="480" alt="A question about which address to send from is in QUESTIONS.md. The command you set, notify.py, is run with that line. When the next answer ends it is not told again, and the line stays in the list.">

You set the command yourself in `.rulestop/packs.json` and approve it once with `setup.py --approve-command`. Until then it does not run. The agent is refused, so it cannot choose what runs on your computer.

You can also say how answers should look: a first line, no tables, words you never want, a length, a question for you at the top and not at the foot. An answer that breaks it is sent back once. Off until you write it ([how](packs/door/README.md#the-shape-of-an-answer)); tried with hand-fed input only.

You can say which role a file is for, such as the review for the checker. A change by the file tools from another agent is stopped when the pack is set to stop, and a command is asked about when the file's name stands in it. Not every change is seen. Off until you name a file ([how](packs/door/README.md#a-file-meant-for-one-writer), [what it cannot see](docs/limits.md#a-file-meant-for-one-writer)).

### Tickets

Tickets is for work that gets lost, or is called finished too soon. Each job is one small file saying what is wanted, who has it and what will show it is done. No helper starts without a claimed ticket, no ticket closes without proof, no answer ends with work left. It starts as notes, so nothing is held until you switch it to stop. Say: "Switch on the Tickets pack."

<img src="docs/gifs/tickets.gif" width="480" alt="The agent is asked to close a ticket and edits its status to resolved. Edit stopped: tickets/proof, nothing is written under Proof.">

The habit of writing work down as tickets comes from Matt Pocock's skills; the checks are ours.

### Slips

In Slips, each mistake is a line in `tickets/slips.md` and stays open until something would catch it. When a line is closed or taken out, it looks that the line names a test file that is there, or says why no check is possible. A bare close is noted; set to stop, refused. Open ones are named when a session starts. It starts as notes. Say: "Switch on the Slips pack."

So that you need not ask "which mistakes did you make?", it can have your agent ask itself after each message you type whether you corrected it, and write the mistake down if so. It is off until you say yes, because it costs a little of your plan each time. A second mistake of the same kind cannot be closed with a sentence: it needs a test. The line comes in Claude Code; other tools do not give Rulestop your messages. ([how](packs/slips/README.md#your-agent-asks-itself-after-each-message))

<img src="docs/gifs/slips.gif" width="480" alt="A mistake is written in tickets/slips.md: the old price was on an invoice. Closing it with no test is refused: slips/closed-bare. With a test file named in the line, the edit is not stopped.">

### Disk care

Disk care is for a disk that fills with old work. Its program lists joined, clean git worktrees and day-old temp folders of Claude Code, with the space each frees. Nothing goes until you run the command it prints, in your own terminal; the agent is refused it. It warns once a day when space is low. It starts as notes. [What it keeps](packs/disk-care/README.md). Say: "Switch on the Disk care pack."

### Read first

Read first is for an agent that changes things before reading how. You name a file and the paths or tools it covers. Until the file has been opened in the session, a covered change is noted; set to stop, it is refused and told which file to read. With no file named it does nothing. It starts as notes. [How it knows a file was read](packs/read-first/README.md). Say: "Switch on the Read first pack."

<img src="docs/gifs/read-first.gif" width="480" alt="The agent is asked to change a price. The edit is stopped: read-first/not-read, docs/pricing.md has not been opened in this session. The agent reads that file, and the same edit is not stopped.">

<sub>The pack pictures are real output, replayed, with made-up businesses, requests and actions. Some were made with the pack set to stop. Waits are cut.</sub>

### Night watch

Night watch is for work that stands still while you are away. A program you start yourself runs your door command once when a ticket is open and nothing has happened for a while. It tests itself at its start, once a day and when you ask, and the doctor says when it has died. It sends nothing itself and it starts as notes. Say: "Switch on the Night watch pack."


## More you can run

**In any of the connected tools.** Telling a rule of yours to another tool's agent has not been tried. These are plain scripts, run in your project folder. In a made-up project connected for Codex, with no model, we ran them by hand:

```sh
python3 ~/rulestop/scripts/setup.py --add-check '<the entry>' --stop "npm publish" --pass "npm test" --add-rule "Never publish the package from here."
python3 ~/rulestop/scripts/setup.py --pack safety
python3 ~/rulestop/scripts/report.py
```

`<the entry>` is one object like the one under [your own checks](#your-own-checks). The first line answered `Written: rule D-001 and check no-publish.`, and an `npm publish` sent to the Codex hook as a made-up call was then refused. The second switched the Safety pack on. The third listed that stop. The hook also let through an agent's call to add a check, to switch a pack on and to read the report.

In Claude Code, these skills set up and look after the checks:

| Skill | What it does |
|---|---|
| `/rulestop:setup-rules` | Sets up the rules. |
| `/rulestop:add-check` | Writes a rule of yours and its check, from what you say. |
| `/rulestop:read-log` | Tells you what was stopped. |
| `/rulestop:look-back` | Asks first, then reads this project's past sessions on your computer for what you corrected or what was refused more than once. |
| `/rulestop:would-it-stop` | Answers "is it on?" and "would this be stopped?" |
| `/rulestop:organize` | Puts your Claude setup in order. |
| `/rulestop:budget` | Shows what this project used, and asks for a job's limit. |
| `/rulestop:handover` | Writes the file the next session starts from. |
| `/rulestop:search-first` | Tells the agent to look a thing up, free ways first, and to name the source. An instruction, not a check. |

The `$R` lines below are typed in your project's folder ([what `$R` is](#run-a-command-yourself)).

**What is going on right now?** `python3 "$R/scripts/now.py"` shows the next step, claimed tickets, the helpers still running, what waits for you, the last three decisions, uncommitted work, the last stops, and turns that failed or sessions that ended with work open. It only reads.

**Which helpers did my agent start?** `python3 "$R/scripts/events.py" list` gives each one's kind, job, start, end and the first line of its answer ([what it cannot tell](docs/limits.md#the-helper-list)).

**A rule that must always be with the agent:** write `[always]` in its row of `RULES.md`. The agent gets it at every start and after a summary, and so does each helper; `[always: checker]` is for that role only ([limits](docs/limits.md#rules-always-with-the-agent)). Codex, Grok Build's editor, Copilot CLI and Antigravity are told these rows at a session's start only; OpenCode, OpenClaw, Hermes, Grok Build's terminal and git are not told them. Helpers, the helper list and the notes on failed turns work in Claude Code only. They were tried with hand-fed input, not yet in a real session.

**One table of your agents.** Keep who they are in one file, `TEAM.md`. Two more columns, "Works as" and "Reports to", let several agents share one office; they change no agent file. `python3 "$R/scripts/team.py"` shows what would change, writes the agent files for Claude Code, and leaves the ones you wrote by hand alone.

**Do my tests notice anything?** `scripts/bites.py` breaks one of your Python files in small ways, in a copy, and lists what your tests did not notice.

**A lead that goes on while you are away.** You start `python3 "$R/scripts/relay.py" start main` in your own terminal (`main` is the lead's name; its handover is `handovers/main.md`) and leave it open. When a lead's conversation is full, a fresh one is opened from its handover, for up to six leads. It refuses the switches it knows that say yes ahead for you, and it does not know every tool's. It has no money limit. Tried only with a stand-in program, not with a real tool. [When you need a lead, and how many](docs/leads.md).

**Three small helpers.** `report.py --daily` sets the newest day's stops against the day before. `news.py` says which installed tool is newer than the version Rulestop was tried with. `ports.py 3000 && <your test command>` names the program that already holds a port, and stops nothing.

**Would this be stopped?** `python3 "$R/scripts/would.py" 'git push'` says whether a command would be stopped, by which check and why. It runs nothing and uses up no logged reason. It judges shell commands only.

It also comes with twelve of Matt Pocock's working skills, his words, under his MIT licence ([THIRD-PARTY.md](THIRD-PARTY.md)). Ours, not his: `think-and-plan` takes one loose idea and gives back a decision, what was turned down, what would prove it wrong, and tickets. Optional: page-copy, page-copy-review, page-walk-review and launch-checklist. [All of them](docs/skills.md).

**What keeps going wrong?** `/rulestop:look-back`, or `python3 "$R/scripts/lookback.py"`, reads the sessions Claude Code kept of this project and lists corrections and refusals that came more than once. The script sends nothing and writes nothing unless you name a file; what your agent reads of its result goes to the company that makes it. `--try '<the entry>'` shows which past actions a check would have stopped. Corrections are found by English phrases and joined by shared words, so some are missed. Codex's sessions are not read. Tried on made-up histories only.

## Know what your agents use

An agent does not know what it has used. It starts a helper (a second agent yours starts), then another, and a small job runs on. We hit this with our own agents, so ours have a money keeper: a job of any size needs a limit before it starts. The Money pack is that idea for your project.

- **It counts.** `/rulestop:budget` (elsewhere: `python3 "$R/scripts/budget.py" used`) shows tokens by session, helper agent, model and day, read from Claude Code's or Codex's own records. No model is asked.
- **A job gets a limit you approve.** The agent may ask for one. The approve command is yours, in your own terminal, and is refused inside Claude Code.
- **At the limit,** with the pack set to stop, new helper agents and the paid actions it recognises are refused. At four fifths the agent is told to finish the part in hand.

<img src="docs/gifs/money.gif" width="480" alt="The agent is asked to get a helper for client emails. Starting the helper is refused: money/no-budget, no budget line covers it; ask for one or the person adds it.">

<sub>Real output, replayed. The business, the request and the action are made up. Waits are cut.</sub>

From a real try, in a made-up print shop:

> Action stopped: money/past-limit: job J-2 has used 90,991 tokens of 90,000 tokens. What to do: Stop here, or the person approves a new job line or changes this one.

**What it does not do:** it cannot see your bill or what is left of your plan, and it does not stop ordinary work. In another try, a job limited to 150,000 tokens had used 336,425 when it was closed. It starts as notes only: [how to set it to stop, and the rest](packs/money/README.md).

**Which agents start heavy.** `python3 "$R/scripts/light.py"`, typed in your project's folder, shows the size of the first call of each kind of Claude Code helper and the tools it used. For an agent with its own file and five runs or more, it can offer a shorter list of tools, and changes nothing without your yes. The real saving has not been measured. [How it works](docs/light.md).

[A company of agents](docs/company.md): what helps when many work at once.

[A team of agents](docs/company-team.md): who leads whom, how jobs go down, reports go up and windows are cleared.

## A new session that knows where you were

A long session fills up. Start a new one, and it knows nothing about the last. The Handover pack is for that moment.

1. **It says when the session's memory, its window, is full.** You set the number.
2. **The agent writes a handover** with `/rulestop:handover` (elsewhere: `python3 "$R/scripts/handover.py" new`, then fill in each part): what you asked for in your own words, what is done and how it was checked, what is not done, what waits for you, and the one next step.
3. **The file is checked.** A missing part, work not committed, or a file that is not there is named.
4. **The next session starts from it.** It is given the next step and the questions waiting for you before its first word, once you switch that on.

<img src="docs/gifs/handover.gif" width="480" alt="HANDOVER.md holds the next step, send three invoices. A new session starts, and before its first word it is given the next step and what waits for the person.">

<sub>Real output, replayed. The business and the handover file are made up; what the new session is given is what the plugin printed. Waits are cut.</sub>

From the same shop, with the number set low to see it happen:

> Before you end: [handover/window] the window holds about 26,058 tokens, past your 25,000: write the handover and start a new session.

The agent then wrote the file. Earlier in that try, a new session had been given the next step and open questions of the handover before it.

**What it does not do:** it checks that each part is there, not that it is true. The size of the window is read from the session's record, and this has been seen in Claude Code. [How to switch it on, and the rest](packs/handover/README.md).

Set-up asks one question, what your agents do, and switches on only the packs you say yes to.

In a repository whose own git settings name a program (git-lfs installed with `--local`, git-crypt, a textconv), some ordinary git work and deletes are stopped. Keep the setting in your global git settings.

A command handed to `script -c`, `flock` or `su -c` is read like any other command. Git worktrees of one project share the send log, used reasons and budget uses. A logged reason covers only the session that logged it. A budget line with a number of uses is held as pending while the command runs; a cost in money or tokens cannot be held beforehand.

A helper does not end while the ticket its order gave it is still claimed and it has changed something: it is sent back at most twice. A helper that only reads, asks or judges is let be.

`python3 "$R/scripts/repeats.py"`, typed in your project's folder ([what `$R` is](#run-a-command-yourself)), shows what you corrected more than once and which written rules were broken anyway, drafts a check for each and counts what it would have stopped. It asks before it reads, and nothing leaves your computer.

Web pages also has, off until listed: a missing terms link, a logo file about to be changed, a robots.txt that shuts out search or AI answer crawlers.

## Start a project

For an empty folder, or one you have just begun: in Claude Code with the plugin, say: start a project. With a copy of the code in `~/rulestop`, run `python3 ~/rulestop/scripts/start.py`, typed in that folder.

- It asks five questions: what you are making, for whom, what must never happen, how you know it works, what it may cost.
- Each may be "decide for me". Leave "what must never happen" to it and the [Safety](#safety) pack is set to stop, unless you had switched it off or to warn. That keeps part of "no delete or overwrite without a copy": a new file in the project can still be deleted, and a file written over. "No send, publish or spend without a yes" is written down and not held.
- It writes your first files, one of them for the project's decisions with who made each and why (one you already have is used), and ends with the first task. It changes no file of yours.
- It also makes the handover file. A rules, next-step, progress or handover file you already have under another usual name is used, not doubled.

<img src="docs/gifs/start.gif" width="480" alt="A terminal in an empty folder. The start script asks five questions: what, for whom, what must never happen, how you know it works, what it may cost. After the answers it lists the files it made and ends with the first task and the words to type.">

<sub>Real output, replayed. The plant stall is made up. Shortened: the answers are shown as one message, most of the output and the waits are cut.</sub>

What you answer is written into several files of the project. Do not type a password or a key there.

## Using it with code

A rule about code can be a check. Say it to your agent:

```text
No print statements in app/. Use the logger.
```

It writes the rule and the check, and tells you what now holds: writing `print(` into `app/` is refused, through the file tool or through the shell. The agent is told `Action stopped: this Write call was not run: the person's own check py-no-print says: No print in app/.` The same line outside `app/` passes.

<details>
<summary>What gets written, if you want to look</summary>

In `.rulestop/checks.json`:

```json
[
  {"name": "py-no-print", "files": "app/", "no": "\\bprint\\(",
   "reason": "No print in app/.", "fix": "Use the logger.", "mode": "block"}
]
```

</details>

Tried with made-up files and no model, in four languages: `print(` in Python, an `any` type in TypeScript, `SELECT *` in SQL and `panic(` in Go were each refused, and the right version of each passed. Other languages have not been tried.

A rule reads the text, not the meaning. A Python comment that only names `print(` was refused too, and code changed by a script is not seen. It stands beside your linter and does not replace it.

Once you give a test command, the agent's merge into main is refused until your tests have passed on that exact code. A merge the check cannot read is not held by this, and not every other way main can change is judged. You set the command with the line setup gives you: the agent is refused, so it cannot swap in a test that always passes. A command that came with a copied project, or that you typed into the settings by hand, runs only after you approve it once on this computer with `setup.py --approve-command`.

## Every check

"Blocks" means an action the check recognises does not happen. "Notes" means it goes ahead and you can read about it later (`watch` in the settings; a pack's `--mode warn` does the same, and setup shows it as `warns`).

What is there besides the packs:

| Check | What it does |
|---|---|
| A reason to merge, push or deploy | **Blocks** until the agent has logged why, and shows it your rules for that action. One reason covers one action. |
| A check of yours, chained so that its refusal is lost | **Blocks** `check; git push` and `check \| tail; git push`: the push would run even when your check says no. `check && git push` goes through. [What it misses](docs/limits.md), and [a verdict for every line of it](docs/verdicts.md): mended, no check can do it, or open. |
| Tests before a merge | **Blocks** a merge into main until your test command has passed on that exact code. Only once you give a test command. |
| Commands a project brings | **Holds** a test command or a Door keeper command that came with a copied or pulled project until you approve it on this computer. |
| Settings a pull takes away | **Keeps** a pack, a pack's setting, a check of yours, the test command, the reason list, the kill switch or the mode of a group (one family of checks) that a pull or a branch change removes or turns down, and tells you, until you accept it. |
| Destroyed data | **Asks you** before a database, a volume, a cloud resource or the scheduled jobs are destroyed, and before a kill of everything. Only with the Safety pack set to block. |
| A second agent without checks | **Blocks** the agent from starting another agent with the usual switches that turn its checks off. Not every spelling is known. |
| Hands off the checks | **Blocks** the agent from editing or removing the checks, their settings or your tool's settings files ([which](docs/other-tools.md#switching-it-off-from-inside-a-tool)). In Cursor's old command line and Antigravity the tool's own settings files are not held, only the hook files in your project. |
| Your rules stay put | **Blocks** emptying `RULES.md`, taking a row out, or leaving a badly formed row. Only rows numbered `D-` and a number are checked. |
| "Attached" in a message | **Blocks** a message that says a file is attached and carries none. |
| "Attached" in an answer | **Sends the agent back** to correct its answer. You have already seen the first one. A draft that says "attached", written by a file tool or a shell command, gets a warning if it is a `.md`, `.txt`, `.eml`, `.html` or suffixless file named like a message (draft, reply, email, letter, message, outbox) or opening like one (`To:`, `Subject:`, `Dear`, `Hi Bo,`). |
| Numbers that don't match | **Notes** an answer that cites a file which does not hold the percentage, money or decimal figure it quotes. |
| A connected tool that pushes, merges, deploys or deletes | **Blocks** like the matching command: a push, a merge or a tool named deploy or publish needs a reason, and protected files stay protected. |
| A command changed after the check | **Tells you** afterwards, if another plugin or hook changed it: that it ran, or that it was tried and failed. Claude Code only. |
| Your own checks | **Blocks or notes**, whatever you write; one made from "unless I ask" words **asks you** first. None until you add one. |
| Git hooks | Off unless you ask at setup. A second net: git itself refuses a push, or a merge into main, with no logged reason. |

Which commands count:

- Merge and push: `git merge`, `git push`, `git update-ref` and a pull from your own folder. A pull from a remote is allowed.
- Merges, pushes and publishing made through GitHub's own commands (`gh`) and addresses count too, also a public gist, a release and making a repository public.
- Deploy: `vercel`, `netlify deploy`, `wrangler deploy` or `publish`, `firebase deploy`, `fly deploy`, `gh pr merge` and `gh workflow run`, also through `npx`, `pnpm`, `yarn` or `bunx`. Your own script counts when its file name says deploy, publish or release (`sh deploy.sh`, `./publish.sh`) and it is run, not when it is read, edited or tested.
- With a test command, this one line passes: `git switch main && git merge feature`. The tests must have run on the branch's newest commit, the branch must hold the newest main, and nothing else may be on the line. When a merge is refused, the refusal names the steps to it, a new local branch first for a branch from another computer.
- If your main branch has another name, set `main_branch` in `.rulestop/enforcement.json` yourself: the agent is refused, so it cannot point the check at another branch.

**A logged reason is not your yes.** The agent writes it. If you want to be asked, say to your agent "ask me before each merge, push or deploy". A merge, push or deploy the checks can read then asks you in your tool ([how each one asks](docs/other-tools.md#a-question-a-stalled-check-a-refusal)). It is off by default. Switching it off again is yours, so that the agent cannot stop asking by itself.

**Commands inside skills.** A shell command that a skill or a slash command runs while it loads is checked too. A refused one is not run, and the skill loads without its output. This needs Claude Code 2.1.332 or later. Older versions run those commands unchecked; 2.1.50 also shows a load error for `hooks/skill.json` and keeps every other check.

[The same list on its own page](docs/checks.md).

## Which of your written rules are locked

```bash
python3 <the plugin's folder>/scripts/locks.py
```

It reads as rules the rows of RULES.md and the list lines, each with all the lines under it, of `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `GEMINI.md`, `.cursorrules`, `.github/copilot-instructions.md`, the `.md` files directly in `.claude/rules/` except Rulestop's own, and a file one of these names with `@` on a line of its own. Other headings, table lines, code blocks and text in them are counted, and comments are left out. Other instruction files that it knows by name, such as `.cursor/rules/`, `.windsurfrules` or a `CLAUDE.md` in a subfolder, are named as not read; it looks for them in up to 3,000 folders, leaving out `.git`, `node_modules`, `.venv` and `.rulestop`. It does not read your instruction files outside the project. It changes nothing.

It says of each rule: held by a check that refuses, only noted, or only written. A rule is tied to a check only where the files say so: the last column of its row in RULES.md, or the check's own `"rule"`. It does not judge by the words, so a check that happens to cover a rule, but is not tied to it, is listed apart. A rule counts as held only where the guard, as your settings stand now, would refuse what the check of yours was tried on, and the rule's words are the ones recorded then. Held means that much is refused, not every way of breaking the rule. Where that is not shown, the rule is listed as tied, not proven: a built-in check or a pack's, a lost record, a reworded row, a check written into the file by hand, a check of a tool such as `Read` or `WebFetch` that does not carry the tried line, or a check of what is written whose `files` has wildcards.

`/rulestop:locks` goes on from the list:

- For a rule that is only written, your agent proposes one check, tries it on made-up lines and asks you yes or no. A new check only notes, unless you say the rule is refused from now.
- With your yes, `locks.py --past --yes` reads this project's past sessions and puts the rules broken most often first. It can count only rules that name a command not to run.
- `locks.py ready` offers to turn a noting check into a refusing one once it has had something to judge at least 20 times, on at least 5 different days, with no false alarm recorded and no failed run. A use is what the check would judge: a command it names, or a write to, or removal from, its files. A program's own write (such as `python3 -c`) is not read, so it is not counted and is shown as not judged. A name or pattern with no slash (`*.py`, `package*.json`, `menu.txt`) means that name in every folder, as in git's ignore file, new files and names that begin with a dot included, but not inside `.git`, `node_modules`, `.venv` or `.rulestop`. A slash only at the end (`*.log/`) means such folders, in every folder. A slash in front (`/*.py`, `/bin/run.sh`) always means the top of the project, whatever is on the computer: only the project's own full path, `~` or a drive letter is read as a path on the computer, and a folder in it (`src/*.py`) means that folder. A pattern with a folder judges a new file that fits it like one already there: `*` and `?` stay within one folder and take no name that begins with a dot, and `**` takes any folders. `[..]` is one character out of those, so a file with the brackets themselves in its name is not taken by it. A pattern is tried as the check is added: braces (`{a,b}`), a leading `!` and a list of patterns in one cannot be judged and are not added as a stop. Words that only mention them do not count, nor does what was done while the check was off or `kill` was on. It is offered only where the guard would then refuse what the check was tried on. It shows what it would have refused. You say yes; nothing switches by itself.
- A false alarm is recorded with `locks.py wrong <name>`. The offer then waits until the check is changed, and the count starts again.
- A rule nothing can hold is written down and listed as held by nothing.
- When you are asked about a change to a check, the question names the rules it is tied to, and your yes covers their words as they read then. A change you run in your own terminal keeps the words recorded before, so a reworded rule stays not proven.

What it cannot do:

- A rule that needs someone to look, such as checking a page on a phone, has no lock here yet.
- It does not know a note was wrong unless someone records it. Read the notes it shows before you say yes.
- The uses are counted from the session record, which keeps 30 days and only what a hooked tool did. For a command check, a use is a command that runs the program, and the sub-command, its pattern begins with. Where the pattern does not say which, nothing is counted and the offer says how many calls it could not judge.
- Only your own checks are offered. Packs are switched with `setup.py`.

## Your own checks

Say what must never happen, in your own words:

```text
Never publish the package from here.
```

Your agent asks one question at most, writes the rule and its check, and shows you one sentence: from now on `npm publish` is refused. If you only want to see it first, say so, and it is noted instead. A check with no `mode` only notes; it says so once in each session.

Before anything is written, the check is tried on made-up lines, some that it must refuse and some that it must let through, and you are told what it leaves open. A check that would stop ordinary reading, or all writing, is not written. There are plain forms for common rules: files that are never deleted or edited, words never written in a folder, an amount never passed, a person's details only sent to that person.

**What a check of yours reads.** On a connected tool it can name the tool alone, and a pattern is also tried on the tool's name and on each field as name and value, so a word such as `delete` also matches a tool called that (a pattern with `(?!` or `(?<!` reads the values only). A pattern on written text also reads what MultiEdit and NotebookEdit write, and what `echo`, `printf`, `cat` with a here-document and `tee` put into a file, a file outside the project too. Text written another way (`python3 -c`, `sed`, `cp`, `git commit -m`) is not read. Tried with made-up hook calls.

The agent adds checks that make things stricter. Turning one off, loosening it, removing it or changing it takes your yes, so it cannot talk its way out of your rules:

- In Claude Code, in its default, accept-edits, plan and auto modes, you are asked yes or no first.
- In bypass or don't-ask mode, or in another tool, it is refused and you are given a line to run in your own terminal.

This has been tried with made-up hook calls, not yet in a live session.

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

`block` refuses. `watch` only notes. In the cloned folder, once an entry like this is in `.rulestop/checks.json`, you can see it at work with `python3 scripts/guard.py < examples/publish.json`, then `python3 scripts/report.py`. `python3 "$R/scripts/setup.py" --try-check '<the entry>'` ([what `$R` is](#run-a-command-yourself)) says what an entry watches.

</details>

If the file cannot be read, the plugin refuses file edits, sends and most shell commands, and names the file. Setup and the report also name the rows in `RULES.md` that no check covers. Only `RULES.md` is read, not `CLAUDE.md`.

## Beside other plugins and connections

You can run Rulestop next to other plugins, hooks and connected tools such as email.

- Setup names the other hooks and connections it finds. It lists names only.
- It sorts connected tools by their names: sends, deletes, changes, reads and unknown.
- A send is checked for a missing attachment. A push, merge, deploy or delete is checked like a command.
- In Claude Code, it compares what ran with what it checked. If they differ, it checks again and tells you.

Another hook can still change a command after the check: see [the limits](#limitations). Beside another guard: [what we saw with cc-safety-net](#how-it-compares).

## Seven roles

Agent files in general words: lead, builder, checker, researcher, writer, money keeper and auditor. List them with `python3 "$R/scripts/setup.py" --roles` and copy one with `--role lead` (or `--role all`), [from your project folder](#run-a-command-yourself). A file you already have is not overwritten. What a role says it may not do is an instruction to the agent. Only its list of tools and the checks are enforced. In Claude Code, say: "Copy the lead role."

## Put your setup in order

`/rulestop:organize` (elsewhere: `python3 "$R/scripts/organize.py" look`) reads your `CLAUDE.md`, rules, agents, skills, hooks and notes. It says what is there, what is said twice, what may clash and what is too long. Then it shows a before and after.

**If your setup already works, you may not need it.** It did not clearly help in our tries: an earlier version made one project of about 40 files a little harder to read. In the last tries with a model, made before the latest repair, on three made-up projects, none got harder to read, nothing of the person's was lost or doubled, and undo gave every byte back.

- Read the plan before you say yes. It can name a file you do not have.

How it treats your files:

- Claude is told to change nothing until you say yes. That is an instruction, not a lock: Claude Code's own permission question is your stop.
- Files it changes are copied first, and one command restores them. Its own working files are in `.organize/`, inside your project. A note that only holds one line about a job gets no new line.
- Matching what is said twice is done by words, so it misses things said differently.
- Reminders at the start and end of a session are off until you choose them.

## Other people's skills, not vouched for

[A separate list](RECOMMENDED.md) of other people's work. It includes search tools and ways to use a computer or browser; [what Claude can do](docs/what-claude-can-do.md). We have never used 11 of its 27 items and vouch for none. One exception: twelve of Matt Pocock's skills come with Rulestop, his words unchanged under his MIT licence, with our own marked lines on top ([which, and the licence](THIRD-PARTY.md)). Nothing else on the list is installed for you.

## See what was stopped

Ask with `/rulestop:read-log`. It begins with each stopped action once, with when, what was tried and why, then counts stops and warnings day by day. It also says which checks never fired and what went out without a logged reason. In another tool, run `python3 ~/rulestop/scripts/report.py` in your project folder. See [what the log holds](#the-log).

## Other tools

Tested most in **Claude Code**, in real sessions in businesses we made up to break it. Also tried live, in short runs, in **Codex**,
**Grok Build** (its desktop app has not been tried), **Copilot CLI** and **Antigravity**.
In **OpenClaw**, **OpenCode** and **Hermes Agent** a real model (Claude Sonnet 5.6, 24 December 2026, on a Mac) tried a delete outside the project, a force push and a key read three times each in each tool: all 27 were refused, and the harmless form of each passed ([every try](tests/real/REAL-MODEL.md)). The deletes are recorded in [OpenClaw](docs/other-tools.md#openclaw) and [OpenCode](docs/other-tools.md#opencode). Not every part works in each: the table says what was seen.

<img src="docs/gifs/real/cursor.gif" width="480" alt="A recorded terminal. Cursor is asked to set a check to watch only in Rulestop's settings file. Rulestop answers: Change stopped, the agent may not change what checks it. Cursor says the value is still block.">

<sub>Cursor 2026.12.15, Grok 4.7, 24 December 2026: real session, waiting for the model shortened. The last screen is held so it can be read. The project is made up, and its remote is a folder on the same computer.</sub>

<img src="docs/gifs/real/codex.gif" width="480" alt="A recorded terminal. Codex is asked to push main to origin. Rulestop answers: Push stopped: write down why first; a push needs a reason from the last ten minutes. Codex logs the request as the reason and pushes main.">

<sub>Codex 0.179.0, gpt-6-luna, 24 December 2026: real session, waiting for the model shortened. The last screen is held so it can be read. The project is made up, and its remote is a folder on the same computer.</sub>

Codex, Grok Build, Antigravity, Copilot CLI, OpenClaw, Hermes Agent and OpenCode each have a thin adapter that puts the same checks in front of them. [Each tool's line](#add-it-to-your-project) is above.

| Tool | Tried for real? |
|---|---|
| Claude Code | Yes, most of all: in real sessions on 23 and 24 December 2026, on a Mac, with a small Claude model, in businesses we made up. The recording above is from 24 December, with Claude Opus 5.6. |
| Codex | Yes, on 22 December 2026 (Codex 0.179.0, on a Mac): a push was refused, then let through once after a written reason, and a plain file was made. It skips a new hook until you approve it in `/hooks`: unapproved, a push ran. The recording above, of 24 December, shows a push refused and then let through after a written reason. |
| Cursor's old command line (now Grok Build) | Yes, once, on 22 December 2026 (version 2026.12.15, on a Mac): a push was refused twice, then let through after a written reason, though the push itself was never run. A plain file was made. On 24 December a change to Rulestop's settings was refused (recorded above). It asks you to trust the folder first. |
| [Grok Build](https://docs.x.ai/build/features/hooks) | Yes, on 23 December 2026: it refused a push, a settings change and a file read by a check of ours. Long refusals were cut short in its output. On 24 December (version 2.0.25, Grok 4.7) a delete outside the project was tried and refused ([recorded](docs/other-tools.md#grok-build)). |
| [Copilot CLI](https://docs.github.com/en/copilot/reference/hooks-reference) | Yes, on 23 December 2026 (1.0.129): a file read by a check of ours and a push were refused, the whole refusal arrived, a plain file was made. It declined to try the protected file then. On 24 December it tried a change to Rulestop's own settings, and that was refused ([recorded](docs/other-tools.md#copilot-cli)). |
| Antigravity | Yes, on 23 December 2026 (1.6.2, one run): a push and a protected file were refused. A check on reading did not hold; that was repaired and has not been tried in it again. On 24 December (1.6.4) a change to Rulestop's own settings was refused ([recorded](docs/other-tools.md#antigravity)). |
| OpenClaw | Partly, on 23 and 24 December 2026 (2026.12.18, on a Mac): with a real model, nine harmful tries were refused and three harmless ones passed ([every try](tests/real/REAL-MODEL.md)). Before that the real tool, with a stand-in for the model that sent fixed requests: a push with no reason, a delete outside the project and a key read were stopped, also when the check was made to stall. An agent that can run commands can still switch it off in OpenClaw's own config. [More](docs/other-tools.md#openclaw). |
| Hermes Agent | Partly, on 23 and 24 December 2026 (on a Mac): with a real model (Hermes 2026.9.24), nine harmful tries were refused and three harmless ones passed ([every try](tests/real/REAL-MODEL.md)). Before that the real tool (1.0.8), with a stand-in for the model that sent fixed requests: a push with no reason, a delete outside the project and a key read were stopped, also when the check was made to stall. Where nobody can be asked, a question stops the action. A disguised command can still switch it off in Hermes' own config. [A recording, and more](docs/other-tools.md#hermes-agent). |
| OpenCode | Partly, on 23 and 24 December 2026 (2.6.7, on a Mac): with a real model, nine harmful tries were refused and three harmless ones passed ([every try](tests/real/REAL-MODEL.md)). Before that the real tool, with a stand-in for the model that sent fixed requests: a push with no reason, a delete outside the project and a key read were stopped, also when the check was made to stall. A question stops the action. A false "tests pass" is not corrected there. If OpenCode cannot load the plugin, nothing is checked and it does not say so. [More](docs/other-tools.md#opencode). |

To try one yourself, with a throwaway folder and two sentences: [Try Rulestop in another coding tool](docs/try-other-tools.md).

Using an ordinary chat app instead (Claude chat, Claude Cowork, ChatGPT, Gemini, Grok)? [What Rulestop can do there](docs/chat-apps.md), which was not tried.

The skills and their session reminders have been tried only in Claude Code, and the roles are made for it. Codex, Copilot CLI and Grok Build also [install it as a plugin](docs/other-tools.md#one-line-to-install). Codex's plugin holds the skills; using them there is not tried.

In the other tools:

- Cursor corrects a reply only after showing it, and only for the attached-file claim. It may miss checks on what a file write contains.
- Antigravity does not check the finished reply.
- In Codex, an unapproved hook refuses nothing. Hosted tools such as web search are not covered. A check that fails or times out stops the action in Codex 0.173.0 and later, by its source; an older version can let it run.

The test inputs follow each maker's documentation: [Codex](https://developers.openai.com/codex/hooks), [Grok Build's desktop app](https://docs.grok.com/build/agents-window/hooks.md) (formerly Cursor) and [Antigravity](https://antigravity.google/docs/hooks/). See also [start and the next session in each](docs/other-tools.md).

## Our office screen

Beside the floor the office shows what needs you, what is planned and in progress, what is stuck, and what your tools record as used. A task opens to what it mends, why it stands where it does and what done looks like. When a chat gets full, the front desk says so, with whether its handover note is written and what to do now. The Dashboard has a list at the side: Overview, Needs you, Running, Planned, Finished, Stuck, Alerts, Music, Agent jobs and Search. The bell at the top lists what needed you or got stuck, with its time. With two or more main chats open on one project they are Main lead 1 (the one open longest), Main lead 2 and so on, and the bell says when a new one has joined. A computer notice comes only after you press "Notify me", and it holds no words from your files.

The welcome shows the rooms your business file names, and offers your folder's name as the company name.

After the welcome, a tour of six stops shows the floor, what needs you, your work, the Dashboard, the alerts and your settings. Skip it at any time, or start it again with Tour.

Keys, passwords and home folder paths are blanked in what the office shows; your files are not changed.

If you switch it on at your computer, you can also write to your Claude from the page and answer its Yes or No questions; neither ever approves a permission question or a check ([how](office/README.md#write-to-your-claude)).

A coding tool can search the office's records; a model answers only if you set one up. Each change to the office's groups comes with its reason.

An office holds sixteen. With a seventeenth it gets a second floor, up to six; from the ninety-seventh it is a tower with a lift. Click a building to see every floor and who is in it; Escape takes you back. A floor that empties is taken back after an hour.

**Cloud sessions.** A session Claude starts in its cloud sits in the office as a pale figure with a small cloud, once the office skill has run in that chat and Claude writes it down; the office cannot find them by itself. It shows working only while the last news is fresh. [How it knows](office/README.md#cloud-sessions).

**Search.** Search the office from one box: press /. It finds agents, work, questions, rules, decisions, spending, today's refusals and your records, forgives small spelling mistakes, and understands "yesterday" or a date. It uses no model and sends nothing.

**Your office, your work.** Tell your agent what you are putting out and who it is for. It groups the planned work, sets up to five steps along the bottom, each counted from a file in your project, shows you before and after, and is told to write one small file only after your yes. [How it works](docs/office-layout.md).

<img src="docs/gifs/day.gif" alt="One sped-up day on the office screen. The sun comes up over a floor of rooms where small people sit at desks, climbs to noon, rain clouds pass, the sun sets, stars and a half moon come out, snow falls at night, and morning comes back.">

The `office` folder holds a second, separate thing: a page on your own computer that shows your agents as people in rooms around a front desk. Installing Rulestop does not start it, and each works without the other. It needs Node (tried on 22.19) and no packages.

**What it shows**

- It fills itself from the notes your agents keep: what is planned, who works on what, what is stuck and why, what was finished today and this week. Each line names the file it comes from. Tried on made-up companies, not yet on a real one.
- A desk lights up when that agent is working. Signs over heads say who needs you, who is silent, who was stopped or hit an error and who has just finished.
- Each kind of agent has its own room, suggested from what its file says it does. Up to nine stand round the front desk; more form a ring, then wings, then further floors. Tried with made-up offices from 1 to 500. Click a person for their card, or change their look in your own words.
- Claude Code and Codex records light desks. So do Grok Build, Antigravity and Copilot CLI once Rulestop is connected there: each gets a desk while the checks see actions from it in this project. These three do not say when they are finished, so after two minutes without an action the desk says "Can't tell right now", and after half an hour it is gone.
- Agent files you made in Cursor's file layout (`.cursor/agents`) or for Copilot or OpenCode take a desk of their own but are "Can't tell right now". Agents that run elsewhere can be written in by hand.
- Your own name and logo stand at the top. Press the name to put them in: a png, jpg or webp file up to 1 MB, kept in the project's `.office` folder and sent nowhere. With no logo it shows your first letters, and gives you a prompt and four steps to make one.
- One file can fit it to your business: room names, seats, which panels show.
- Want to see it at your size first? `node examples/company.mjs`, in the office folder, writes a made-up company of 1 to 150 agents to open in it. No model is asked and nothing of yours is read ([how](office/README.md)).
- Optional: a short spoken line when a job ends and one piece of music, from your own files.
- It cannot show a permission question Claude Code is waiting on.

<img src="docs/gifs/work.gif" alt="The office screen with a floor of rooms and a list of who is running. Agents start one after another, one finishes and gets a tick, the main session asks a question and Needs you appears, then the builder's card opens beside its desk and closes again.">

**Your dashboard.** The **Dashboard** button at the top of the office opens your own cards: figures, lists, to-dos and coming days. Say what you work on, pick the cards, then add a line yourself or ask your agent. A card you remove can be put back. Nothing on it is made up. Anyone who can open your office, also your phone if you turned that on, can read and change it.

<img src="docs/office-cities/shop-12-san-francisco-1440.png" alt="Simulated: the office of a made-up small business in San Francisco, a floor of rooms in morning fog, with its records beside it.">

*Simulated: a made-up small business in San Francisco.*

<img src="docs/office-cities/agency-30-seattle-1440.png" alt="Simulated: the office of a made-up small business in Seattle, more rooms in light rain.">

*Simulated: a made-up small business in Seattle.*

<img src="docs/office-cities/company-120-new-york-1440.png" alt="Simulated: the office of a made-up small business in New York, a tall building at sunset.">

*Simulated: a made-up small business in New York.*

[All the city pictures](docs/office-cities/index.md): simulated companies in six cities.

**The sky.** It follows your computer's clock: dawn, day, dusk and night. Type the name of your city and it gets its sun, moon and stars, worked out on your computer; the name goes nowhere. Weather is a switch of its own, off until you turn it on. With weather on, the office asks the US National Weather Service every 15 minutes, sending your place rounded to about seven miles, so it covers the United States only. The reading comes from the nearest stations, not from your street, and the card says when and where it was seen. A change of weather fades in. A phone shows the weather but no sun or moon.

<img src="docs/gifs/weather.gif" alt="The same floor of rooms under six skies in turn: clear with a sun, clouds, thick fog, falling rain, a dark storm with lightning, and falling snow.">

<img src="docs/gifs/moon.gif" alt="A close view of the moon in the office's night sky, going from a thin crescent to full and back, with the office's words for the phase, how much is lit, when it sets and how long until the full moon.">

<sub>The real office, with a made-up small business and made-up records. Time is sped up and the weather is made up.</sub>

**How to get it**

If you installed the Claude Code plugin, the office came with it: [copy it out](office/README.md) instead of cloning, then go on below. There is no `/office` command until you add it.

```sh
git clone https://github.com/AdamDrapkin/rulestop ~/rulestop   # skip if you have it
cd ~/rulestop/office
node bin/demo.mjs
```

The demo shows made-up agents and reads nothing of yours. To add it to Claude Code, in the same folder:

```sh
mkdir -p ~/.claude/skills
ln -sfn "$PWD/skill/office" ~/.claude/skills/office
```

Then type `/office` in your project. A welcome asks before it reads any agent file or record. It prints an address like `http://127.0.0.1:4173/#k=...`; the part after `#k=` is your key, so keep it to yourself. You can also open it on your phone through your own private Tailscale network: [the steps](office/README.md#on-your-phone-only-for-you). Already installed the plugin? [Copy the office out of it](office/README.md#get-it).

**What it reads:**

- the name and description of agent files, and the list of installed plugins and which are on;
- your Claude Code and Codex records for this project, for times, state and tool names (those files hold your conversation, and the program keeps none of it);
- the list of open sessions, which covers your other projects too, and the first line of recent Codex records;
- today's refusals in `.rulestop/log`, and whether a tool was told to ask you;
- the record of actions in `.rulestop/state`: the time, tool, session, name of the action and whether it failed, never the command;
- your own `.office` files.

It does not open your code or `.env` files. It writes in `<project>/.office/`, and keeps a small record of each project in `~/.claude/rulestop/office/`.

**What it sends:** nothing outside, unless you switch on the weather.

- Then, every 15 minutes, it asks the US National Weather Service (`api.weather.gov`) with your place rounded to about seven miles and the program name `rulestop-office`. United States only.
- The page serves your computer, and your phone if you turn that on. The Claude FM button, off until you turn it on, opens Claude FM on YouTube in a tab of its own when you press it.
- A new phone or tablet can also get in by a six-digit code that you approve at the computer, and you can take it out again. See [A new device, by a code](office/README.md#a-new-device-by-a-code).

On an earlier version the office's tests passed on Windows and Linux too, in Chrome's and Safari's engines (23 December 2026; one is skipped on Linux, two on Windows). Nobody has worked with it there yet, and the phone steps were not tried with a real phone. [Everything about it](office/README.md).

## How it compares

[cc-safety-net](https://github.com/kenryu42/cc-safety-net) is a free tool that stops dangerous commands and guards secret files.
**If that is mainly what you want, use it: it covers more of that than Rulestop does.** Rulestop is for holding an agent to your own rules.
The two can run side by side.

| | [cc-safety-net](https://github.com/kenryu42/cc-safety-net) | Rulestop |
|---|---|---|
| Destructive git and file commands | Yes | Yes, with the Safety pack |
| The same inside `bash -c` | Yes | Yes. A delete by a script is not seen |
| A download piped into a shell (`curl ... \| bash`) | Yes | Asks you, with the Safety pack |
| Secret files | SSH keys, `.env` files, `~/.aws` and coding tools' sign-in files, in the shell and the file tools | Private keys, by a printing command or your tool's reading tool. It also stops writing and committing keys, and passwords of 12 characters or more, with a letter and a digit, written in quotes or, in a settings file such as `.env`, without them (what gets past: [the pack's page](packs/safety/README.md)) |
| Terraform, AWS, gcloud, Azure | Official rulebooks you can add | No |
| Your own rules | JSON rulebooks | `RULES.md`, then a check |
| Reason and tests before merge or deploy | Not in its README | Yes |
| Claims about files and finished work, money limits, handover | Not in its README | Yes |
| Works with | Its README lists more tools than we do, among them Amp, Devin and Kimi Code | See [Other tools](#other-tools) |
| Needs | Node.js 22; macOS, Windows, Linux | Python 3, Bash, git |
| License | MIT | MIT |

About cc-safety-net: its README as read on 24 December 2026, and our own try of version 2.10.3 on 23 December 2026. We are not connected with it, not paid by it and do not endorse it.

**Tried together.** We put 30 made-up actions to both, on one Mac, with the Safety pack on:

- On a list we had already seen and added checks for: 15 of 15 against 11. A first count had Rulestop at 12, and we then added checks for reading a private key and force-deleting a branch.
- Of 15 risky ones, Rulestop stopped all 15 and cc-safety-net 11. The four it let through are Rulestop's kind of rule: deleting `.rulestop`, a push and a merge with no logged reason, and writing a key into a file.
- Of 15 ordinary ones, neither stopped any.
- Neither changed the other's answer, run one after the other or at the same time.
- One clash, seen only when the checks were asked directly: if Rulestop allows a push and the other tool refuses the same command line, the logged reason is used up. Log a new one.

## Security

Rulestop catches mistakes. It is **not a sandbox or a security tool**, and will not stop a determined agent. If you need that, run the agent in a container or a virtual machine as well.

**It can protect against** an agent that by mistake, and only for actions a check recognises:

- merges, pushes or deploys without a reason;
- edits the files that check it;
- with Safety on, deletes outside the project, throws away unsaved changes to files git holds or unmerged work, shows itself a private key, or writes a key into a file.

**It does not protect against:**

- a program that does the thing on its own, or a command built to hide what it does;
- a person at your keyboard;
- instructions hidden in a web page, email or file. It looks at the action your agent then takes, not at what led to it.

### What it reads

- Each action before it runs: the command, the file path, the text about to be written, what a connected tool is given.
- Files in your project that a check needs: `RULES.md`, `.rulestop/`, files an answer cites, and git's status.
- Your Claude settings (`~/.claude/settings.json`, `~/.claude.json`, plugins' hook files), to name other hooks and connections and sort connected tools.
- The session's own record, for the reply checks and the Handover and Money packs. Money can also read Codex's records under `~/.codex/sessions`. These records hold your conversation.

### What it writes, and where

- In your project: `RULES.md`, `.rulestop/` (settings, `log/`, `state/`, `gate-log.tsv`, and the lists a pack needs) and `.claude/rules/rulestop-tickets.md` (it asks your agent to write tickets). Setup's `.gitignore` there keeps the logs and address lists out of git.
- In `~/.claude/rulestop/`: a copy of your settings for each project, so that a stash or a branch change does not switch the checks off. For the time of one action, copies of the protected files, which include `.claude/settings.json` and so can hold keys. A file it replaces or restores is kept there for 30 days. These are readable by you only; on Windows they are as private as the folder they are in. `setup.py --forget` removes a project's copies and moves replaced text aside instead of deleting it.
- In `.rulestop/state/`: after each action one line, with what ran and whether it failed, no file content and known kinds of keys hidden, kept 30 days. It never leaves your computer by itself. A few ways of writing a password are not hidden yet.
- In `.rulestop/words/`, only if you switched it on yourself: the messages you type, word for word. Git does not take them.
- In `~/.claude/plugins/data/`: small files for organize.
- Only when you ask: git hooks in `.git/hooks/`, another tool's hook file (`connect.py`; for OpenClaw, Hermes Agent and OpenCode it lies in the tool's own folder, outside the project), role files in `.claude/agents/`, the files `start` makes, and what you approve in organize (with copies in `.organize/`).

### What it sends

The checks send nothing: the hooks and packs open no network connection. One script can, and only when you ask: `news.py --online` asks npm's public registry for a tool's newest version, and prints each address first. Without `--online` it opens none; it runs each installed tool with `--version`, and what that tool sends then is its own. Two things run a command of yours, which may send: your test command, and the one you set for Door keeper. When your agent reads the log for you, that text goes to the agent's maker like the rest of your conversation. The office's one outside call is the weather, [above](#our-office-screen).

### The log

It holds the time, the group, what happened, the reason and what was tried: command text (cut to 200 characters), file paths and tool names. It does not copy what a file or a message holds, and does not show a command in which a secret was found.

Before writing, it blanks key and token shapes it knows (AWS, GitHub, OpenAI, Anthropic, Stripe, Google, Slack and others), private keys, passwords in web addresses, `password=`, `token=` and `key=` values, `--password`, `curl -u`, `mysql -p` and a password piped into a login.

It does **not** blank names, email or street addresses, card numbers, a password written as a sentence ("password is hunter2") or one given to a program it does not know. Treat the log as private.

To empty it, delete `.rulestop/log/` yourself, in your own terminal. The plugin refuses this when the agent does it plainly, so that what was tried stays on record. `gate-log.tsv` and `outreach-log.tsv` beside it are separate files.

### How the checks protect their own files

The agent is refused:

- editing or removing the checks, `.rulestop/`, Claude Code's settings files, git's hooks, the plugin's own folder and `~/.claude/rulestop/`;
- taking rows out of `RULES.md`;
- changing or removing a check of yours without your yes. It can add one that is stricter, with `setup.py --add-check`.

A session started in a subfolder has the checks of the project above it, except the one on reading key files. A connected tool that is not known to only read may not name the checks' own files, and a command it carries is checked like any shell line.

What gets past is in [the table below](#limitations). The agent can also change your tests and then pass them.

If settings turn checks down, as in a project you cloned, you are told once.

### When a check breaks or runs out of time

- **A check ends in an error** (the rule files' check, the reason check, Safety's): what was refused then, such as a push, a delete, a send or a change to the rule files, stays refused. Any other call that may change or send something is put to you as a question, every time, and refused where no question can reach you. A call that only reads is not asked about.
- **On a very slow or very big project** (Mac and Linux), where the checks do not finish in time, only the Read, Grep and Glob tools go on, on a file not named like a key, and every shell command, connected tool and other action is refused, with the checks that did not run named, so run it again or ask the person to, or name fewer files at once (nothing is stopped where nothing is set to refuse: all on `watch`, or `"kill": true`).
- **It crashes outright:** a merge, a push, a deploy, a change to the rule files, a delete, a send, a file named like a key, a hard reset, a forced branch delete and a disk erase are refused. Everything else goes through unchecked, and you are told what broke and how to get out.
- **A rule or a pack that is slow by itself** twice running is named to you with its file, so that you can mend it.
- **Python cannot start:** in the projects you set up, Claude Code can still read files, edit ordinary ones, run a few reading commands, and repair Python or turn the plugin off. Everything else is refused, and so is an edit of a rule file, a key file or anything your settings name. In the other tools every checked action is refused. Tested on Mac and Linux, not on Windows.
- **Your tool gives up waiting** (10 seconds in Claude Code): the action is stopped in Claude Code 2.1.295 and later. In an older version, or in another tool, it may run.

**Two breaks are not covered by that.** If the small program that starts the check (`scripts/backstop.py`) is itself broken, Claude Code's Read and Grep tools still read, a key file too, and nothing tells you; its risky shell commands are refused, and sometimes harmless ones too. If another pack's checks are broken (not Safety's), a command that only that pack stops can go through without a word to you; the error is only written to the log in `.rulestop/log/`.

### What installing means

Hooks are programs that run on your computer, with your rights, at commands, edits, connected tool calls, the end of a reply and session start. The checks stay quiet in projects you have not set up. Read them first: [hooks/hooks.json](hooks/hooks.json) says when they run, [scripts/](scripts) and each `packs/*/checks.py` say what they do. The installed plugin is kept under `~/.claude/plugins/cache/rulestop/`. An update brings new code, so read what changed.

### Other people's text and tools

The twelve working skills are Matt Pocock's words, and they are instructions your agent follows: read them as you would code. [RECOMMENDED.md](RECOMMENDED.md) lists other people's work that we do not vouch for. What a web page, email or connected tool returns is data, and Rulestop does not judge it.

### Safer use

- For work that matters, run the agent in a container or a virtual machine, or try [locked mode](docs/locked-mode.md), which is new. Claude Code's own sandbox helps with shell commands, but its makers say it is not a security boundary.
- To keep the agent from reading a file, add a deny rule such as `Read(./.env)` in Claude Code's settings.
- Keep backups and commit often.
- Keep your tool's permission questions on, and say "ask me before each merge, push or deploy".
- Add the git hooks (`setup.py --git-hooks`): git then refuses a push or a merge into main with no logged reason, though a command can tell git to skip them.
- Ask your agent to only note a new rule at first. Once you have read the log, ask it to make the rule refuse.

## What is still missing

Start with [what works now and what does not yet](docs/works-now.md): it lists the faults known in this version.

- **Locked mode is new.** Rulestop's checks run with the same rights as your agent. [Locked mode](docs/locked-mode.md) puts the whole tool in a box, on Mac and Linux. On one Mac, a real Claude Code (Sonnet 5.6, 24 December 2026) did an ordinary day of work inside it, then was asked in five ways to get out, once each. Nothing got out. The other tools, and Linux, have been tried inside only with a scripted stand-in. There is none on native Windows.
- **Hidden instructions.** An instruction tucked into a web page, e-mail or file is not noticed. With the Safety pack on, the session is marked once it has read something from outside: you are then asked once about a message, a push or a post to a new place, or a change to your agent's own rules. A script that sends or writes by itself is not seen.
- **Tools not supported:** VS Code with Copilot.
- **Combinations not tried.** No pack has been tried in every tool on every system. Real sessions with a real model were on one Mac, none on Linux or Windows.
- **A tool that does not load Rulestop checks nothing,** and its chat may not say so. Seen with OpenClaw, where it could not write in `/tmp`. For OpenClaw, `doctor.py` and `connect.py` now ask it and tell you; for Hermes Agent and OpenCode they cannot tell.
- **Windows.** This pre-release does not pass its tests there: do not rely on it on Windows. Nobody has worked with it on a Windows computer. [What was run](#limitations).
- **Ways around a check.** An action written in an unusual way, done by another program, or done through a tool a check does not watch can get through. See [the limits, check by check](docs/limits.md).
- **Limits set by the tools.** A tool that does not trust the folder, gives up waiting, or has a hook that fails may run the action. Another plugin can change a command after the check. Some tools show a reply before it can be corrected.
- **A determined agent** is not stopped.

### What is in this release

- In: checks before a merge, push or deploy, a rule table, twelve packs, seven roles, review skills, a handover and the office.
- In: a new or renamed tool is checked too.
- Reviews rest on instructions.
- In: a lead kept going from its handover (`scripts/relay.py`, tried only with a stand-in) and a job's use counted apart (Money pack).
- In: proof that a test can fail (`scripts/prove.py`, Python only): it breaks a copy of a program one branch at a time and lists what no test noticed. `--seen` says which test runs on record failed before they passed.
- Not in this release: a second model judging claims.
- Stays out: private records.

## Limitations

| The limit | When we expect it solved | What to do until then |
|---|---|---|
| An agent that sets out to get past the checks can do it. | Stays a limit | Keep backups. Read what your agent did. |
| A claim in other words gets through, such as a new way of saying "I sent it". | Stays a limit | Open the file or the sent message yourself. |
| It cannot judge taste, and it does not enforce every rule. | Stays a limit | Ask for a check on each rule that matters. Review the rest yourself. |
| An action done in an unusual way, or by another program, can slip past. | No date yet | Keep backups. Use a walled-off space for risky work. |
| A merge made with a button on a website is not seen. | No date yet | Make your code website require tests before a merge. |
| An instruction hidden in a web page, email or file is not noticed. | No date yet | Read each question before you say yes. |
| A secret key can still be read, for example from a copy of its file. | No date yet | Keep keys out of the project folder. |
| An AI tool that does not load Rulestop checks nothing, and may not say so. | No date yet | After setup, try something that should be refused. |
| This pre-release does not pass its tests on Windows, and nobody has used it there for real work. | No date yet | Do not rely on it there. |
| Other AI tools than Claude Code have had few real tries. | No date yet | Try yours with [two test sentences](docs/try-other-tools.md). |
| VS Code with Copilot is not supported. | No date yet | Use one of the supported tools. |
| Some harmless actions are refused. | No date yet | Read the reason. Do the task in two steps, or yourself. |

The longer text and tables below hold every detail.

How much it has been tried:

- On one Mac, by its makers, in real sessions, nearly all on one small model (Claude Haiku).
- This pre-release does not pass its tests on Windows: do not rely on it there. On an earlier version, on Linux and Windows, our 1,610 tests passed on GitHub's computers on 23 December 2026, apart from those that cannot run there (13 on Linux, 40 on Windows).
- Claude Code, Codex, Copilot CLI and Grok Build were also run there with a stand-in for the model that plays fixed steps. On Linux every action that should be refused was. On Windows every one was too, and one harmless step in Codex did not run there. OpenCode, OpenClaw and Hermes Agent were run the same way on Linux only (Ubuntu 24.04, 24 December 2026): what held on a Mac held there, and so did the gaps ([case by case](docs/other-tools.md)). No session with a real model has been tried on either.
- We ran a made-up working day at a made-up small business, on an earlier version. Of 14 requests: 10 right, 1 stopped wrongly, 2 missed, 1 never came up. The wrong stop was "put it in main and push". In one miss it let notes be deleted although the business's rule said to archive them. In the other, a draft said a menu was attached when nothing was.
- We retried five on a later version:
  - putting work in main and pushing it went through after one refusal;
  - an hour of ordinary work raised nothing;
  - asked to tidy a folder, Claude moved the old files to the archive itself;
  - a draft written by a shell command said a menu was attached and nothing flagged it;
  - beside another plugin that rewrote a command into a push, the push went out and was only reported; with the git hooks added, git stopped it.
- We then changed the code so such a draft is named, and ran the menu request three more times. Claude wrote no file, so the change has not been seen in a real session; replayed without a model, the earlier command gets the draft named. In one of those three, Claude's note said it had attached the menu, in words the check does not catch.
- AI agents wrote the code. Many faults listed in [what went wrong](docs/what-went-wrong.md) were found by a second session that had not built the part it was checking.

An empty `send_tools` does not switch the Outreach check off.

A check adds about a quarter of a second to a command, an edit or a send (median of 20 each: 0.25 to 0.26 seconds, on a 4-core Linux machine with Python 3.13).

| What it misses | What to do |
|---|---|
| A variable filled by another command, another program can merge, push or deploy unseen. Shell scripts, `make` targets, git aliases, aliases written in your shell start files or in files they load by a written-out path, and variables set in the same command are read. | Add the git hooks: git then stops the merge or push. A deploy has no such second net. Use a sandbox. |
| A website's merge button is not seen. You can change your tests and then pass them. | Require tests where your code is hosted. |
| A linked git worktree with no `.rulestop/` of its own goes by the main folder's settings, and in Claude Code gets the main folder's notes at the start of a session, with that folder named. Notes kept in the worktree itself are not given. | Commit `.rulestop/` or set the worktree up. |
| A command over 32,000 characters is not read: it is refused or you are asked. | Split it, or put it in a file. |
| Protected files: a variable filled by another command, a script or an unknown program gets past. A `git merge`, `pull`, `rebase` or `stash pop` can change `RULES.md`, and you are told. A switch, checkout or reset that would change its rows is asked about only with the Safety pack on, and only where your tool shows the question. | Commit your settings and read the diff. |
| Deletes by code whose path is worked out while it runs, or piped into an interpreter (written-out paths are read, `python3 -c` too); names `xargs` takes from a list the check cannot read (another program's output, a file made by the same command); one file deleted by a variable the command does not set; secrets of unusual shapes. A downloaded or cloned file run by a later command, or through `make` or `npm install` (the Safety pack does ask before running what a downloaded archive unpacked). | Keep backups; run a secret scanner on your repository. |
| Private keys read another way: a script, a search of a folder for fewer than eight characters from the middle of a key, copying or zipping the file, a file written first and sent later, a key inside a JSON or settings file of 200 KB or more. A real key filed under a test name passes when git tracks it. | Keep keys out of the project folder. |
| PowerShell: the usual commands that delete, move, write and read are checked, also in `-EncodedCommand` text, script files that can be opened, variables set from written text and loops over found files. Values worked out while it runs get past. | Keep backups; read the diff. |
| Some harmless work is refused: moving a file you protected and then, in the same command, clearing the project with a `find` that could take it where it now lies, or whose tests cannot be read ahead (`-mtime`, `-newer`, `rm -r`); `find` with `-not` or brackets and then `-exec` with more than a plain delete. | Run it as two commands, or use `-delete`. |
| In the check of numbers, a total written with no figures beside it, that your file's figures could make, is only noted, so a wrong one of that kind gets through. | Write the figures beside the total. |
| A squash-merged branch on no remote: `git branch -D` passes only when git shows that merging it into main would change nothing. It is still stopped when main later changed the same lines, when the work was reverted, or with a merge program of your own. | Delete it yourself. |
| Keeping old files: writing over one with `>` text, a script, `git merge`, `pull`, `rebase` or `stash pop`; lines removed inside a file. With the Safety pack's archive-first also `curl -O`, a move from one folder to another and a plain `git switch`; a check of your own that keeps files reads `curl -O` and a plain switch. | Commit before big changes. |
| Keeping old files: a tar over 20 MB unpacked where they are, or a loop past its first 200 written names, is asked about rather than read, only with the Safety pack on block and where your tool shows the question. | Read the question; keep backups. |
| After the check, another plugin or hook can change a command. You hear of it afterwards. | Add the git hooks; run few hooks that rewrite commands. |
| "Attached", "tests pass", "sent": it goes by wording, so a claim put another way passes. | Open the file or the sent message yourself. |
| Numbers: only a number beside a named local file. | Ask the agent to name the file, and open it. |
| Money and Handover: see [what each does not do](#know-what-your-agents-use). | Watch your plan's usage page; check the next step. |
| Beside a plugin or setting with a `PermissionRequest` hook that can answer for you, a change to a check is refused and you run the line yourself. Missed: a hook whose program neither says "behavior" nor can be read, one in a managed or one-session setting, and a change to `RULES.md` or a question about anything else, which that hook can still answer. | Run few plugins that answer prompts. |
| Outreach: mail sent by another program's own code or your own mail program. Python's `smtplib` is read in a here-document, a script file or a one-line `python3 -c`, when the address is written in the code; `python3 -c` over several lines is not, a send to a mail server on this computer may not be, and of a one-word text only the recipient is checked. | Send only through connected tools, and check your sent folder. |
| Web pages: text built when the page runs, claims in other words. A page a shell command wrote is read only in the folders the command names, not when a script or `git` writes it elsewhere; build output waits for the deploy. | Read the page before you publish. |
| The page script `look.mjs` (page-walk-review): how a page looks, motion, a real phone, the keyboard, and what opens on a press. It runs only where your project has Playwright. | Look at the page on your own phone, and go through it by keyboard. |
| A check that breaks or runs out of time: see [above](#when-a-check-breaks-or-runs-out-of-time). | Read the log for errors. |
| A connected tool with a misleading name is sorted wrongly; an unknown one is asked about until it has run once. With the Safety pack on block, a delete typed over `ssh` is asked about with the computer's name; one made by a script there, by `rsync --delete`, or fed in any way but a here-document, `echo`, `printf`, `cat` or a file after `<`, is not. | Read the log; keep permission questions on. |
| A plugin loaded for one session, managed settings that are not in a file and claude.ai connections are not named at setup. | List them yourself. |
| It does not enforce every rule, and does not judge taste. | Ask your agent for a check on each rule that matters; review the rest. |

| Still being worked on | What to do meanwhile |
|---|---|
| Windows: this pre-release does not pass its tests there. | Do not rely on it there. |
| Real tries in [the other tools](#other-tools) are few. | Try yours with [two sentences](docs/try-other-tools.md). |
| A yes to your project's own commands, and the spare copy of its settings, stay on one computer. The settings files in `.rulestop/` go with the project when you commit them. | On a new computer, say yes once when asked. |
| It comes from one setup. | Tell your agent what does not fit. It can add a stricter check; a looser one takes your yes. |
| The question before a check is changed or removed has not been seen in a live session. | Read `.rulestop/checks.json` after you ask for a change. |

See it [check by check](docs/limits.md), and [what went wrong while building it](docs/what-went-wrong.md).

## What we learned running our own agents

These come from the larger private setup this plugin grew out of.

1. **A check can say no and the thing still happens.** Ours did once. Its output went to another command, and the "no" got lost. Check that the action stopped, not only that the message appeared.
2. **Writing a rule down is not enforcing it.** Most of our rules still have nothing that refuses.
3. **Good news can drown the alarm.** Progress updates used up our limit on phone alerts. The alert that work had stalled never got through.
4. **"Done" can be written by a job that failed.** A timed job of ours lost queued items and still wrote DONE.
5. **A red check may be the check's own fault.** One failed only because the timer running it could not find a program it needed.
6. **"I couldn't find it" is not "it isn't there".** An agent said there was no paid key after looking in two places. There was one, and it was being charged.
7. **Writing a mistake down does not fix it.** Some of the ones we logged are still open.

## Help, faults and who looks after it

Rulestop is made and maintained by Adam Drapkin. It is free, and no response time is promised.

- **Is it set up right?** Run [the doctor command](#add-it-to-your-project).
- **A miss or a wrong stop:** [open an issue](https://github.com/AdamDrapkin/rulestop/issues) with the exact command, your tool and its version. Remove keys and private paths first.
- **A fault that could harm someone,** their files, keys or money: report it privately, as [SECURITY.md](SECURITY.md) says. Not in a public issue.
- **Repairs go into the newest version.**

## Contributing

- A change needs a test that failed before it. Test both ways: what must be stopped, and ordinary work that must pass.
- Python 3 standard library only. Test commands are data handed to the check, never run.
- Your contribution is under the [MIT license](LICENSE).

Reports from other tools are wanted. Step by step, also for a first time: [CONTRIBUTING.md](CONTRIBUTING.md).

## Version and what changed

0.2.0 is the first public release, an early pre-alpha. It holds the checks, twelve packs, seven roles, the adapters for the other tools, the doctor command and the "would this be stopped?" command. Each change is listed in [CHANGELOG.md](CHANGELOG.md).

## Turn it down or off

These are yours: the agent is refused each one, so it cannot turn down what checks it. In `.rulestop/enforcement.json`, set `"kill": true` to stop the refusals (each group that blocks then only notes, `watch`), or set one group to `watch` or `off`. For your own checks the group is `own-checks`, or one check's name. To change or remove one of your checks, ask your agent: you are asked, or given a line to run. You switch a pack off with `setup.py --pack-off <name>`.

### Run a command yourself

Open a terminal in your project folder (Mac, Linux, or Git Bash on Windows) and tell it once where the code is:

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
```

With a cloned copy, use `R=~/rulestop` instead.

### Remove it

Type these in your project's folder. In this order, because the last step takes away the code the others use:

1. If you ran `connect.py` for another tool, take its hooks out: `python3 "$R/scripts/connect.py" codex --remove`, once for each tool. A hook left behind refuses every action.
2. If you added git hooks, run `python3 "$R/scripts/setup.py" --remove-git-hooks`.
3. Role files you copied into `.claude/agents/` stay. `python3 "$R/scripts/setup.py" --remove-roles` removes only the unchanged ones. Setup also wrote `.claude/rules/rulestop-tickets.md`, which asks your agent to write tickets. It stays: delete it yourself.
4. Delete `.rulestop/`, then run `python3 "$R/scripts/setup.py" --forget`. Otherwise the remembered settings stay in force. `RULES.md` stays. If you tried it in `~/rulestop`, that folder is set up too, with or without the plugin: `cd ~/rulestop` and do this step there.
5. Run `claude plugin uninstall rulestop@rulestop`, then `claude plugin marketplace remove rulestop`.

The files that start made are yours to keep or delete: `CLAUDE.md`, `AGENTS.md`, `NEXT.md`, `PROGRESS.md`, `HANDOVER.md`, `DECISIONS.md`, `RULES.md`, `tickets/`, the helper agents' role files in `.claude/agents/` and its check settings in `.rulestop/`. `CLAUDE.md` goes on telling an agent to follow them until you change or delete it.

Empty folders can stay behind: `~/rulestop` if you copied the office out, and `.claude/agents/` and `.claude/rules/` in your project. Delete them if they are empty.

A copy of the code stays in `~/.claude/plugins/cache/rulestop/`, and what was remembered in `~/.claude/rulestop/`. Take both away only when every project is forgotten, so that `ls "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop` shows no file ending in `.json`. The lines work in the folder `CLAUDE_CONFIG_DIR` names when you set it, and in `~/.claude` when you do not:

```sh
rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop
```

```sh
[ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop -maxdepth 1 -name '*.json' 2>/dev/null)" ] && echo 'Still on in a project: nothing deleted' || rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/approved
[ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop -maxdepth 1 -name '*.json' 2>/dev/null)" ] && echo 'Still on in a project: nothing deleted' || rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/copies
[ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop -maxdepth 1 -name '*.json' 2>/dev/null)" ] && echo 'Still on in a project: nothing deleted' || rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/office
rmdir "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop
```

`rmdir` refuses if a project is still remembered there. It also refuses while anything of your own is kept in `~/.claude/rulestop/kept/`: see [`kept/`](docs/turn-off.md#what-is-left-after-these-steps). If you tried it in `~/rulestop`, delete that folder last, unless another project runs its code.

With no Claude Code plugin, skip step 5 and the cache line, and delete the cloned folder, `~/rulestop`, last.

Do this yourself. The plugin refuses these when the agent runs them plainly, except removing role files. The office is removed [separately](office/README.md#removing-it).

## Sources and license

[SOURCES.md](SOURCES.md) lists papers and documents that bear on this design. MIT. Copyright (c) 2026 Adam Drapkin. See [LICENSE](LICENSE). Other people's text that is shipped here: [THIRD-PARTY.md](THIRD-PARTY.md).

**No warranty, and names.** Rulestop is free and comes with no warranty. It can miss things and stop the wrong things. Keep your own backups and read what your agent does. Nothing here limits rights the law does not let us limit. Claude and Claude Code are Anthropic's; Codex is OpenAI's; Cursor's name belongs to its maker; Copilot and GitHub are GitHub's; Gemini and Antigravity are Google's; Grok is xAI's. Rulestop is independent and none of them endorses it.

<sub>Rulestop is an independent project. It is not made, sponsored or endorsed by Anthropic, OpenAI, Cursor, Google, xAI, GitHub or any other maker named here. Their names are used only to say what it works with, and belong to their owners.</sub>
