# Skills, roles and starting a project

## Start a project

A skill is a set of written instructions your agent follows when a job calls for it. You can also ask for one by name.

To start a project, run `python3 path/to/rulestop/scripts/start.py` (or ask for the start skill): five questions, each may be "decide for me", and it changes no file of yours. When what must never happen is left to it, the Safety pack is set to stop unless you chose otherwise before.

It comes with twelve of Matt Pocock's working skills, his words, under his MIT licence ([THIRD-PARTY.md](../THIRD-PARTY.md)): codebase-design, diagnosing-bugs, domain-modeling, grilling, prototype, research, retro, tdd, to-spec, to-tickets, wayfinder and writing-for-agents. Ours, not his: think-and-plan takes one loose idea and gives back a decision, what was turned down, what would prove it wrong, and tickets. Optional: page-copy, page-copy-review, page-walk-review, launch-checklist.

The ticket habit comes from Matt Pocock's skills: with the Tickets pack (a pack is a set of checks you switch on), work is written down as a small file that says what is wanted, who has it and what will show it is done.

<img src="gifs/start.gif" width="480" alt="A terminal in an empty folder. The start script asks five questions: what, for whom, what must never happen, how you know it works, what it may cost. After the answers it lists the files it made and ends with the first task and the words to type.">

<sub>Real output, replayed. The plant stall is made up. Shortened: the answers are shown as one message, most of the output and the waits are cut.</sub>

## The skills

In Claude Code, installed as a plugin, you type a skill as a command. Seven of them set up and look after the checks:

| Skill | What it does |
|---|---|
| `/rulestop:setup-rules` | Sets up the rules. |
| `/rulestop:add-check` | Writes a rule of yours and its check, from what you say. |
| `/rulestop:read-log` | Tells you what was stopped. |
| `/rulestop:look-back` | Asks first, then reads this project's past sessions on your computer for what you corrected or what was refused more than once. |
| `/rulestop:organize` | Puts your Claude setup in order. |
| `/rulestop:budget` | Shows what this project used, and asks for a job's limit. |
| `/rulestop:handover` | Writes the file the next session starts from. |

Five more of ours: `/rulestop:locks` says which of your written rules a check holds and offers checks for the rest, `/rulestop:lead` makes this session the one that plans and hands out jobs, `/rulestop:search-first` looks a fact up and names the source before answering, `/rulestop:slips` logs a mistake and turns it into a check, and `/rulestop:would-it-stop` says whether a command would be refused, without running it.

## Put your setup in order

`/rulestop:organize` reads your `CLAUDE.md`, rules, agents, skills, hooks and notes. A hook is a command your tool runs by itself at a set moment. It says what is there, what is said twice, what may clash and what is too long. A clash is found by matching words: always or never, yes or no, short or long (also brief, concise, detailed, verbose) and two numbers. Two rules that clash in other words than these are not seen. Then it shows a before and after.

You can also just ask. Plain words such as "which of these rules still count?" or "my CLAUDE.md has grown too long" should open it. Tried in short Haiku sessions in a made-up folder, after its description was rewritten. Six sentences the description was written for, two tries each: it opened 11 of 12 times. Four other sentences, two tries each: 6 of 8. "I can't tell anymore which of my notes to you are current" opened it neither time. Six requests that are not about the setup, one try each: it opened for none. Before the rewrite it opened for 2 of the first six, one try each. These are small numbers from one model in one folder; say `/rulestop:organize` when you want to be sure.

**If your setup already works, you may not need it.** It did not clearly help in our tries: an earlier version made one project of about 40 files a little harder to read. In the last tries with a model, made before the latest repair, on three made-up projects, none got harder to read, nothing of the person's was lost or doubled, and undo gave every byte back. Read the plan before you say yes. It can name a file you do not have.

Claude is told to change nothing until you say yes. That is an instruction, not a lock: Claude Code's own permission question is your stop. Files it changes are copied first, and one command restores them: `python3 "$R/scripts/organize.py" undo`, [from your project folder](turn-off.md#run-a-command-yourself). Matching what is said twice is done by words, so it misses things said differently. Its screens hide passwords and tokens. That works by patterns and misses some, so look before you paste its output anywhere. It can also remind you at the start and end of a session. A plain yes to its question switches these reminders on; answer "yes, without reminders" to leave them off.

## Seven roles

Agent files in general words: lead, builder, checker, researcher, writer, money keeper and auditor. List them with `python3 "$R/scripts/setup.py" --roles` and copy one with `--role lead` (or `--role all`), [from your project folder](turn-off.md#run-a-command-yourself). A file you already have is not overwritten. What a role says it may not do is an instruction to the agent. Only its list of tools and the checks above are enforced.

## Other people's skills, not vouched for

[A separate list](../RECOMMENDED.md) of other people's work. We have never used 11 of its 27 items and vouch for none. Nothing on it is installed for you.
