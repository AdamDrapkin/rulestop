# Rulestop and ordinary chat apps

Nothing on this page was tried: no account was made and nothing was signed in to.
An ordinary chat runs nothing of ours before it acts, so Rulestop can stop no command, delete, merge, push or answer there.
Only the written way of working travels, and the app may or may not follow it.
One case is only on paper: Claude's own pages say plugin hooks load in some chats (see the table). Not tried.

Rulestop is a set of checks for AI tools that write code and run commands. The written way of working is four habits you ask the app to keep: plan first, ask before what cannot be undone, say what was not checked, and write a handover you can save.

In the table, a "skill folder" is a folder of instructions you upload, "standing instructions" are instructions the app keeps from one chat to the next, and "hooks" are small programs the app runs before it acts.

## The apps

`works` means it can stop actions. `only advises` means the written way of working can be given to the app, and nothing is stopped. `cannot` means not even that.

| App | Verdict | Tried | What the maker's page says | Source (opened 2026-12-25) |
|---|---|---|---|---|
| Claude chat | only advises | not tried | Skill folder: yes, [uploaded as a ZIP, with code execution on](https://support.claude.com/en/articles/12512180-use-skills-in-claude). Standing instructions: yes, [for all chats or for one project](https://support.claude.com/en/articles/10185728-understanding-claude-s-personalization-features). Hooks: [ignored in chat, except in a conversation with the "unified Claude experience"](https://claude.com/docs/plugins/platform-support), where they load. Rulestop was not tried there. | [skills](https://support.claude.com/en/articles/12512180-use-skills-in-claude), [instructions](https://support.claude.com/en/articles/10185728-understanding-claude-s-personalization-features), [plugin support](https://claude.com/docs/plugins/platform-support), [unified experience](https://support.claude.com/en/articles/16761823-claude-cowork-and-chat-are-one-claude) (opened 2026-12-25) |
| Claude Cowork | only advises | not tried | Skill folder: yes, [skills load in Cowork](https://claude.com/docs/plugins/platform-support), and [you can upload your own plugin](https://support.claude.com/en/articles/13837440-use-plugins-in-claude). Standing instructions: [with the new Claude experience, Cowork's global instructions are part of "Instructions for Claude"](https://support.claude.com/en/articles/10185728-understanding-claude-s-personalization-features); otherwise not known. Hooks: yes, [plugin hooks run in Cowork](https://support.claude.com/en/articles/13837440-use-plugins-in-claude). That means a check might be able to stop an action there, but Rulestop was not tried in Cowork, so we do not say it works. | [plugins](https://support.claude.com/en/articles/13837440-use-plugins-in-claude), [plugin support](https://claude.com/docs/plugins/platform-support), [instructions](https://support.claude.com/en/articles/10185728-understanding-claude-s-personalization-features) (opened 2026-12-25) |
| ChatGPT | only advises | not tried | Skill folder: not known. Standing instructions: not known. Hooks: not known. The verdict rests only on this being a chat you can paste text into. | none: the maker's help page did not open |
| Gemini | only advises | not tried | Skill folder: not known. Standing instructions: not known. Hooks: not known. The verdict rests only on this being a chat you can paste text into. | none: the maker's help page did not open |
| Grok | only advises | not tried | Skill folder: not known. Standing instructions: not known. Hooks: not known. The verdict rests only on this being a chat you can paste text into. | none: the maker's page did not open |

## Use it

- An app that takes skills: upload [the skill folder](chat/way-of-working/SKILL.md). It is advice to the app, not a check.
- Any other chat, or if you are not sure: copy [the page to paste](chat/paste.md) as the first message of a chat. If your app has a place for instructions it keeps between chats, you can put it there.
