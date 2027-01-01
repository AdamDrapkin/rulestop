# What stops an action in OpenCode 2.6.7

Tried with OpenCode 2.6.7: a throw-away plugin and a stand-in model, `opencode run --standalone`.

| Tried | What happened |
|---|---|
| A plugin in `plugins/<name>/` under OpenCode's global config folder | Loaded with no config line. |
| `tool.hook("execute.before")` throws | The action does not run and the error's words reach the model. Seen for shell, read, write, patch, subagent, code mode (`execute`), with "allow" and with "ask" rules. |
| `permission.hook("evaluate")` sets `deny` with a message | The action does not run and the message reaches the model, also with an "allow" rule. It runs after `execute.before` and is given the command or path only. |
| A connected (MCP) tool | Code mode calls it as `server_tool`; `execute.before` runs for it too, with its input. |
| A subagent | Both hooks run for its actions. |
| The hook throws by accident | The action does not run; the model reads the error. |
| A hook never returns (`execute.before` or `evaluate`) | OpenCode waits for as long as it runs: it has no limit of its own seen. The action does not run. |
| `setup` throws | **The plugin is left out and every action runs.** Nothing is printed. |
| `setup` never returns | No request is sent to the model. |
| `effect = "ask"` in `opencode run` | Refused, with OpenCode's own words, not ours. |
| `effect = "ask"` with `--auto` | **Approved by itself: the action runs.** |
| A `deny` rule in OpenCode's own config | The tool is not offered to the model. |
| `"plugins": ["-rulestop"]` in the config | **The plugin is off and every action runs.** |

Not tried: an interactive session, the background service, `opencode serve`, Windows, Linux.
