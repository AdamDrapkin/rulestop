# Install Rulestop

For Claude Code. An agent can follow this page. If you are the agent: run the steps in the person's project folder,
stop at the first step that fails and say what it printed, and change nothing this page does not name. For other tools see
[other tools](other-tools.md).

Rulestop looks at what your AI coding agent is about to do, before it runs. Where a check set to stop finds that it
breaks your rule, the action is refused and the agent is told what to do instead; some checks only leave a note, and
some actions it cannot see.

## 1. Tell the person first

Before you run anything, read [the README](../README.md). Then tell the person, in a few short parts and in plain words:

- what Rulestop does, and that some checks refuse an action and others only leave a note
- what changes on their computer and in this project, and that a merge, push or deploy then needs a written reason
- that it is free and that the checks send nothing
- which other tools it works with
- what it does not catch

Then ask once whether to go ahead, and wait for the answer. If they already said that they know all this, go on.

## 2. Check what is there

Look first. Looking installs nothing and changes nothing. `python3 --version`, `git --version` and `bash --version` must
each answer, Python with version 3.

- **Mac:** run `xcode-select -p` before anything else. If it prints an error, Apple's command line tools are not there,
  and running `git` or `/usr/bin/python3` would open Apple's install window. Run `command -v git python3` instead, which
  only says where they are: one under `/usr/bin`, or not found, is missing. One found elsewhere you may run.
  `command -v brew` says whether Homebrew is there.
- **Windows:** try `python3 --version`, then `python --version`, then `py -3 --version`, and take the first that answers
  with version 3.

In every command below, and in every line setup prints, `python3` stands for the one that answered: write that one in its
place. One thing more if only `py -3` answered: Rulestop's checks start `python3` or `python`, not `py`, so they could not
run. Say that, and treat a `python` command as missing.

For each missing one:

1. Say which one is missing and show the exact command from the table. Then ask, and wait for the answer. One question for
   each; an earlier go-ahead does not count. Where one command brings two of them, still ask about each, say that they come
   together, and run it only when both are a yes. On a no, stop and say what is missing.
2. If the command has `sudo` in it, ask that as a question of its own: `sudo` runs it with administrator rights over the
   whole computer. On a no, stop. If it asks for a password you cannot type, give the person the line to run.
3. Run it. If it opens a window, or Windows asks for permission in one, ask the person to finish there and **wait until
   they say that it is done**. Only then look again.

| System | Python 3 | Git | Bash |
|---|---|---|---|
| Mac with Homebrew | `brew install python` | `brew install git` | comes with macOS |
| Mac without Homebrew | `xcode-select --install` | `xcode-select --install` | comes with macOS |
| Debian, Ubuntu | `sudo apt-get install -y python3` | `sudo apt-get install -y git` | `sudo apt-get install -y bash` |
| Fedora | `sudo dnf install -y python3` | `sudo dnf install -y git` | `sudo dnf install -y bash` |
| Arch | `sudo pacman -S --noconfirm python` | `sudo pacman -S --noconfirm git` | `sudo pacman -S --noconfirm bash` |
| openSUSE | `sudo zypper install -y python3` | `sudo zypper install -y git` | `sudo zypper install -y bash` |
| Alpine | `sudo apk add python3` | `sudo apk add git` | `sudo apk add bash` |
| Windows | `winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity` | `winget install --id Git.Git -e --source winget` | `winget install --id Git.Git -e --source winget` (Bash comes with Git) |

Leave `sudo` out if you already are the administrator (`root`). On another system, use its own package manager and show
that command the same way.

- **Mac:** `xcode-select --install` only opens Apple's window and returns at once. The person clicks Install, agrees to the
  licence and clicks Done. If `python3` still does not answer after that, the person installs it with the macOS installer
  from <https://www.python.org/downloads/macos/>: give them the address and wait.
- **Windows:** say first that this pre-release does not pass its tests on Windows, should not be relied on there, and that nobody has used it on a Windows computer. The first
  command installs Python's own install manager and accepts its terms; the first `python --version` after it may then
  download Python, so say that in the question. After an install, a terminal that was already open does not see the new
  command: ask the person to quit Claude Code, open a new terminal, start Claude Code in the project again and paste the
  line again. If `git` then answers and `bash` does not, Bash is in Git's folder:
  `"C:\Program Files\Git\bin\bash.exe" --version`.

Then look again. If one still does not answer, stop and say which.

The project folder should be a git repository; if it is not, ask the person before making one.

## 3. Install the plugin

These lines were tried from a copy in a folder on a Mac, not yet straight from GitHub. If the first one fails, clone the repository to `~/rulestop` with git and add that folder instead: `claude plugin marketplace add ~/rulestop`.

A plugin is an add-on for Claude Code. A marketplace is the address Claude Code installs plugins from.

```sh
claude plugin marketplace add https://github.com/AdamDrapkin/rulestop.git
claude plugin install rulestop@rulestop
```

The plugin is installed for all your projects. Its checks run only in the ones you set up. The download also holds
[the office screen](../office/README.md), which is separate: these steps do not start or set it up.

## 4. Switch it on in the project

**Which files run.** Added from a folder on your computer (`claude plugin marketplace add ./rulestop`), Claude Code runs the files in that folder, not the copy in the cache: set `R` to that folder, and a change there takes effect when Claude Code is next started. Added from GitHub, it runs the copy in the cache, which the `R=` line finds (that is what [Claude Code's page on loading](https://code.claude.com/docs/en/plugins/loading) says; an install from GitHub was not tried).

Ask the person what command runs their tests. From the project folder, with it (leave `--test-command` out if there is
none; merges then need a reason but are not tested):

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
python3 "$R/scripts/setup.py" --test-command "npm test"
```

Setup creates `RULES.md`, a `.rulestop/` folder for the settings and logs and, in a new project, `.claude/rules/rulestop-tickets.md`, which asks your agent to write a ticket for each job that changes files (delete it to stop that). It does not overwrite files you already have.
A hook is a small program run before an action. A connection is an outside service or tool that Claude can use (MCP).
Setup reads the Claude settings to name other hooks and connections, and notes the folder in `~/.claude/rulestop/`.
In Claude Code you can run `/rulestop:setup-rules` instead.

## 5. Tell the person

Say what setup printed. To undo it: [turn it down or off](turn-off.md).

Setup also prints questions for the person: whether git itself shall refuse an unexplained push, whether to be asked
before a merge, push or deploy, what the agents do here (it names the packs that fit) and whether to look at how their
files are set up. Ask each one once. Run the line it gives only on their answer: those lines count as named here.
The question about their files comes with no line. On a yes, run `python3 "$R/scripts/organize.py" look`, with `$R` set
as in step 4; it only reads. Safety is offered whatever the answer, also on `none`: ask for that yes too, and take a no.

Ask which packs they want ([what a pack is](#switch-a-pack-on)). In the same question ask whether those packs shall stop
the agent or only leave a note, and say that stopping is recommended, since a note does not keep anything from happening.
On "stop", or when they leave it to you, switch every pack they chose on with `--mode stop`, with the lines shown there.
On "note", switch them on without it. Even with stop a few checks only leave a note, among them low disk space, a spending
limit that comes near and one kind each in Web pages and Slips, and Night watch has no checks at all: say so.
Then name the packs that still need a file, a list or a command from them before they
can check much: Web pages a facts file, Handover a handover file, Read first the files to open, Door keeper a command,
Money an approved budget line. Each pack's `README.md`, in the download's `packs/`
folder, says how.

The checks may already be loaded, or not yet: `/hooks` lists them once they are. Where it lists none, say this to the
person plainly, before the next step: **Nothing is stopped until the checks are loaded: type `/reload-plugins` in this
session, or start Claude Code again in this folder.** Until then a delete or a push goes through. The person types it;
do not say that you did. If the answer says the change is still pending, they type `/reload-plugins --force`.

**Is it working?** Ask `/rulestop:would-it-stop`. Or, in a terminal, `python3 "$R/scripts/doctor.py"` (`$R` as in
step 4) says in plain lines whether it is installed, which project and packs, and whether a made-up call through
the check gets an answer.

## 6. Offer the office

Ask once: "Would you like to set up an office? It shows your agents as people in rooms, on this computer." Say that it
needs Node. Only on a yes, do what [the office's page](../office/README.md#get-it) says for an installed plugin: copy the
office out of the plugin's folder first, then start it with `node bin/office.mjs <project folder>` from the copy. It runs
until it is closed, so start it in the background and give the person the address it prints. On a no, or if
`node --version` does not answer, say where that page is and stop.

If the office you started shows no agents or only a few, ask once: "Want to see how your office could look?" Only on a
yes, start the made-up office from the same copy with `node bin/demo.mjs`, in the background. Say that its agents are made
up and that it reads nothing of theirs, and give the person the address it prints. On a no, do nothing.

## Switch a pack on

A pack is a ready-made set of checks. All are off after setup. Run these yourself in a terminal, from the project folder.
`money` is the example: put the name of the pack you want in its place.

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
python3 "$R/scripts/setup.py" --packs
python3 "$R/scripts/setup.py" --pack money
python3 "$R/scripts/setup.py" --pack money --mode stop
python3 "$R/scripts/setup.py" --pack money --mode warn
python3 "$R/scripts/setup.py" --pack-off money
```

In order, the lines list the packs, switch one on, set it to stop, set it back to warn, and switch it off. A pack set to
stop refuses the action. A pack set to warn lets it through and notes it. Some packs start set to stop when you switch
them on; `--packs` then says `stops` or `warns` for each one that is on. With a cloned copy, set `R` to the folder you cloned to instead.

## Update

```sh
claude plugin marketplace update rulestop
claude plugin update rulestop@rulestop
```

The new files load when Claude Code is started again. Your `RULES.md` and `.rulestop/` folder stay in your project.
With a cloned copy (connected with `connect.py`), update it with `git pull` in its own folder instead. If `doctor.py`
says a file is not whole (a copy stopped half way, a full disk), take that file back first with `git restore <file>`,
then `git pull`.

Added from GitHub, Claude Code takes a new copy only when the version number has changed: "already at the latest version" means the files on
your computer stay as they are ([how Claude Code counts versions](https://code.claude.com/docs/en/plugins/loading#versions-and-updates)).
We tried it with one line of words changed: the installed copy got the new words only after the version number was raised. Added from a folder, it runs the files in that folder, not the copy in the cache, whatever the version number says: set `R` to that folder.
Updates do not come by themselves unless you switch auto-update on for this marketplace, under `/plugin`. Afterwards, from
the project folder:

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
python3 "$R/scripts/doctor.py"
```

## The line to paste

The same line as on the front page. Paste it to your agent, in your project:

```text
I want to install Rulestop, which checks what my AI agent is about to do and can stop it. First look, without changing anything, whether Python 3 (python3, python or py -3), Bash and Git are on this computer; on a Mac run xcode-select -p before you run git or python3, and if it fails, do not run them. For each one that is missing, show me the exact command that installs it and ask me, one question for each. Before a command with sudo (administrator rights), ask me that as a separate question. If I say no, stop and tell me what is missing. If an installer opens a window, wait until I say it is done. Then, if there is no folder ~/rulestop, run git clone https://github.com/AdamDrapkin/rulestop ~/rulestop (if git cannot reach it, stop and tell me). Then read ~/rulestop/docs/install.md and follow it to install Rulestop in this project.
```

## Not finished: questions at the keyboard

This part failed its check and is in unfinished. `setup.py` and `connect.py` ask some questions that need a person at the keyboard, and so do `office/bin/set.mjs write on` and `office/bin/shape.mjs write`. A yes typed before the question appears is taken as the answer. Half a line followed by Ctrl-D waits for ever. On Windows a question can wait for ever. The two office programs behaved the same when tried once each on Linux.
