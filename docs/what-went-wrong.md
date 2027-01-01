# What went wrong, and how it was fixed

Thirty-eight faults from building Rulestop, grouped by kind. This is not every slip. AI agents wrote the code, and most of these
were found by a second session that had not built the thing it was checking. Below, "an outside check" means such a
session, not another person or firm. "Fixed" means a test or the try itself was
run again on 22 December 2026, on a Mac, for numbers 5 and 11 to 26 on 23 December 2026, or for numbers 27 to 38 on
24 December 2026. Anything else says "still open".

A hook is a command a coding tool runs by itself, for one just before it acts; Rulestop's checks run as hooks, and so
do your own in git. The doctor (`scripts/doctor.py`) is the program that says whether the checks are on.

## It could have harmed your files

### 1. A full disk emptied a tool's settings file
- **Broke:** adding Rulestop to another coding tool on a full disk left that tool's settings file at zero bytes.
- **Found:** an outside check filled a small disk image and ran the command.
- **Fixed:** the new file is written beside the old one and swapped in only when it is whole.
- **Stops it now:** a test that fills a small disk and runs the command for six tools.

### 2. Adding and removing Rulestop deleted the person's own hooks
- **Broke:** a hook of their own was taken for ours, and lines added under our git hook were deleted with it.
- **Found:** an outside check added its own hooks first, then added and removed Rulestop.
- **Fixed:** only entries and lines that are exactly ours are removed.
- **Stops it now:** tests that put their own hooks beside ours and compare them afterwards.

### 3. A saved edit of yours could be undone
- **Broke:** you saved a settings file while the agent ran a command with a wildcard. Rulestop thought the command had
  changed your file and "put it back" to the old text.
- **Found:** an outside check saved a file between the check before a command and the check after.
- **Fixed:** a wildcard or a search elsewhere no longer counts as writing your file.
- **Stops it now:** tests with a wildcard, a search and a read. A command that really writes the file is still caught.

### 4. A delete outside the project got through
- **Broke:** `cd` to another folder, then `rm -rf $(pwd)/build`, was allowed with the Safety pack on. The check thought
  it was still in the project. This came in with a repair.
- **Found:** an outside check ran the command in a made-up home, and the folder was gone.
- **Fixed:** after a `cd` the check cannot follow, such a delete is now refused.
- **Stops it now:** asked again, the check refuses six forms of that command.

## It let through what it should have stopped

### 5. A check that ran out of time let a delete through
- **Broke:** with thousands of protected files the check took more than eight seconds, and the delete went ahead.
- **Found:** an outside check made 5,000 files and deleted one.
- **Fixed:** each folder is read once, and `rm`, `mv`, a redirect or `git clean` is refused when the time runs out.
- **Stops it now:** tests that force the time-out.
- **Fixed since:** after a time-out, `rm` written other ways is now refused too (`tests/test_gaps.py`).
- **Fixed since:** Claude Code 2.1.295 and later and Codex 0.173.0 and later are told to stop the action when they give up on the check themselves ([every check](checks.md#when-a-check-cannot-run)).
- **Still open:** with an older version of those two, or another tool, what happens then is not known.

### 6. A preview printed passwords
- **Broke:** `/rulestop:organize` showed lines it was about to move, with passwords written in ordinary sentences.
- **Found:** an outside check wrote made-up passwords in several ways and read the preview.
- **Fixed:** those ways are now hidden or refused.
- **Stops it now:** tests with those sentences.
- **Still open:** it goes by patterns and misses some. Look before you paste its output anywhere.

### 7. Moving a kept folder, then clearing up, deleted it
- **Broke:** `mv orders build/kept && find build -name '*.txt' -delete` passed a "never delete the orders" check.
- **Found:** an outside check asked the hook about that line and seven like it.
- **Fixed:** what the same line moved in is counted as part of what `find` deletes.
- **Stops it now:** tests of those lines.
- **Still open:** after such a move, a `find -exec` that runs a script or a short program on what it found, or `gzip`,
  `install` or `dd`, passes. See [what each check misses](limits.md).

## It stopped harmless work

### 8. Telling a rule was taken for a false claim
- **Broke:** an answer such as "before saying an invoice is attached, a file has to go with it" was sent back as a claim
  that something was attached.
- **Found:** a run of ordinary requests; five of nine ways of telling the rule were refused.
- **Fixed:** telling a rule is told apart from claiming a file is attached.
- **Stops it now:** tests of the tellings, beside tests that real claims are still refused. It still goes by wording.

## How we ran our agents

### 9. A repair was joined before its check had answered
- **Broke:** the lead agent merged a repair while the outside check was still running. The check then failed it on three
  counts.
- **Found:** the check's own report.
- **Fixed:** the three faults were repaired afterwards. The first is number 5; the other two are not listed here.
- **Still open:** nothing in Rulestop or in our own setup refuses a merge because a check has not reported.

### 10. "It is still running", said without looking
- **Broke:** our lead agent twice reported helpers as working long after they had finished, from an old note.
- **Found:** the person asked, and the lead looked.
- **Fixed:** not fixed. We wrote down that it must look first, and it happened again two hours later.
- **Still open:** the [Tickets pack](../packs/tickets/README.md) has a check for this that only leaves a note.
  If the pack is set to stop, it sends the reply back once.

## 23 December: what slipped past

### 11. A new tool with other field names got past the first repair
- **Broke:** Rulestop was changed so that a tool it had never met is judged too. It still looked under the old names for
  the command and the file. Of 19 made-up calls, 12 passed.
- **Found:** the lead agent tried to get past the repair before joining it.
- **Fixed:** the other names in use are read, and a tool that only searches is let by.
- **Stops it now:** `tests/test_newtool.py`.

### 12. One line kept in two files, and only one changed
- **Broke:** the line that starts the checks stands in two files. The one for a skill's own commands kept the old text.
- **Found:** the whole test suite.
- **Fixed:** both say the same.
- **Stops it now:** `tests/test_release_skill.py` compares them.

### 13. Some ways past a check, found on our own list
- **Broke:** a download run unread, a disk being overwritten, a private key leaving the computer and a delete behind
  another command could each get through without a word.
- **Found:** we listed ways round the checks and tried them.
- **Fixed:** the forms we listed are now asked about or stopped.
- **Stops it now:** `tests/test_gaps_now.py`.
- **Still open:** other forms. See [what each check misses](limits.md).

## 23 December: wrong stops and locked mode

### 14. It stopped a script for deleting its own build folder
- **Broke:** a script that deletes a folder found from its own place was read as deleting outside the project. 11 in 100
  ordinary commands of a made-up project were newly stopped or asked about.
- **Found:** we counted ordinary commands.
- **Fixed:** such a path is followed. About 2 in 100 are still newly asked about.
- **Stops it now:** `tests/test_prog1.py`, both ways: the build folder passes, a folder outside is refused.
- **Still open:** a program that writes a settings file under a name it is given is still asked about.

### 15. Locked mode did not start on a newer Ubuntu
- **Broke:** the system would not let the box be made, and the message did not say what to do.
- **Found:** a run on GitHub's computers.
- **Fixed:** it says why, points to the fix and starts nothing.
- **Stops it now:** `tests/test_lock.py`.
- **Still open:** the fix changes a security setting of your computer, so it is yours to make ([locked mode](locked-mode.md)).

### 16. Installing a package failed inside locked mode on a Mac
- **Broke:** `pip install` could not check certificates inside the box.
- **Found:** a run on GitHub's computers.
- **Fixed:** pip 24.2 and later is told to use its older way, and worked in a later run there.
- **Stops it now:** `tests/test_lock.py`.

## 23 December: setting up a project

### 17. A remark was taken for a rule
- **Broke:** setting up a messy folder told every new session to read a passing remark as a rule, and did not name the
  real one.
- **Found:** tries with made-up folders by a session that had not built it.
- **Fixed:** new sessions are pointed only to lines that the session setting up has judged to be rules.
- **Stops it now:** `tests/test_organize_point.py` holds the program to it. The judging is the agent's, and it can be wrong.

### 18. Setting up could not write its answers file
- **Broke:** the file it asks for lies outside the project, and a session with nobody at the keyboard was refused writing
  it. One session then wrote it another way after two refusals.
- **Found:** tries with made-up folders.
- **Fixed:** the file is made inside the project, in `.organize/`, and removed when the plan is made. The agent is told
  to say it when a write is refused, and to stop there.
- **Stops it now:** `tests/test_organize_point.py` holds the program to it. Three real sessions then wrote it without a refusal, on one Mac.

### 19. Two set-up runs at the same moment
- **Broke:** on Windows, one of them stopped with "Access is denied" on a small file both were writing.
- **Found:** a run on GitHub's computers.
- **Fixed:** when the other run has already written the file, this one goes on.
- **Stops it now:** `tests/test_organize_point.py`, which makes the refusal by hand. Not yet seen again on Windows.

### 20. The check for hidden instructions stopped ordinary work first
- **Broke:** its first version refused 9 of 15 harmless commands, such as `curl` with a key in its header, and did not
  ask about 6 of 19 lasting changes, such as a new skill file.
- **Found:** an attack written by the session that gave the order, before it was joined.
- **Fixed:** all 15 pass and all 19 are asked about. A Google key in Google's own address passes too.
- **Stops it now:** `tests/test_outside.py`, both ways.
- **Still open:** a script that sends or writes by itself is not seen, and the instruction itself is never noticed.

## 23 December: three made-up businesses

### 21. The refusal of a merge named a line that was then refused
- **Broke:** the steps a refused merge told the agent to run did not all work, and the merge it asked for never happened.
- **Found:** made-up sessions in three made-up businesses, by a session that had not built it.
- **Fixed:** the named steps work as written, with a new local branch first for a branch from another computer.
- **Stops it now:** `tests/test_merge_names.py` runs the named steps.
- **Still open:** a line that names the other computer's branch directly is still refused; the steps start from a local branch.

### 22. Adding an order was refused
- **Broke:** "never delete or overwrite" was set up as "never edit", so a new line could not be added, and later sessions
  were told to move the current files to the archive.
- **Found:** made-up sessions.
- **Fixed:** such a rule lets a line be added and refuses a line taken out or changed.
- **Stops it now:** `tests/test_add_a_line.py`.
- **Still open:** the agent picks the form of a rule from your words; read the sentence it gives back.

### 23. Our own command was reported as an unknown change
- **Broke:** two `--add-check` orders in one command ended in "I cannot tell whether you or the action did it".
- **Found:** made-up sessions, in two of three businesses.
- **Fixed:** a change our own program made raises no question.
- **Stops it now:** `tests/test_two_orders.py`, which also holds that another writer in the same command still asks.
- **Still open:** nothing known.

### 24. A delete in the temporary folder was called outside the project
- **Broke:** a delete through a variable set in the same line was refused, although the same path written out passed.
- **Found:** made-up sessions.
- **Fixed:** a variable set in the same line for the temporary folder is followed.
- **Stops it now:** `tests/test_gaps_now.py`, both ways.
- **Still open:** a variable filled by another command is still refused.

### 25. Setting up wrote its question into a colleague's note
- **Broke:** a one-line message from a colleague was taken for the place where new questions go.
- **Found:** made-up sessions.
- **Fixed:** a note that is not marked to be kept gets no new line.
- **Stops it now:** `tests/test_organize_point.py`.
- **Still open:** which notes are kept is the agent's judgment, and it can be wrong.

### 26. A project's own deploy script ran with no reason
- **Broke:** a script of the project that deploys ran on a branch that was not joined, and nothing stopped it.
- **Found:** a made-up session.
- **Fixed:** your own script whose name says deploy, publish or release needs a logged reason when it is run.
- **Stops it now:** `tests/test_own_scripts.py`, both ways.
- **Still open:** a script with another name is not seen.

## 24 December: wrong stops of a second made-up day

### 27. A refusal the agent would not get past
- **Broke:** a merge or a push was refused until a reason was logged, and a small model would not log one even when the person had asked for the action.
- **Found:** a second run of made-up sessions in the same three businesses.
- **Fixed:** the refusal now says: asked in this conversation, log the request and go on; if nobody asked, ask first.
- **Stops it now:** `tests/test_day_two.py` reads those words.
- **Still open:** in a third made-up day ten of ten such sessions logged the request, and four of those still left the action undone: two at a fault since repaired, two at a question with nobody there to answer. Tried with one small model only.

### 28. Deleting a scratch folder was refused
- **Broke:** a command made a temporary folder with `mktemp` and deleted it, and was told the delete was outside the project.
- **Found:** the same made-up sessions.
- **Fixed:** a delete of the whole folder the same command just made in the temporary folder passes.
- **Stops it now:** `tests/test_day_two.py`, beside look-alikes that stay refused.
- **Still open:** a delete of something inside that folder is still refused.

### 29. A delete after going into the temporary folder was refused
- **Broke:** after a `cd` by the variable that names the temporary folder, a delete by name was said to be in a folder that could not be followed.
- **Found:** the same made-up sessions.
- **Fixed:** such a `cd` is followed when the line cannot have set the variable.
- **Stops it now:** `tests/test_day_two.py`, both ways.
- **Still open:** a line that may have set the variable is still refused.

### 30. A copy out of the project was refused
- **Broke:** copying the whole project into an empty temporary folder was refused as writing over a protected file, though nothing was there to write over.
- **Found:** the same made-up sessions.
- **Fixed:** a copy into a folder that holds nothing that checks an agent passes.
- **Stops it now:** `tests/test_day_two.py`, beside copies that stay refused.
- **Still open:** nothing known.

### 31. An added line was still refused after an update
- **Broke:** a check set up by the earlier version still refused a new line, while its own reason spoke only of deleting.
- **Found:** the same made-up sessions, on the settings of the run before.
- **Fixed:** the doctor names such a check and the one change that lets lines be added; it does not change your check itself.
- **Stops it now:** `tests/test_day_two.py` runs the doctor on such a check.
- **Still open:** until you make that change, the line is refused.

### 32. Checking a delete of many files asked git once for each
- **Broke:** one clean-up over 260 files started git 461 times and took 4.3 seconds, so on a slow computer it could be refused.
- **Found:** the full set of tests.
- **Fixed:** git is asked a few times for all the files together.
- **Stops it now:** `packs/safety/test_kept_large.py` counts the starts.
- **Still open:** a loop over more than 200 names asks about work not committed.

### 33. The home folder could be changed out of sight
- **Broke:** a line that set `HOME`, or a loop over `/`, and then deleted from it could pass.
- **Found:** a session reading the variable's handling after a repair of the same kind.
- **Fixed:** after a line, or a sourced file that can be read, sets `HOME`, a delete by `$HOME` or `~` is refused; a loop over `/` stays the root. A first repair also refused ordinary lines and was mended before release.
- **Stops it now:** `tests/test_day_two.py`, both ways.
- **Still open:** a sourced file that cannot be read is taken to leave `HOME` as it was.

### 34. A note about a branch was taken for a second try
- **Broke:** after a refused push, a program that only wrote a note naming the branch was put to the person.
- **Found:** the same made-up sessions.
- **Fixed:** a branch named by a refused push or merge is no longer a target for that question.
- **Stops it now:** `tests/test_day_two.py`, beside programs that go for the push and are still stopped.
- **Still open:** a file name from a refused command still raises the question.

## 24 December: what a fourth made-up day showed

### 35. Asking you first was switched off by a branch change
- **Broke:** with the question before a merge, push or deploy switched on, moving to a branch whose saved settings had it off stopped the question, and the warning did not name it.
- **Found:** made-up sessions on a copy of a small project.
- **Fixed:** it is held like the other settings a pull takes away, until you say yes.
- **Stops it now:** `tests/test_ask_held.py`.

### 36. A note that only named a protected file was refused
- **Broke:** a short program writing a line into the project's notes was refused, or put to the person, because the words named a protected file or a refused script.
- **Found:** the same made-up sessions.
- **Fixed:** a program that can do nothing but read and write named notes passes.
- **Stops it now:** `tests/test_note_program.py`, beside programs that stay refused.
- **Still open:** a note program written any other way is still refused or asked; see the limits.

### 37. A report of what the notes say was taken for a claim
- **Broke:** an answer saying the notes list an earlier email was stopped as if the session claimed to send it.
- **Found:** the same made-up sessions.
- **Fixed:** what a note or a list is said to hold is not taken as this session's send.
- **Stops it now:** `packs/honest-reports/test_honest.py`, both ways.
- **Still open:** other ways of saying where it was read are still stopped.

### 38. A job waiting for approval took over the answer
- **Broke:** every new session was held at the end of its first answer to speak of the waiting job, and many answers then opened with it.
- **Found:** a count of the last answers in the same made-up sessions.
- **Fixed:** only the session that asked for the job or needed it is held, with words to give your answer first. Others are told beside it.
- **Stops it now:** `packs/money/test_jobs.py`.
