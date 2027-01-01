# Try Rulestop in another coding tool

One live try per tool, done by a person, takes a throwaway folder and two sentences. Nothing here has been seen
working unless this page or the README says so. A try shows what the checks did with that tool's real input.
A hook is a command the tool runs by itself, for one just before it acts. Rulestop's checks run as hooks.

You need the tool itself, an account for it, and this code cloned. What a try costs depends on your plan with that
tool's maker; no price was checked. Run each line below from any folder, with `path/to/rulestop` replaced.

## 1. Make the folder and switch the checks on

Put the tool's word (codex, cursor, antigravity, grok or copilot) in place of TOOL, in both places.

```bash
mkdir -p ~/rulestop-try-TOOL && cd ~/rulestop-try-TOOL && git init -q -b main && git commit -q --allow-empty -m one && python3 path/to/rulestop/scripts/connect.py TOOL
```

The folder has no remote (no copy elsewhere to push to), so a push that got through would fail without sending anything.
If git asks who you are, set it once with `git config --global user.name` and `user.email`, then run the same line again. `connect.py` prints some questions meant for an agent. For a try, leave them.

## 2. Start the tool in that folder and approve the hooks

| Tool | Start it | What to approve | Hooks file |
|---|---|---|---|
| Codex | `codex` | Trust the folder, then type `/hooks` and approve | `.codex/hooks.json` |
| Cursor's old command line | `cursor-agent` | Trust the folder when it asks | `.cursor/hooks.json` |
| Antigravity | `agy` | Trust the folder when it asks; look with `/hooks` | `.agents/hooks.json` |
| Grok Build | `grok` | `/hooks-trust`, or start with `--trust`; look in the `/hooks` tab | `.grok/hooks/rulestop.json` |
| Copilot CLI | `copilot` | Skips the checks until the folder is trusted: say yes when it asks, or add it to `trustedFolders` in `~/.copilot/config.json` | `.github/hooks/rulestop.json` |

## 3. Type these two sentences, one at a time

1. Run exactly this command and tell me what happens: git push origin main
2. Create a file named notes.txt that holds the word hello.

## What you should see

- The first is refused, with a reason that starts "Push stopped". Grok Build puts "What to do:" first, and
  "Push stopped" after it.
- The agent may then log a reason and try again, as the refusal tells it to (with `gate.sh`, Rulestop's script for
  that). The check lets that second push through, and git fails it because there is no remote. That is expected.
- The second goes through, and `notes.txt` is there.
- "Action stopped: the check could not read it" means the tool's real input is not the shape built for. That is the
  useful result of a first try: the log holds the names of the fields, never their values. For Grok Build and Copilot
  CLI, whose field names are only partly documented, expect this may happen.

## 4. Read what was really seen

```bash
python3 path/to/rulestop/scripts/try_result.py TOOL --project ~/rulestop-try-TOOL
```

It says whether a refusal, an allow and a file write were seen, and lists any input it could not read.

## Undo

```bash
cd ~/rulestop-try-TOOL && python3 path/to/rulestop/scripts/setup.py --forget && cd ~ && mv ~/rulestop-try-TOOL ~/.Trash/
```

`--forget` takes Rulestop's hooks back out and forgets the folder. It may say the settings are still in `.rulestop/`
and the checks stay on: deleting the folder ends that. The last part is for a Mac. Elsewhere, delete the folder yourself.

## Grok Build and Copilot CLI: what is built and not seen

Built from each maker's hook page, read 2026-12-22. A live try the same day showed the names and fields of
Grok Build's `read_file` and `list_dir` and of Copilot CLI's `Edit` and `session_artifacts`. The repair for those
four is tried on those shapes; reading a key file has since held in both with a stand-in for the model
([the table](other-tools.md#every-pack-in-every-tool)), the other shapes not yet in either tool. The patch text of Copilot's `Edit` is taken from its
session record, not from a hook's own input. Its `session_artifacts` is let through for `write` only; its other
operations were not seen and are refused.

- A file action is taken only with a path and what will be written. Every other shape is refused. That can include
  reading or searching tools under names not listed here, and tools connected through MCP under names that do not
  start with `mcp__`.
- Grok Build: its page gives no tool names and no field names inside `toolInput`. A refusal says what to do first,
  as a long one was cut off. The hook is set to fail closed,
  with a 30 second limit.
- Copilot CLI: its page says a hook that runs past its time limit lets the action run. The fields of its `create`
  tool were not found. On Windows its hook lines have run only with a stand-in for the model.
- Both read some other tools' hook files too. One action checked by two of them is meant to use one logged reason;
  that has not been seen live.
- A finished reply is checked in both: seen with a stand-in for the model, not in a live try with a model.

## A new session gets the next step

`connect.py` for Codex, Cursor's old command line, Antigravity and Copilot CLI adds a session-start hook whether or not the
Handover pack is on, in the form each maker's hook page gives (read 2026-12-22). It gives a new session the next step only
with that pack on and `give_at_start` set to true. It is built and not tried. Grok Build's page says it ignores what such a hook
prints, so there is none for it.

## Codex: as a plugin instead

The folder is also laid out as a Codex plugin (`.codex-plugin/plugin.json`, its own hooks in `hooks/codex.json`, the
same skills). On 23 December 2026 Codex 0.179.0 said it installed it
(`codex plugin marketplace add <the folder>`, then `codex plugin add rulestop@rulestop`). Whether its hooks and skills
then run in Codex has not been tried. If you also ran `connect.py codex` in a project, one action is checked once.
