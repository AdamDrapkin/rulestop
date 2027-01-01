# Many agents at once: claims, orders and clearing

For a lead with helpers, or several leads. `scripts/company.py` does three things. It starts no agent, ends none and
spends nothing. Run it from your project folder ([`$R` is set as shown here](turn-off.md#run-a-command-yourself)).

**What was tried:** its tests, on Linux, with stand-ins for the agents. **What was not:** macOS, Windows, a shared or
network disk, and any real agent following the written rules.

## Set up

```sh
python3 "$R/scripts/company.py" init
```

It asks the names of your leads and helpers (you need not name them all: the first `order` for a new name makes its file), after how many hours a claim is called old (4), and whether a lead's work
must be pushed before it clears (yes). `--yes` takes these answers. It writes the folder `company/` and writes over
nothing that is there. Commit that folder: `clear` refuses while it is not committed. Git leaves out the claims,
orders, members and reports.

## One claim for each job

```sh
python3 "$R/scripts/company.py" claim shop-sign --by helper-1
python3 "$R/scripts/company.py" claims
```

Of several who claim a job at the same moment, one gets it; the others end with 1 and take another. A claim never runs
out by itself. `claims` marks an old one, and you give it back in your own terminal, where you are asked first:

```sh
python3 "$R/scripts/company.py" free shop-sign
```

A freed job is offered again from every orders file that has it, also one that was marked done. `order` says "Not added"
for a job name that somebody holds or has done.

All worktrees of one clone share the claims. Separate clones do only when switched on, as below.

## Separate clones of one shared repository

For cloud sessions, or two computers, that push to the same repository:

```sh
python3 "$R/scripts/company.py" share origin
```

It sets `"shared": "origin"` (the remote's name) in `company/company.json`. **Commit and push that file:** a clone
without it claims for itself alone. Records made before are not moved. With `""` in place of the name it is off.

- A claim is the branch `company/claim/JOB`, which only the first push can make. Its proof and its report stand on it.
- Orders, members and may-clear words are files on the branch `company/orders`.
- `report JOB FILE` keeps a report with the claim (also without sharing); `reports` shows them all. `free` deletes the
  claim's branch, and so its proof and report too.
- Nothing is pushed by force, and `main`, your files and your own branches are not touched.
- With the remote out of reach a command ends with 1, says so and takes nothing. It never claims here instead. If the
  connection breaks during a push, it says that it does not know whether it arrived.

**Tried** only with a bare repository on the same disk, up to ten clones. **Not tried:** any hosting service, a real
network, or a session whose proxy lets it push only some branches (there every claim is refused).

## Orders a helper picks up alone

The lead writes; each helper reads its own file, `company/orders/NAME.md`, and no other.

```sh
python3 "$R/scripts/company.py" order helper-1 shop-sign "Repaint the sign. Done: a picture of it."
python3 "$R/scripts/company.py" next helper-1
python3 "$R/scripts/company.py" take helper-1 shop-sign
python3 "$R/scripts/company.py" done helper-1 shop-sign --proof "picture in signs/new.jpg, looked at it"
```

Tell each helper once: "You are helper-1. Run `company.py next helper-1`, do that order, mark it done with its proof,
and look again." Its file says the whole command, so it needs no `$R`. After an update of Rulestop that moves the folder,
an old file holds the old path: run `init` again, which renews `company/PROGRAM.txt` and adds the new path to each
orders file. `next` says so when a file names another copy than the one running. `done` is taken only from who holds the job, with a proof. The script cannot tell whether the proof is
true: the lead looks.

A record is written whole or not at all, so on a full disk the old file stays and the command says it could not. Of
several orders with one job name given at the same moment, one is added. An orders file that stops in the middle of an
order's line has lost its end: that order is not handed out or taken, and the lead gives it again under a new name.
This also holds for a file you write by hand, so end it with a new line.

## A lead clears its window only when told

The rule for the lead is `company/LEAD-WINDOW.md`: give it to each lead. You, or the lead above, say so in words or
with:

```sh
python3 "$R/scripts/company.py" may-clear lead --by senior
```

In your own terminal it asks you to type yes. Without a terminal it is taken only from a worktree marked as `senior`
(`company.py iam senior`, once, in the senior's worktree) and only when `company/members/lead.json` says
`"answers_to": "senior"`. A mark is changed only by a person at a terminal.

The lead writes down where the work stands, commits and pushes, and runs `company.py clear lead`. That refuses while
nobody told it, files are not committed or commits are not pushed.
In a project with no remote, `init` takes "no" for pushing (`pushed_first` in `company/company.json`: set it to `true`
when you add one); files must still be committed. Then it prints the line the lead ends with:

```
READY TO CLEAR
```

The yes is used up by that. With [the relay](leads.md#keep-a-lead-going-while-you-are-away) a full lead is changed over
by its handover instead; the two are not joined.

## What this does not hold

These are files and a rule, not a lock. An agent that sets out to can edit `company/` (a member record too), mark an unmarked
worktree with any name, delete or rewrite a mark in git's folder, or print the last line without the check. A terminal made by a program passes for a person's.

The commands believe the name you type. `take`, `done` and `report` work for anyone who names the holder or the job,
and a report can be written over. An agent in an unmarked worktree or a new clone can run `member` for a lead with no
record, `iam senior` and `may-clear`, and so give the word without editing a file. In shared mode `share ""` turns
sharing off in one clone, which then claims for itself alone.

`clear` looks at the worktree and branch it is run in, not at work elsewhere, and trusts this clone's record of the
remote. A submodule, or a bare repository with worktrees, gives each worktree its own claims unless shared.

An order cut off exactly at the end of a line cannot be told from a whole one. An earlier version could leave such an
order on a full disk; this one does not write it. A change you make in an orders file by hand, at the moment a command
writes the same file, can be lost. Across separate clones, `free` looks at the claim again after your yes, but a `done`
from another computer that arrives in the instant after that look is still removed with the claim.
