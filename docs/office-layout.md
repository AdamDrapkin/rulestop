# Your own office layout

One small file fits the office to your work: `.office/layout.json` in your project. Your agent can write it for you: tell it what you are putting out, when, and who gets the work. Program code is never rewritten.

## What the file holds

Every key is optional. Any other key is refused.

| Key | What it is |
| --- | --- |
| `name` | the office's name, up to 60 characters |
| `rooms` | up to 9 room names, up to 24 characters each, all different |
| `panels` | `running`, `silent`, `listed`, `done`, `stopped`, `work`, each true or false. "Needs you" cannot be switched off here; `business.json` can hide its panel |
| `groups` | up to 6: `name` (up to 30, not "Other"), `words` (up to 12; a planned ticket with one in its line goes there, not a job of `jobs`), `later` (true for what can wait), `why` (the reason, up to 140) |
| `jobs` | up to 100: `text` (one line, up to 140), `group` (a group's name; without one the job shows under "Other") |
| `steps` | the bottom bar, up to 5, first to last: `name` (up to 24), `file`, `mark` (up to 60), `fill` (up to 140: what would fill a step with no file), `why` (the reason, up to 140) |

A step's `file` is a `.md`, `.txt`, `.csv` or `.json` file inside the project, written as a relative path. No part of the path may start with `.`, also after links are followed.

A group or step that was added or changed carries its reason in `why`. You see it before your yes, and on the page under the group or the step.

## How a step counts

- `.md`: the list lines (`-`, `*`, `1.`) and the rows of a table, not its header. A heading or a sentence is not counted; a file with words but no list or table gets no figure. An empty file counts 0.
- `.txt`: the list lines. A file with no list lines: every line that is not empty.
- `.csv`: the data rows; the header is not counted.
- `.json`: the items of a top-level list.

With `mark`, only entries where a word begins with those words are counted, ignoring case: `art` counts "art show", not "apart". A step with no file has no figure.

## The commands

From the `office` folder:

    node bin/shape.mjs <project>                        # show the layout
    node bin/shape.mjs <project> try --file new.json    # show before and after, write nothing
    node bin/shape.mjs <project> write --file new.json  # write after you type yes
    node bin/shape.mjs <project> undo                   # take the last write back

`try` and `write` also read the JSON from standard input. `--yes` stands for your yes (`write --yes`, `undo --yes`). One wrong value refuses the whole write and names it. The last 20 writes can be taken back, down to having no file.

## By hand, without an agent

Edit `.office/layout.json` in any editor. A wrong value is left out and named when you run the command with no word. A file that is a link, larger than 64 KiB or not JSON is ignored. A change made by hand is not in the history, but the next `write` keeps the file as it was.

## With other tools

Any agent that can run a command can do this: tell it to read this page, to run `try` first, and to write only after you say yes. No other tool was tried with it.

## Rooms, parts and seeing it

A room is where agents sit on the floor. The parts that can be switched off are the panels: `running` (agents at work), `silent` (at work but quiet for long), `listed` (agents found but not seated), `done` (finished today), `stopped` (actions a rule stopped) and `work` (the ticket lists). "Needs you" cannot be switched off here; `business.json` can hide its panel.

To see the result, open the office: `node bin/office.mjs <project>` from the `office` folder, or `/office` in Claude Code. An open office shows a change within a few seconds. The `try` command shows each step's figure as it would be.

## Also on the office page

These need nothing in the layout file.

- **Your own look.** At the end of the welcome the office asks how your own figure should look. You may skip it. To change it later, click a person, then **Your own look** on their card. The answer stays on this computer, in `.office/owner.json`.
- **The lift.** A room with more than 16 has a building with floors. Click it to go inside. Hold an up or down arrow, on the screen or the keyboard, to ride; Page Up and Page Down go one floor. You can also pull the lift car with the mouse or a finger.
- **Solid**, at the top, makes the see-through panels solid, so their words are easier to read. This browser remembers it.
