# A team of agents: who does what

## Start here: one command

A team is several chats of your AI coding tool, each with one job: some build, one leads them and one checks their
work. To set it up, open a terminal in your project folder and run these two lines:

```sh
R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
python3 "$R/scripts/company.py" team
```

The first line finds Rulestop where Claude Code put it (Mac, Linux, or Git Bash on Windows). If you cloned Rulestop
instead, write `R=` and the folder, for example `R=~/rulestop`.

It asks a few questions. Press Enter to take the answer in brackets: two builders, one who leads, one who checks. The
question about the model is which AI your chats should use, and the one about asking is what they may do before they
need your yes; the answers in brackets are fine for most. For
"Your name", type your name; that records that you agree to the model and to what they may do without asking. Then it
shows what it will write, and writes only when you type `yes`. It adds a folder called `company` to your project and,
if your folder keeps its history with git, saves the team's three settings files there (the members' own records stay
on your computer and are not saved in git). It writes over nothing of yours.

It checks the team itself and ends with `Nothing is missing`; you do not need to run anything else. Then do one thing for each member: open a new chat of your tool in this folder and
paste in the message printed for that member, whole and unchanged. The message is written for the AI, so you need not
follow it; a word in capitals such as `JOB` is filled in by the AI. A new member has no work yet. Talk to the one who
leads and say what you want done.

If your agent does this for you, it can run it in one line. It cannot agree in your name, so run `team` yourself once
afterwards:

```sh
python3 "$R/scripts/company.py" team --yes --builders 2 --lead lead --checker checker
```

The rest of this page explains how a team works, and shows a larger one than yours. You can read it later.

This page is for one person who runs many agents. Each agent is one session with one job to do. The rules below are
written rules. Nothing forces an agent to keep them.

Nothing here was tried with a real model.

## Who leads whom

You talk to one head lead. The head lead leads the seniors. Each senior leads its own helpers.

```text
                                    you
                                     |
                                 head lead
                    +----------------+----------------+
                    |                                 |
                senior-1                          senior-2
          +-------+-------+-------+         +-------+-------+-------+
          |       |       |       |         |       |       |       |
         h-1     h-2     h-3     h-4       h-5     h-6     h-7     h-8
```

A senior never builds. It gives out work, reads what comes back and joins it.

## How a job goes down

1. **Goal.** You tell the head lead what you want. The head lead gives each senior a part.
2. **Claim.** A job is claimed by name. Only one can hold it, so two do not do the same work.
3. **Order.** The senior writes the job into the helper's own orders file, with what done looks like.
4. **Start.** The helper reads its file, takes the job and works. It reads no other helper's file.

## How a report goes up

1. The helper reports to its senior: what it did, what it ran and what it saw.
2. The senior reads the work and tests it. Then the senior joins it, or sends it back and says why.
3. The senior reports to the head lead.
4. The head lead reads only the seniors' reports, not the helpers'.
5. You hear one voice: the head lead.

## How each one is cleared

A long session fills up. Clearing it empties what it remembers, so it writes first.

1. It writes where it stands and what comes next.
2. It says it is ready.
3. The one above gives the word.
4. It is cleared and goes on from its file.

No one gives itself the word. For the head lead, the word is yours.

## Set it up

The one command [at the top](#start-here-one-command) does this. The program starts no agent, ends none and spends
nothing.

To add one more member later, or to set a team up step by step (seniors with their own helpers), use `member`. First
`init` makes the `company/` folder; commit it (a member cannot clear while it is not committed), then add one member at
a time, the head lead first:

```sh
python3 "$R/scripts/company.py" init
git add company && git commit -m "company"
python3 "$R/scripts/company.py" member
python3 "$R/scripts/company.py" check
```

For members on separate computers or clones, run `share` before the first `member` or `team` ([below](#separate-computers)).

`member` asks for a name, whom it answers to, its model, what it may do without asking and where its orders are. It
prints the first message for that member. It starts no session and changes no permission. Open a session yourself and
paste the message in. With a tool other than Claude Code, the message is pasted in too.

`member` also asks who confirms the model and the permission. Type your name; left empty, `check` says "confirmed by
nobody". So does a member added in one line with `--model` and `--may`; to confirm it, run `member` again for that name.
`check` also says "nothing is claimed" for a helper until it has taken its first job, so expect that at the start.

Give out a job and follow it:

```sh
python3 "$R/scripts/company.py" order h-1 shop-sign "Repaint the sign. Done: a picture of it."
python3 "$R/scripts/company.py" next h-1
python3 "$R/scripts/company.py" take h-1 shop-sign
python3 "$R/scripts/company.py" done h-1 shop-sign --proof "picture in signs/new.jpg, looked at it"
```

A job's report is one text file, kept with the job once it is taken. Write the file outside the project folder (or
commit it), or `clear` will ask you to commit it first. `reports` shows every report, the helpers' too:

```sh
python3 "$R/scripts/company.py" report shop-sign report.md
python3 "$R/scripts/company.py" reports
```

A senior takes its own part the same way (`order`, `take`, `done`, `report`), so that the head lead can read it.

Clear a member once it says it is ready. You give the word in your own terminal, where you are asked to type yes. A
senior gives it from its own worktree, after `company.py iam senior-1` there, and only to a member whose record says it
answers to senior-1. Members that share one folder share its mark, so a lead whose word counts needs its own worktree
or clone. For the head lead, run `may-clear lead --by person` in your terminal. The member then takes its last step:

```sh
python3 "$R/scripts/company.py" may-clear h-1 --by senior-1
python3 "$R/scripts/company.py" clear h-1
```

`clear` refuses while files are not committed. In a project with a remote it also wants the branch pushed, to an
upstream that it has (`pushed_first` in `company/company.json`).

These are written rules, not locks. An agent that sets out to can edit the files or mark itself as someone else.

### Separate computers

Worktrees of one clone share claims. Separate computers do not, until you run this:

```sh
python3 "$R/scripts/company.py" share origin
git add company && git commit -m "company is shared" && git push
```

Do this before the first `team` or `member` and the first `order`: what was recorded before is not moved. Each member then works
in its own clone, made after that push (or pulls it). A senior runs `company.py iam senior-1` once in its clone. A
message from `member` names the program by its path on the computer where it was made; on another computer, use the path
there.

A claim then becomes a branch that only the first push can create. With no network, nothing is taken.

More on claims, orders and clearing: [company-work.md](company-work.md).
