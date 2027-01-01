# What Claude can do

Things your Claude can already do, in plain words. Most need nothing from Rulestop. All maker pages here were read on 24 December 2026; apps change quickly, so check the page before you rely on a line. "Tried by us" means we have used it, not that we checked every claim on the maker's page.

"Claude Code" is Anthropic's tool that works in your project, in a terminal, an editor or the Code tab of the desktop app. It needs a paid Claude plan (Pro, Max, Ultra, Team or Enterprise) or an API key.

A terminal is a window where you type commands. An API key is a secret code that lets a program use a paid account. A session is one conversation with Claude, with the work it does. A research preview or a public beta is an early version that may change.

## Sub-agents

- **What it is:** Claude hands a side job to a helper with its own memory, and gets a summary back.
- **When it helps:** a long search or a pile of logs that would fill up your conversation.
- **What it cannot do:** a sub-agent works inside one session only. Each one uses more of your plan.
- **Comes in:** Claude Code.

[Maker's page](https://code.claude.com/docs/en/sub-agents). Tried by us: yes.

## Messages between sessions

- **What it is:** one of your Claude sessions sends a short text to another.
- **When it helps:** two sessions work side by side and one finds something the other needs.
- **What it cannot do:** send your files or the conversation itself, or approve anything for you.
- **Comes in:** Claude Code 2.1.224 or later (2.1.234 on Windows). Reaching another computer needs Remote Control (Claude Code's way to work with a session from another device) and a claude.ai sign-in.

[Maker's page](https://code.claude.com/docs/en/cross-session-messaging). Tried by us: yes.

## Background work and waking up

- **What it is:** a command or a whole session carries on while you do something else, and Claude starts again when there is news.
- **When it helps:** a slow test run, a download, a long job.
- **What it cannot do:** run while the computer is shut down. Each running session uses your plan.
- **Comes in:** Claude Code. The screen that lists background sessions is a research preview.

[Maker's page](https://code.claude.com/docs/en/agent-view). Tried by us: yes.

## Hooks

- **What it is:** your own command that runs by itself at set moments, such as before Claude edits a file. Rulestop is built on these.
- **When it helps:** something must happen every time, not only when Claude remembers.
- **What it cannot do:** undo an action that already happened.
- **Comes in:** Claude Code.

[Maker's page](https://code.claude.com/docs/en/hooks-guide). Tried by us: yes.

## Skills

- **What it is:** written instructions Claude picks up when a job calls for them.
- **When it helps:** you keep pasting the same checklist into the chat.
- **What it cannot do:** force anything. They are advice; a hook is what refuses.
- **Comes in:** Claude Code.

[Maker's page](https://code.claude.com/docs/en/skills). Tried by us: yes.

## Plugins

- **What it is:** a bundle of skills, helpers, hooks and connections, installed as one thing.
- **When it helps:** you want someone's whole setup, or want to share yours.
- **What it cannot do:** be trusted blindly. A plugin can run programs as you, so read it first.
- **Comes in:** Claude Code.

[Maker's page](https://code.claude.com/docs/en/plugins/overview). Tried by us: yes.

## Worktrees

- **What it is:** a second copy of your project's files, on its own branch (a separate line of changes in git, a tool that keeps the history of files).
- **When it helps:** two sessions change the same project and must not overwrite each other.
- **What it cannot do:** work without git, unless you set up your own hooks for another system.
- **Comes in:** Claude Code. It also uses git.

[Maker's page](https://code.claude.com/docs/en/worktrees). Tried by us: yes.

## Scheduled tasks

- **What it is:** Claude runs a request later, or again and again. There are three kinds: inside a session, in the desktop app, and in Anthropic's cloud.
- **When it helps:** checking on something every hour, or a morning summary.
- **What it cannot do:** the first two run only while your computer is on, and a task inside a session stops after 30 days. The cloud kind cannot read the files on your computer and runs at most once an hour.
- **Comes in:** Claude Code. Cloud tasks need a Claude plan and are a research preview.

[Maker's page](https://code.claude.com/docs/en/scheduled-tasks). Tried by us: yes.

## Computer use

- **What it is:** Claude sees your screen and clicks and types in desktop apps.
- **When it helps:** an app with no other way in, such as your own Mac app.
- **What it cannot do:** type into browsers or terminals (browsers are view only; terminals take clicks only). Only one session at a time.
- **You need:** a Pro, Max or Ultra plan (public beta for Team and Enterprise). On a Mac, macOS 14 or later; the desktop app also offers it on Windows.

[Maker's page](https://code.claude.com/docs/en/computer-use). Tried by us: not yet (we have only asked which apps it may use).

## The app's own browser

- **What it is:** a browser pane inside the desktop app, apart from your own browser.
- **When it helps:** building a web page and checking it as you go.
- **What it cannot do:** buy things, make accounts or pass a "prove you are human" test without you. It is missing in remote (SSH: a connection to another computer) sessions.
- **You need:** the Claude desktop app and a paid plan.

[Maker's page](https://code.claude.com/docs/en/desktop). Tried by us: yes.

## Claude in Chrome

- **What it is:** an extension that lets Claude act in your own Chrome or Edge, signed in as you.
- **When it helps:** a job on a site where you already have an account.
- **What it cannot do:** get past a login or a "prove you are human" test; it asks you. It does not work with an API key or under WSL (Linux running inside Windows).
- **You need:** a Pro, Max, Ultra, Team or Enterprise plan and the extension.

[Maker's page](https://code.claude.com/docs/en/chrome). Tried by us: yes.

## Phone simulator

- **What it is:** Claude builds your iPhone app and taps through it in Apple's pretend phone.
- **When it helps:** checking a screen looks and behaves right.
- **What it cannot do:** drive a real iPhone or iPad.
- **You need:** a Mac with macOS 15 or later, Xcode (Apple's app for building apps), the desktop app and a paid plan. Public beta.

[Maker's page](https://code.claude.com/docs/en/desktop-ios-simulator). Tried by us: yes.

## The same things in other tools

Rulestop uses the hooks of these tools; [other-tools.md](other-tools.md) says what was tried in each. We have not tried the rest. "Yes" links to the maker's page. "Not checked" means we did not look far enough to say either way; it does not mean "no".

| | Codex | Grok Build, desktop app (formerly Cursor) | Copilot CLI | Grok Build, terminal |
|---|---|---|---|---|
| Sub-agents | [yes](https://learn.chatgpt.com/docs/agent-configuration/subagents) | [yes](https://docs.grok.com/build/agents-window/subagents) | [yes](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli) | [yes](https://docs.grok.com/build/features/subagents) |
| Messages between agents or sessions | not checked | not checked | not checked | [yes, inside one session](https://docs.grok.com/build/features/agent-messaging) |
| Background work | not checked | [yes, in the cloud](https://docs.grok.com/build/agents-window/help/ai-features/background-agents) | [yes, handed to GitHub's cloud](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/delegate-tasks-to-cca) | [yes](https://docs.grok.com/build/features/background-tasks) |
| Hooks | [yes](https://learn.chatgpt.com/docs/hooks) | [yes](https://docs.grok.com/build/agents-window/hooks) | [yes](https://docs.github.com/en/copilot/concepts/agents/hooks) | [yes](https://docs.grok.com/build/features/hooks) |
| Skills | [yes](https://learn.chatgpt.com/docs/build-skills) | [yes](https://docs.grok.com/build/agents-window/skills) | [yes](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) | [yes](https://docs.grok.com/build/features/skills-plugins-marketplaces) |
| Plugins | [yes](https://learn.chatgpt.com/docs/plugins) | [yes](https://docs.grok.com/build/agents-window/plugins) | [yes](https://docs.github.com/en/copilot/concepts/customizations/plugins) | [yes](https://docs.grok.com/build/features/skills-plugins-marketplaces) |
| Worktrees | [yes](https://learn.chatgpt.com/docs/environments/git-worktrees) | [yes](https://docs.grok.com/build/agents-window/configuration/worktrees) | not checked | [yes](https://docs.grok.com/build/features/worktrees) |
| Scheduled tasks | [yes](https://learn.chatgpt.com/docs/automations) | [yes](https://docs.grok.com/build/agents-window/cloud-agent/automations) | [yes, while the session runs](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/schedule-prompts) | [yes](https://docs.grok.com/build/features/background-tasks) |
| Computer use | [yes, desktop app, some regions](https://learn.chatgpt.com/docs/computer-use) | [yes, on your own cloud worker](https://docs.grok.com/build/agents-window/cloud-agent/self-hosted/computer-use) | [yes](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/computer-use) | not checked |
| Its own browser | [yes, not in the terminal tool](https://learn.chatgpt.com/docs/browser) | [yes](https://docs.grok.com/build/agents-window/agent/tools/browser) | [yes](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/browser-use) | not checked |
| Acting in your Chrome | [yes](https://learn.chatgpt.com/docs/chrome-extension) | not checked | not checked | not checked |
| Phone simulator | [yes, through computer use](https://learn.chatgpt.com/docs/computer-use) | [yes, on a cloud Mac](https://docs.grok.com/build/agents-window/cloud-agent/mobile-development) | not checked | not checked |

The Cursor pages open on docs.grok.com: that is where cursor.com's list of its pages sent us on 24 December 2026.
