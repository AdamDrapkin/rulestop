# Turn it down or off

These are yours, so the agent cannot turn down on its own what checks it. It is refused them, with two exceptions: removing one of your own checks needs your yes, and removing role files is not refused. A check is a test made before an action, and it can refuse the action. Checks come in groups, listed under `"groups"` in `.rulestop/enforcement.json`. A group on `block` refuses, one on `watch` only notes the action in the log, one on `off` does nothing.

- In that file, set `"kill": true` to stop the refusals: each group that blocks then only notes.
- Or set one group to `watch` or `off`. For your own checks the group is `own-checks`, or one check's name.
- To take away one of your own checks, run `setup.py --remove-check <name>`; if the agent runs this, you are asked first, or it is refused where you cannot be asked. To switch off a pack (a ready-made set of checks), run `setup.py --pack-off <name>`. [How to run these](#run-a-command-yourself).

With `kill` on, or the `protect` group (the one that guards these files) on `watch` or `off`, the agent is no longer refused the commands on this page. Removing role files you have not changed is never refused.

## Run a command yourself

Open a terminal in your project folder (Mac, Linux, or Git Bash on Windows) and tell it once where the code is:

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
```

With a cloned copy, use `R=~/rulestop` instead, or the folder you cloned to. So `setup.py` on this page is run as `python3 "$R/scripts/setup.py"`.

## Tickets written without being asked
Setting up a new project writes `.claude/rules/rulestop-tickets.md`. Claude Code reads it at each start, and it asks
the agent to write a ticket for each job that changes files, so the [office screen](../office/README.md) shows it. To
stop it, delete that file, yourself. It stays when Rulestop is removed, so delete it then too. A project set up earlier
does not get it.

## Remove it

In this order, because the last step takes away the code the others use. Do steps 1 to 4 in each project you set up, and steps 5 and 6 once.

1. If you ran `connect.py` for another tool, take its hooks out first (a hook is a small program the tool runs before an action): `python3 "$R/scripts/connect.py" codex --remove`, once for each tool you connected. A hook left behind refuses every action once `.rulestop/` is gone. (`setup.py --forget`, below, also takes out any that are left, but after `.rulestop/` is deleted it no longer knows what a settings file held before: one may be laid out anew, and one that held nothing else is deleted. To get each file back as it was, run step 1. In `openclaw.json` your settings stay; its layout comes back where it was one line or one indent throughout, and a layout made by hand in another way is written anew. After `connect.py git`, run `connect.py git --remove` yourself.)
2. If you added git hooks (the same kind of program, run by git), run `python3 "$R/scripts/setup.py" --remove-git-hooks`.
3. Role files (ready-made helper agents) that you copied into `.claude/agents/` stay. `python3 "$R/scripts/setup.py" --remove-roles` removes only the unchanged ones.
4. Delete `.rulestop/`, then run `python3 "$R/scripts/setup.py" --forget`. Otherwise the remembered settings stay in force. `RULES.md` stays. Where it kept text of yours, it prints one line that deletes what this call moved aside, and nothing else; text kept before is named and left. A printed line that changes or removes something names its folder after `--in`: it works in that folder only, for the project it was printed for and, where there is a backup, for that one backup, and after `--forget` or a move it changes nothing, so run the command that printed it again. It also stops in a copy of the project and in a git worktree of it. The exceptions name no folder and act on the one you are in, so run them only there: start's `start.py --what ...` line, doctor's line that sets up a new project, `budget.py ask` and `budget.py prices`, `reason.py`, `handover.py new`, and the `company.py` lines, which helpers run from their own worktrees. So do the line the disk-care pack prints to remove old work copies, doctor's three `connect.py` lines, and the note line of `gate.sh deploy|push|merge "<why>"`, which is written in the folder you are in. The daily line of `report.py` has no `--in` either: it goes to its folder with `cd`. Four hints also name no folder: setup.py's `--pack NAME --mode stop`, connect.py's `grok --remove`, and the two that tell how to remove a check or retire an older rule (`--remove-check`, `rules.py set ID superseded`). A line with no backup, such as the one that switches a pack off or removes the git hooks, does its work again if you run it again later in the same project.

   If you [tried it](../README.md#try-it-in-two-minutes) in `~/rulestop`, that folder is set up too, with or without the plugin: `cd ~/rulestop` and do this step there.

   `--forget` ends by naming any other folder on this computer that is still switched on. Do this step there too.
5. Run `claude plugin uninstall rulestop@rulestop`, then `claude plugin marketplace remove rulestop` (the marketplace is the address Claude Code installs it from).
6. Those two commands leave a copy of the code behind. Take it away last, when no project needs it:

   ```sh
   rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop
   rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/data/rulestop-rulestop
   ```

   The second folder holds only which projects had the organizer's reminders on.

With no Claude Code plugin, skip steps 5 and 6.

### What is left after these steps

`RULES.md` stays in each project. Claude Code may also keep the name `rulestop@rulestop` in `~/.claude.json`, which does nothing by itself.
Empty folders can stay in a project: `.claude/agents/` and `.claude/rules/`. Delete them if they are empty. In
`~/.claude/settings.json`, Claude Code 2.1.358 was seen to leave an empty `enabledPlugins` and `extraKnownMarketplaces`
and to indent the file anew (Linux, 25 December 2026).

`~/.claude/rulestop/` stays too. It holds what Rulestop remembered: `approved/` (the lists of commands you approved), `copies/`, if you used the office, `office/`, and, where it kept text of yours that was replaced, `kept/`. `--forget` deletes the list of the project you run it in, and no other. The folder `~/.claude/rulestop/locks/` holds lock files while Rulestop runs. With one project set up, `setup.py --forget` removed it (tried 1 January 2027, on a Mac). Take these lines only when every project is forgotten, so that `ls "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop` shows no file ending in `.json` (while one is there, the first three lines delete nothing):

```sh
[ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop -maxdepth 1 -name '*.json' 2>/dev/null)" ] && echo 'Still on in a project: nothing deleted' || rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/approved
[ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop -maxdepth 1 -name '*.json' 2>/dev/null)" ] && echo 'Still on in a project: nothing deleted' || rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/copies
[ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop -maxdepth 1 -name '*.json' 2>/dev/null)" ] && echo 'Still on in a project: nothing deleted' || rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/office
[ ! -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/kept ] || find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop/kept -depth -type d -empty -delete
rmdir "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/rulestop
```

`kept/` is your own text, so no line here deletes a file in it: the line for it removes only empty folders. Read what is left in it and delete what you do not need, then run the last two lines again. `rmdir` refuses if something is still there. If you cloned the code to `~/rulestop`, delete that folder last, unless another project runs its code. If you set `CLAUDE_CONFIG_DIR`, read that folder wherever this page says `~/.claude`; the lines to run work in it by themselves.

Do this yourself. The plugin refuses these when the agent runs them plainly, except removing role files.

If you also set up [the office screen](../office/README.md), these steps do not remove it: see
[its removing steps](../office/README.md#removing-it) and do them too.
