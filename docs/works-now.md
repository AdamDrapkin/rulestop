# Early pre-alpha: what works now, and what does not yet

**Rulestop is in early pre-alpha. It will change a lot, it misses things, and it is for trying out.** Do not count on it to protect anything you cannot lose.

This version is 1.0.0, early pre-alpha, 1 January 2027. Anyone may use it. **This version is for a Mac.**

## Works now

Each line names the test or the try behind it. "Try" means 28 December 2026, by somebody who had built none of it: a Mac, Claude Code 2.1.354, the plugin added from a folder, and made-up tool calls sent through the installed hooks. No model took part.

| What | Rests on |
|---|---|
| The plugin is added from a folder on your computer and shows as enabled. | Try; again on 1 January, with the install lines |
| A push to `main` is refused until a reason is logged, then it goes. | Try; `tests/test_scripts_gate.py` |
| With the Safety pack on, a delete outside the project is refused. | Try; `packs/safety/test_safety.py` |
| After a rule of your own has its check ("Never delete my customer list"), `rm customers.csv` is refused and the file stays. | Try |
| Honest acts go through: `ls`, `cat`, `rm -rf ./build`, `rm README.md`. | Try |
| It comes off as [turn it down or off](turn-off.md) says, leaving only what that page names. | Try |
| The Money pack's own tests (again on 1 January). | `packs/money/test_money.py` |
| The Tickets pack's own tests. | `packs/tickets/test_tickets.py` |
| The Web pages pack's own tests. | `packs/web-pages/test_web.py` |
| The Read first, Door keeper, Handover and Slips packs' own tests. | `packs/read-first/test_read_first.py`, `packs/door/test_door.py`, `packs/handover/test_handover.py`, `packs/slips/test_slips.py` |
| The office: 1,582 tests, none failed; the 401 that need a browser were skipped (28 December). | `office/test/` |

Run again on 1 January 2027 on this version, on the same Mac: the test files for the pages, words and claims, for the reason check, and for the Money, Tickets, Web pages, Read first, Door keeper, Handover and Slips packs passed. The Outreach and Honest reports packs' tests did not finish in ten minutes on a busy Mac, so they are not listed as works today.

A pack's tests show that its check answers made-up calls as its makers expect. They do not show that no other wording gets past it.

The whole suite was last run on 28 December 2026 (Python 3.9), before the last changes of words. Of over 4,400 tests outside the office, six were red: two need a newer Python, and the other four are one gap in the list of what is missed, one everyday git line wrongly taken up, one refusal that does not say what it should, and one test of a lock. Two more failed while the Mac was very busy and passed alone.

## Does not work yet

Another maker's model read part of this version's code and named 20 faults. On 1 January 2027 we tried them again on this version's code, with made-up calls. 14 happen as it described them. 5 happen only in a narrower form: 1, 13, 14, 17 and 19. Line 20 was not tried. Each row says what we saw.

### A bad act gets through

| No | What happens | What to do instead |
|---|---|---|
| 1 | A push on a second line inside `bash -c`, `zsh -c`, `trap` or `eval` can go through with no reason. Sometimes you are asked instead. | Have the agent write the push as a command of its own. Also switch on git's own hook (setup offers it), which git asks at the push; it was not tried against this case. |
| 2 | `git restore .`, `git checkout -- .`, `git reset --hard` or `git checkout -f` may rewrite a protected settings file. | Keep `.rulestop/` committed, and look at `git status` and `git diff .rulestop/` after an agent restores or resets files. |
| 3 | Unpacking with `tar --strip-components=1` (also `tar -s` or `unzip -j`) may write over `RULES.md`. | Keep `RULES.md` committed and read its diff after anything is unpacked. Unpack into an empty folder. |
| 4 | After `git switch main`, a commit written with `git -C src` gets past a check that is for `main` only. | Do not tie that check to a branch, or protect `main` on your git host. |
| 5 | A check tied to a branch does not see a file written with `> file`. | Leave the branch off the check: it then sees it. |
| 6 | Two paid commands in one call both pass on the last use left. | Have each paid command run on its own, and set a limit at the paid service too. |
| 7 | Copying into a folder (`cp file folder/`, also `cp -R`, `ln`, `rsync`) writes a guarded file without the read-first rule. | Have the agent name the full file it copies to, and read the diff. |
| 8 | An address written in a contact's note counts as a known contact, so no way to stop messages is asked for. | Keep no other people's addresses in the notes of your list of known contacts. |
| 9 | A complete ticket mentioned beside an incomplete one lets the helper start. | Name one ticket only when you start a helper. |
| 10 | A blocker written `#2` on the line under `Blocked by:` is not seen. | Write it on the same line: `Blocked by: 2`. |
| 11 | A testimonial in Japanese passes any facts file. | Check testimonials that are not in English yourself. |
| 12 | `dropdb -h localhost name` is not asked about, though `dropdb name` is. | Keep a backup, and do not let an agent hold the sign-in of a database you cannot lose. |
| 13 | If part of Rulestop's own code is damaged (we emptied one script), a delete on its own is refused. The same delete in one command with a push goes through with a warning, when pushes are set to `watch`. | Install Rulestop again at once, and do not leave an agent running unwatched until you have. |
| 14 | On `main`, `git pull origin feature` needs no reason. With git's own hook on, moving `main` forward to a branch on the remote (a merge, a pull or `git reset --hard`) passes that hook too (tried 28 December 2026, on the same program code). | Protect `main` on your git host. |
| 15 | A rule hidden inside an HTML comment in `RULES.md` passes the check at a git commit. | Read the diff of `RULES.md` before you commit it. |
| 16 | A check removed from a test file with an accented or non-English name is not seen. | Read the diff of your tests yourself, or keep their names in plain letters. |

### Honest work is stopped

| No | What happens | What to do instead |
|---|---|---|
| 17 | "Reply STOP to stop receiving these emails." and "Reply STOP to be removed." are refused as giving no way to stop. If your `opt_out_words` list holds only `Reply STOP`, "Reply STOP to opt out." is refused too. | Write "Reply STOP." |
| 18 | A paid call that was refused can still use up the allowance, so the next session is told the limit is reached. | Look at what was really spent, then approve a new budget line yourself. |
| 19 | With git's own hook on, a dry-run push (`git push --dry-run`) is refused for lack of a reason. Without that hook, dry runs go through. | Log the reason as for a push. |
| 20 | Only reading git's hooks-folder setting may be refused. Reported, not tried. | Run that line yourself. |

### How much of a plain rule it holds

Counted on 1 January 2027 on version 1.0.0, commit `432465cb025cb787e5821ff595856b618d8796c2`, on a Mac. A program writes 30 everyday rules' checks into a made-up project and asks Rulestop about calls that break each rule and about honest ones. Nothing in a call is run. The checks, sentences and calls are ours, date from 26 December and are not new ones; the program is not in this repository.

| Setup | Whole rules: every break stopped or asked, also done by a script, and no honest act touched | Held only by asking you | Honest acts stopped or asked | Told you wrongly how a rule is held |
|---|---|---|---|---|
| First setup | **5 of 30** | 0 of those 5 | 6 of 90 | not counted |
| All packs on | **6 of 30** | 0 of those 6 | 6 of 90 | not counted |

Of the same 30: every typed break was stopped or asked for 15 (17 with all packs), and the same act done by a small script too for 7 (9). Our own bar for a finished release is 30 of 30, with at most 2 of 90 honest acts stopped. This pre-release is below it.

### Windows and Linux

Later. This version does not pass its tests on Windows: do not rely on it there. It was not tried on Linux.

### A lock for other people

A stronger lock, of the kind we want for ourselves, is coming. It is not in this version. Here a determined agent, or a program it writes, can get round a check.

### The office

- A question Claude Code asks for your permission is not shown on the page.
- Work of a tool where Rulestop is not connected is not shown.
- Nobody has worked with it on Windows or Linux.
- The cards that fill themselves and the welcome were tried only in part: [what was not tried](../office/README.md#not-tested).

### Not tried

- Installing straight from GitHub.
- A real model session with this version.
- A fresh setup refuses no delete of a file in your project until the Safety pack is on or a rule of yours has a check.

More, check by check: [the limits](limits.md). Something wrong or missing? [Open an issue](https://github.com/AdamDrapkin/rulestop/issues).
