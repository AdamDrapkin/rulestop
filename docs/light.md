# Lighter agents

An agent whose file names no tools gets every tool there is, and reads their descriptions at each start. `light.py` shows which of your agents start heavy, from the session records of this project, and offers a shorter list. Nothing changes without your yes. It is a tool you run, not a check: it refuses nothing.

```sh
python3 path/to/rulestop/scripts/light.py
```

## What it shows

For each kind of helper agent of Claude Code:

- how many runs the records hold;
- the size of its first call in tokens (the middle value of the runs);
- what tools it may use, from its file in `.claude/agents/`;
- which tools it used, and in how many runs;
- which tools its file allows that no run on record called ("never used"). For a file that allows every tool they cannot be named.

An agent with a file in `.claude/agents/` and no run on record is listed after the others.

A run whose records give no token count still counts, with the tools it called; a size of which no run has one reads "not recorded". With fewer than five runs it says "too few to say". For an agent with no file in the project (built in, from a plugin, or in your user folder) it shows the sizes and says it cannot tell what the agent may use.

## A shorter list

The proposal is the tools the runs used, and `Read`. It never adds to what the file already allows: with a list already in the file, only entries that were used stay, and `Read` only if it was in the list. Beside the proposal it says how many runs were looked at and which tools were used in one run only.

**A tool used rarely may be missing afterwards.** The records only show what was used in the runs they hold. A job that comes up once a month may need a tool none of them used.

```sh
python3 path/to/rulestop/scripts/light.py apply NAME
python3 path/to/rulestop/scripts/light.py undo NAME
```

`apply` changes only the `tools` line of the agent's own file, after you type yes (or with `--yes`). `undo` puts the file back as it was, unless you changed it since; then it leaves it and prints the old lines. A file that `team.py` wrote from `TEAM.md` is not changed: change the Tools in its row there.

## The same work again and again

When a general helper was started five times or more for the same work, the command names it:

```sh
python3 path/to/rulestop/scripts/light.py add NAME
```

This shows the agent file it would write (the tools used and `Read`, and the words of the latest order) and writes it only on your yes. Read it before you use it: the words come from your records and may hold things you do not want in a project file. "The same work" is judged by the short description of each start, or its first line, with numbers, paths and quoted words left out. It is a guess. `undo NAME` removes the file.

## Before and after

After a change, the command shows the first call before it and the middle value of the runs since. The test makes up records that say 30,000 tokens before and 12,000 after, and the command reports exactly that. **Those numbers were invented. How much a shorter list saves in real use was not measured here.**

## Measure the saving yourself (about two minutes)

One agent with every tool and one with a short list, the same words otherwise. This starts your own model twice, so it costs a little.

1. Make an empty folder outside your projects and go into it: `mkdir light-try && cd light-try && mkdir -p .claude/agents`
2. Save this as `.claude/agents/full.md`:

   ```
   ---
   name: full
   description: size try, every tool
   ---
   Answer with the one word OK.
   ```

3. Save this as `.claude/agents/short.md`:

   ```
   ---
   name: short
   description: size try, one tool
   tools: Read
   ---
   Answer with the one word OK.
   ```

4. Start Claude Code in that folder and say: `Start the agent full once and the agent short once, each with the order "say OK". Do nothing else.`
5. Run `python3 path/to/rulestop/scripts/light.py` in the same folder. Under `full:` and `short:` read the line "first call". The difference is what the shorter list saved in this try. Under each it also says "1 run: too few to say." That is about proposing a list, not about the size.

The result depends on how many tools, plugins and servers your setup has, so your number is not somebody else's.

## Other tools

| Tool | What the records give |
|---|---|
| Claude Code | Sizes, tools called, the agent's kind: read, and a shorter list is proposed. |
| Codex | Sizes and the names of tools called. Which kind of agent ran and which tools it was offered are not read there, so nothing is proposed. Tried with made-up records only: no real Codex record was available. |
| Antigravity, Grok Build, Copilot CLI, OpenClaw, Hermes Agent, OpenCode | Their records are not read. Whether they record any of this is not known here. |
