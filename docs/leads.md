# Leads: agents that hand out the work

A lead is an agent that plans, hands out jobs and checks what comes back. This page says when you need one, how many,
and how `scripts/relay.py` keeps a lead going when its conversation is full.

A builder is an agent that does one job a lead hands it. A handover is a file of notes on the work, from which a new
conversation can go on.

**What was tried:** the relay was run on Linux with a stand-in program in place of the tool, up to six leads at once.
**What was not:** no real tool, no signed-in account, no real model, no run of hours or days, no Mac and no Windows.
The numbers of leads and builders below are our judgment, not a measurement.

## How many you need

| The work | What to use |
|---|---|
| One thing after another, or it fits in one conversation | One agent. No lead |
| Two or three jobs that can go on side by side | One lead with up to three builders |
| More than three builders | One lead for each three builders, up to six leads |
| More than six leads | One head lead you speak with, and a second that reports to it |

A head lead is a lead whose helpers are other leads.

Begin with one agent. Each lead reads, plans and checks, and that uses your account too. Add one when jobs wait for
each other although they need not.

**Past six leads** you would have to follow too many. One lead speaks with you; the others report to that lead. It can
have a second lead under it that takes over some of them.

## Who does what

| | Does | Does not |
|---|---|---|
| **You** | Say what you want, answer questions, say yes to spending, sending and publishing | Follow each builder |
| **Head lead** | Shares the work out among its leads, reads their handovers, brings you their questions | Write in a lead's handover, or hand out jobs to builders |
| **Lead** | Cuts its part into jobs, gives each a goal, a limit and what done looks like, checks the result, writes its handover | Build what a builder is building, or call something done that it did not look at |
| **Builder** | One job: makes the change, tests it, says what it ran and what it saw | Widen the job, or push, publish or send |

Give each lead a part of the work with its own files. Two leads that change the same file get in each other's way, and
nothing here stops that. An agent file is a file that tells your tool how one kind of helper works. The files
`roles/lead.md` and `roles/builder.md` hold these jobs as agent files: [copy one](skills.md#seven-roles).

**Clearing a lead's window by hand.** A lead does it only when told:
[the rule and its check](company-work.md#a-lead-clears-its-window-only-when-told).

## Keep a lead going while you are away

A long conversation fills up. The lead then writes its handover, and a new conversation goes on from it. The relay does
the changing over, so you need not sit there. Run each command from your project folder
([`$R` is set as shown here](turn-off.md#run-a-command-yourself)).

1. Set Rulestop up in the project, with the Handover pack on `stop`. A pack is a set of checks you switch on, and
   `stop` means the agent itself is held to them. The pack is what tells a lead that its window (the text the model
   can hold at once) is full; without it the lead has to notice by itself. The pack speaks through Rulestop's hooks
   (programs your tool runs at set moments), and this command installs none. [Install Rulestop](install.md) first;
   for another tool, see [other tools](other-tools.md).

   ```sh
   python3 "$R/scripts/setup.py" --pack handover --mode stop
   ```

2. Make a handover for each lead. A name has letters, digits and dashes.

   ```sh
   python3 "$R/scripts/handover.py" new shop-signs
   ```

3. Open `handovers/shop-signs.md`. Under **Asked** write what you want, in your words. Under **Next step** write the
   first step. You can also ask your agent to fill it in, and read it before you go on.

4. Start the relay in your own terminal, and leave that terminal open and the computer awake. For more than one lead,
   write the names one after the other.

   ```sh
   python3 "$R/scripts/relay.py" start shop-signs
   ```

To stop all of it, from another terminal in the same folder:

```sh
python3 "$R/scripts/relay.py" stop
```

To see what each lead is doing:

```sh
python3 "$R/scripts/relay.py" status
```

### The limits

| Option | At the start | What it does |
|---|---|---|
| `--count` | 4 | The most conversations opened for each lead |
| `--hours` | 4 | The longest the whole run may take. A lead still at work then is cut off |
| `--quiet-minutes` | 30 | You are told once when a lead has shown nothing for this long |

**There is no limit on money.** Six leads with four conversations each can open 24 long conversations on your account.
Set a limit in your tool or with its maker, and raise ours only after a short run went well.

### What happens when something goes wrong

| What | What the relay does |
|---|---|
| A conversation ends without a new, whole handover | Tells you, and tries once more |
| Two failures in a row | Stops that lead and tells you |
| A lead shows nothing for the time you set | Tells you once and leaves it running: it may be in a long test |
| Two leads are full at the same moment | Changes each over from its own handover |
| A handover holds another lead's last line, or no next step | Stops that lead and tells you |
| You close the terminal | Ends every lead |
| The relay itself is cut off hard | The leads may go on running. `relay.py stop` ends them (tried on Linux; not made for Windows) |

One lead's trouble does not stop the others. "Tells you" means a line in the terminal. To be told elsewhere, name a
program of your own with `--tell`: it is run with the sentence as its last word.

### Permission questions

The relay never answers one. A lead has no keyboard, so what your tool does with a question nobody can answer is up
to the tool. Allow beforehand, in the tool's own settings, only what you would allow with nobody watching.

A lead must at least be able to write its handover and to run `handover.py`, which checks it. If the tool refuses the
write, the conversation ends without a new handover, and after two such in a row the lead is stopped. Both
conversations still use your account.

The relay also refuses `--continue` and `--resume`: each conversation is a fresh one. It refuses a command line with a switch it knows that says yes ahead of
time, such as `--dangerously-skip-permissions`, `--yolo`, `--allowedTools`, `--permission-mode acceptEdits` or
`--sandbox danger-full-access`. It does not know every tool's switches, and it does not read your tool's settings or
environment, or look inside a script you name.

### Another tool

The start is `claude -p --output-format stream-json --verbose`. Name another with `--tool`; the opening words go where
`{prompt}` stands, or at the end:

```sh
python3 "$R/scripts/relay.py" start shop-signs --tool 'codex exec {prompt}'
```

Neither line was run with the real tool. The makers' pages for such runs are in [other tools](other-tools.md).

## What the relay cannot see

- Whether what a handover says is true. It checks that each part is there, not that it is right.
- Which lead left files that are not committed. With one lead this counts as a failure when the handover does not
  say so; with several it is passed over.
- Whether a lead is working or stuck, only whether something was printed or its handover changed.
- Whether a lead reads another's handover. It is told to leave them alone: an instruction, not a lock. With the
  pack's `give_at_start` on, the start of a conversation can show it the others' next steps, one line each.
- What a lead does after it has written its last line. It has 20 seconds to end by itself, and is then ended with
  everything it started that is still in its group of programs.
- Head leads. The relay knows only leads, six in one project folder. A second folder needs a relay of its own. How a
  head lead and the leads under it work together was thought out here and not tried.

What each conversation printed is in `.rulestop/log/relay-NAME-1.txt` and so on, and stays on your computer. It can
hold whatever the lead read. The next run writes over it.
