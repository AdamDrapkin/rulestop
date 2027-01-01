# Disk care pack

A disk fills with work copies nobody uses and temp folders nobody cleared. Removing the wrong one cannot be taken
back, so this keeps whatever it cannot answer for.

## Use it
From your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

`python3 "$R/scripts/setup.py" --pack disk-care`, then `python3 "$R/packs/disk-care/care.py"`

The second line lists what may go, the space each frees and why, and what is kept and why (by reason when that is long; `list --all` names each). It removes nothing. To
remove exactly that list, run the command it prints, in your own terminal, within one hour. Each thing is judged
again just before it goes, and what changed since is kept. The agent is refused that command, on `warn` too.

## What may go
- A work copy (git worktree) of this project whose branch is joined into the main branch, with nothing unsaved. It goes
  by `git worktree remove`, never with force. The branch stays.
- A session folder or loose file in Claude Code's temp folder, unchanged for 24 hours, that no program uses.
- Neither one goes while something outside it still points into it: a link, or a running program that stands in it,
  runs it, holds or maps a file of it, listens on a socket in it, or names it in its command or environment, by a
  full path or one taken from where it stands. A word that is just the folder's name counts too, when the program
  stands beside it, but not the value of a setting named for a mode, a level, a colour, a language, the terminal or
  the user (`MODE=lib`). A kept link is named. An old shell
  that only remembers a folder (`OLDPWD`) holds it too: close it and list again.

## What it never touches
Unsaved, staged, ignored, hidden, stashed or unjoined work; commits on no remote, where there is a remote; a copy that
is locked, detached, at the tip of the main branch, changed in the last hour or with a program in it; the project
folder; a link that points outside, or what it points to; a name that says backup, keep, unsaved or uncommitted; another
user's file; a temp folder holding a git copy or another disk; whatever cannot be read. Installed packages
(`node_modules`, `__pycache__`) do not hold a copy back.
A folder with something mounted inside it is kept. So is one whose files are also in use at another place, since
removing it would delete them there: a part of it, or a folder above it within Claude Code's temp folder, is mounted
somewhere else or is a layer of an overlay mount, or a disk image in it is in use as a disk (Linux).
Where the project or one of its work copies cannot be read through, nothing is removed at all, and the folder is named.

## The warning
When free space is under `"min_free_gb"` (10 to start, in `.rulestop/packs.json`) you are told, at most once a day.
Nothing is removed by a timer.

## It cannot see
- A session still open but quiet for over a day, when its command does not name the session. Close old sessions first.
- Links anywhere but in the project, its work copies, Claude Code's temp folder and your home folder down to three
  levels (`~/a/b/link`). A link deeper in your home or elsewhere on the disk does not hold a folder.
- A folder's path written inside a file (a config file, a `.pth` line, a script, a crontab).
- A part of a temp folder mounted a second time where only another container sees it (one with its own list of
  mounted places), or on macOS. Removing the folder deletes those files there too. The same for a folder above Claude
  Code's temp folder mounted a second time (all of `/tmp`, say), for an overlay mount whose layers were given by
  relative paths, and on macOS for a disk image in use. On Linux each of these takes the administrator (root).
- Files shown a second time by a program and not by the system (`bindfs`, `fuse-overlayfs`). That needs no root.
- A relative path named by a program that has changed folder since, one the program puts together from pieces, one
  with a space inside a longer line of shell, one with no `/` glued to an option other than `-I`, `-L` or `-C`, and
  on macOS any relative path. A socket bound by one in a program that has changed folder, or in a container with its own network, when `lsof` is not installed.
- Programs of another user, or on another computer that shares the folder, and what the system does not let be read
  of your own.
- On macOS a program's environment is asked of `ps`; this was not tried there.
- A temp folder that holds a jj or Mercurial repository is judged as plain files: only git copies are told.
- A copy under a folder named keep (its own name and its branch are read, not the folders above), a commit held only by
  a `refs/worktree/` name, or a merge started and not committed with no file changed: these do not hold a copy.
- On Windows, which folders programs are in, and where Claude Code's temp folder is. There it lists work copies
  only, and removes nothing.
- Temp folders of other agent tools: it reads Claude Code's only.
- Whether an old temp file is one you still want. Read the list before you run the command.
- A removal the agent does another way (a script of its own, `rm`). The Safety pack is for that.
