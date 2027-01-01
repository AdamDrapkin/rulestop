# Changelog

## 0.2.0, 2027-01-01

Early pre-alpha: it will change a lot, it misses things, and it is for trying out.

Rulestop looks at what your AI coding agent is about to do, before it runs, and refuses or notes it by your rules.

### The core

- Your rules are kept in `RULES.md`. Say what must never happen; where a check can hold it, your agent writes one.
- In a project that is set up, a merge, push or deploy that the checks can read waits for a logged reason.
- The agent is refused plain attempts to edit or remove its own checks and their settings.
- Stops and notes go to a log on your computer. The doctor says what is installed and whether the checks answer.

### Packs, each off until you switch it on

- [Safety](packs/safety/README.md): force pushes, deletes outside the project, wiped work, keys and passwords.
- [Honest reports](packs/honest-reports/README.md): a reply that claims what the session does not show.
- [Money](packs/money/README.md): a helper or paid action with no approved limit, or past it.
- [Outreach](packs/outreach/README.md): looks over a message before a connected send tool sends it.
- [Web pages](packs/web-pages/README.md): looks over the pages of a site your agent builds.
- [Handover](packs/handover/README.md): a full window, or a handover with a part missing.
- [Door keeper](packs/door/README.md): runs a command you set when a new question waits for you.
- [Tickets](packs/tickets/README.md): work with no ticket, or a ticket closed without proof.
- [Slips](packs/slips/README.md): a logged mistake with no test for it yet.
- [Disk care](packs/disk-care/README.md): little free space; removes old work copies on your go.
- [Read first](packs/read-first/README.md): a change made before the file you named for it was opened.
- [Night watch](packs/night-watch/README.md): a watch you start that says when work stands still.

### The office

- A page on your computer that shows your agents and their work. You start it; it needs Node. See [its page](office/README.md).
- Off until you switch each on: writing to your Claude, phone access, alerts while the page is closed, the week's limit.

### Tools, and how far each is tried

- Claude Code: tried most, in real sessions on a Mac.
- Codex, Grok Build in the terminal, Copilot CLI, Antigravity: short live runs.
- Cursor's old command line: tried live, once. Grok Build's desktop app: not tried.
- OpenClaw, Hermes Agent, OpenCode: tried partly.
- Any tool that uses git: git checks a push, merge and commit. VS Code with Copilot: not supported.
- [What was tried in each](README.md#other-tools). Python 3, Bash and git are needed.

### Off until you say yes

- Every pack, git hooks, and being asked before each merge, push or deploy.
- Tests before a merge, which start when you give a test command.

### What it does not catch

- Read the [Limitations on the README](README.md#limitations) before you rely on it.
