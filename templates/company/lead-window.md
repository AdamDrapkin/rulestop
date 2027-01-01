# When a lead may clear its window

A lead is an agent that hands out jobs. Its window is its conversation: clearing it loses what was not written down.

**The rule: you clear your window only when you are told to.** A full window, a finished job or a quiet hour is not
being told. Being told is one of these:

- the person, or the lead above you, says so in words;
- they ran `company.py may-clear YOUR-NAME --by THEIR-NAME`. A person does that in their own terminal and types yes. A
  lead above you does it from its own worktree, marked once with `company.py iam THEIR-NAME`, and only when your member
  record (`company/members/YOUR-NAME.json`) says you answer to it.

`company.py` here is short for the line in `company/PROGRAM.txt` (if that file is missing, ask the person).

You never write that yourself, for your own name or with another's, and you never mark your worktree as another.

When you are told, in this order:

1. Write down where the work stands, what is open and the next step.
2. Commit, and push if this project asks for it.
3. Run `company.py clear YOUR-NAME`. If it names something missing, mend that and run it again.
4. End your answer with its last line, on a line of its own and with nothing after it:

   READY TO CLEAR

The person, or what started you, clears the window. Nothing here does it.

When your window is nearly full and nobody has told you: say so in one line, keep your notes up to date, and take no
new job.
