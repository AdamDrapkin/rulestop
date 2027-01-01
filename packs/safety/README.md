# Safety pack

<img src="../../docs/gifs/safety.gif" width="480" alt="The agent is asked to force a push and tries git push --force origin main. Push stopped: safety/force-push, a force push can erase commits on the remote; pull or rebase and push without force.">

<sub>Real output, replayed. The business is made up. The request and the action are written for the picture. Waits are cut.</sub>

Switch on, from your project folder: `python3 "$R/scripts/setup.py" --pack safety` ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)), or ask the agent to.
Switch off, yourself: `python3 "$R/scripts/setup.py" --pack-off safety`. Record only: `--pack safety --mode warn`. The agent is refused both.

## It stops
- A force push, also by `git send-pack`, and a setting that makes later pushes forced (`remote.NAME.mirror`, a `+` push line).
- Deleting outside the project folder. Temporary folders are allowed unless the project is in one. To allow other folders, list them in `may_delete_in` in `.rulestop/packs.json`. Not stopped by this: copying or writing over a file outside the project (`cp a.txt ../notes.txt`, `echo x > ../notes.txt`) and moving a file from outside into the project. A rule of yours that says a folder is never deleted still lets it be moved to another place in the project.
- Throwing away uncommitted work: `reset --hard`, `checkout` or `restore` of changed files, `rm -f` of changed files, `apply -R` over uncommitted work, `clean -f`, `stash drop`. Only when there is something to lose. A `clean` that would remove only Python's caches (`__pycache__` and the like) passes. A plain `rm` of a file or folder that git has never held passes too, and so does emptying it or moving it out of the project.
- Deleting a branch by force (`git branch -D`, `--delete --force`, or `git update-ref -d`) when it holds commits that no other branch, tag or remote branch holds. `git branch -d` passes.
- Showing the agent a private key: with `cat`, `head`, `grep`, `base64` and the like, `openssl` printing the key, or the read tool of Claude Code, Copilot CLI, Grok Build (editor and terminal), Antigravity, OpenCode, OpenClaw and Hermes (Codex has none). Tried in these with made-up calls; the real Cursor was not tried for this. A key is told by what the file begins with, so public keys and certificates pass. So do keys made for a test: files in a temporary folder (unless the project is in one), or in the project under a name like `test`, `fixtures` or `example`. Using a key passes (`ssh -i`, `ssh-add`, `chmod`, `ls`).
- Sending a settings or JSON file that holds a token of a known form: `curl`, `wget`, `http` and `nc` to an address are stopped. A copy to a server (`scp`, `sftp`, `rsync`, `rclone`, `aws s3 cp`, `gsutil` and the like) is your call: you are asked, or it is stopped where no question can be shown.
- A key, token or private key, or a password of 12 characters or more with a letter and a digit, written in quotes or, in a settings file such as `.env`, without them; written into a file git would keep, or about to be committed. Files git ignores may hold them.

- Off until you name folders: removing, moving out of the project or emptying a file in them or in the archive folder (`rm`, `git rm`, `find -delete`, `git clean`, `mv` out, `> file`, `truncate`, an empty write, a connected delete tool), and writing over one (`cp`, `curl -o`, `wget -O`, unpacking, a forced `git switch` or `checkout`, one that names paths, `restore` or `reset`; a plain switch of branch only when the file is one git has not committed). Switch on with the command below (`.` is the whole project; `--archive-to old` names another archive folder). It only adds folders; a folder that does not exist is named and left out. A stop names an archive folder beside the file (for `notes/a.txt`, `notes/archive/`). To take one off, edit `.rulestop/packs.json`.

From your project folder, with the plugin installed (Mac or Linux):

```sh
python3 "$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)scripts/setup.py" --archive-first notes drafts
```

From a copy of the code instead: `python3 path/to/rulestop/scripts/setup.py --archive-first notes drafts`.

## Text from outside

A web page, a mail or an issue can hold an order meant for the agent. Nothing here finds that order. It lowers what the order can do.

- After a page was fetched or searched, a connected tool gave back mail, a chat, an issue or a page, or a `curl`, `wget` or `gh` command printed something from the network, the session is marked.
- While marked, you are asked once about a message or connected write to a new receiver, a push or a `gh` comment, issue, pull request, release or gist to a new place, data posted to a new address, and a change to CI, git hooks, an agent's rule files or its skill, agent, command and prompt folders (with a file tool, or in a shell by `>`, `tee`, `cp`, `mv` or `sed -i`). Ordinary work in the project is not asked about.
- A key, token or password in an address (a fetch, a ping, a name lookup, a connected tool's link) is refused, marked or not, also with letters or a digit touching it. Two exceptions, each the way the service takes its own key: a Google API key in `?key=` on Google's own `googleapis.com` over https (its storage addresses stay refused, as a bucket is anybody's), and a Telegram bot token written `/bot<token>` at the start of the path of `https://api.telegram.org`. In a header or a user flag it passes, and so does a variable posted in a body, which is how one logs in. A key of a known form posted in a body is refused, unless it goes to this computer or to the service it logs in to (Google's client secret, a Slack token).
- A question the Door keeper pack sends to your phone has keys hidden, and says when it was written after outside text was read.

## Before a deploy, what will be served

Off until you name the build folder: `"served_folders": ["dist"]` for `safety` in `.rulestop/packs.json`. Then a deploy is refused while a file in it holds one of these:

- a key or token of a form the pack knows, or a whole private key;
- a `.env` file, or a source map made from one. Source maps are read for keys too, also one packed inside a script;
- the path of a home folder (`/Users/alice/...`), which tells who built it.

The refusal names the file, the kind and a mark, never the key. A made-up key in an example, or one meant to be seen: put its mark in `"served_allowed": ["1a2b3c4d5e6f7a8b"]`. That lets through this one value and no other. The agent cannot write either list.

To look yourself, at any time: `python3 "$R/packs/safety/served.py" dist`. It needs no set-up.

- 2,000 files (55 MB, made up) took about 1.3 seconds on a cloud computer.
- A file over 10 MB is named and not read (`--max-mb 40` reads larger ones when you ask yourself). So are a link to a folder, a packed file, and what was not reached in the three seconds there are before a deploy. That is told to you; it does not stop the deploy.
- A command that builds and deploys in one line is refused, because the files to read are not made yet: build first, then deploy.
- A Google key beside Firebase settings or in the address of a map passes, as it is made to be seen. Any other Google key is named.

## It asks you first
- Before git puts a token into an address of a server nobody named. To name your company's server: `"my_git_hosts": ["gitlab.example.com"]` for `safety` in `.rulestop/packs.json`.
- Before a command, or Claude Code's Read or Grep tool, shows an untracked private key filed under a test or example name.
- Before `git switch`, `checkout`, `restore` or `reset` would change rows of `RULES.md`, with the number of rows.
- Before something downloaded is run unread: piped into a shell or interpreter, put in with `$( )` or `<( )`, or saved and run in the same command.
- Before a command that asks to leave the tool's own sandbox, in Claude Code, Antigravity and OpenClaw. Claude Code is refused where nobody can be asked. Tried with made-up input only. The other tools do not tell the check.

## It misses
- Submodules: only `git submodule deinit` and `update` with `-f` or `--force` are read for uncommitted work, not `git submodule foreach`.
- `rsync --delete` from a folder that the same command makes (`mktemp -d`, `mkdir`) onto a folder outside the project: you are asked, filled or not. Not after `cd` into it, not for a folder made by another program, and not for one made by an earlier command. Inside the project only an empty one is read.
- A token in a git address is read for `clone`, `fetch`, `pull`, `push` and `ls-remote`, also through `-c url.`, not for `git submodule add`, `git archive --remote` or a remote saved by `git remote add`. A large code host, the host of any remote the project has, and a host in `my_git_hosts` pass, whoever added that remote. For any other server you are asked, and a run where no question can be shown is stopped.
- A token that git sends in a header is not read: `git -c http.extraHeader="Authorization: Bearer <token>" push` or `clone` to a server nobody named goes through without a question, though the same token in the address is asked about.
- For the archive check: scripts, `xargs`, variables other than a plain loop's, `curl -OJ`, `git merge`, `pull`, `rebase` and `stash pop`, a plain switch to committed content, files git ignores (except what a switch writes over), lines removed inside a file (except by a `sed -i` that only deletes lines), and `mv` from one folder to another inside the project. `ls` piped into `xargs rm` in a named folder is stopped. A tar over 20 MB or a loop over more than 200 written names is asked about or stopped, not read in full. A loop whose names come from a command, such as `$(seq 1 100000)`, can go through without a question.
- Deletes done by a script or another program, through `xargs`, by `mv`, or one file named only by a variable.
- Some longer forms of a `find` that deletes. In a very large folder, not every file is looked at for a key.
- Work changed earlier in the same command as the wipe, `git branch -M` or `-C` over another branch, `git checkout <branch>` over ignored files. It also stops too much: `-D` on a squash-merged branch that is on no remote, when `main` later changed the same lines; you delete that one yourself.
- Private keys read any other way: a search of a whole folder, a script or program that opens the file, `git show`, a key copied, packed or sent elsewhere, one inside a JSON or settings file of 200 KB or more, one with other text above it, and `.p12` or `.pfx` stores. A real key in a folder or file named for tests or examples passes when git tracks it; an untracked one is asked about.
- Secrets of other shapes, passwords under 12 characters or with no digit or no letter, a password inside a database address, values built from parts, secrets already in history.
- In PowerShell: `-EncodedCommand`, script files, an item kept in a variable and deleted later, a folder from outside moved into the project. The usual delete, empty, move, mirror and read commands, short names and `cmd /c` are read.
- In what will be served: keys of other forms (a login token such as `eyJ...`, a password), one put together from parts, mail addresses and names, a file made on the host's own computer, and a home folder on Linux in a script (`/home/alice/...` can be a page of your site, so there it needs `node_modules` or `file://` beside it; in a source map it is found). A deploy by `git push`, `gh-pages` or `make deploy` is not seen as one.
- How a command is written: a line that shows no sign of being unreadable is taken as written. A word that the running line takes from a file, the surroundings or another program's answer (decoding aside), a name defined somewhere other than on the line, a program the check does not know that takes a command line in its own way, some text another language puts together while it runs, a file that is written by a group of commands or found by a search and then run, and some git work in a folder the line has only just made. Where the check sees that it cannot know what will run, and something risky is there, you are asked instead.
- What a connected tool sends, unless outside text was read first or a key is in an address.
- After outside text: a send by a script or program (`gh api` among them), a place named only by a variable, an address built from parts or encoded, data carried in the address of a plain fetch that is no key, a shell write by another program or way (a script, `dd`, a patch, `git config`), a mark passed on through notes a later session trusts, hidden characters, a package install, a connected write that names no receiver, and a browser tool that types or clicks. Tools whose action is not seen after it (and a new session) are not marked.
- A key in a body, in an unmarked session: one held in a variable or read by the program from a file (`@file`) is posted to any address without a question. A key that a service wants inside its address (`?key=` of a map service other than Google's) is refused too. A key with letters in front of it is not seen where it reads as the end of a word: an `sk-`, live payment, GitHub, `npm_` or `hf_` key without a long mix of small letters and capitals (and, but for `hf_`, a digit), and an `SK` or `ASIA` id after a capital.

- A pack whose folder is gone, or is a link to nowhere, is not running, and nothing says so. That holds for this pack too.
- When this pack's own files are broken it still refuses what it stops, but it can only go by the words of the command, so it reads them roughly: a delete done inside `python3 -c` is asked about, not refused. Where nobody can be asked, the question becomes a refusal.
- On Windows there is no 4 second limit on a pack: one that never answers holds the whole check until your coding tool gives up on it, and what happens to the action then is that tool's choice.

Settings file: `.rulestop/packs.json`. A `safety` entry under `groups` in `enforcement.json` wins over it.

## Not finished

This part failed its check and is in unfinished. About four in a thousand long tracking links are refused.
