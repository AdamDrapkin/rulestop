# Money rules

- no-budget: a helper agent or a paid action has a line in .rulestop/budget.json that covers it.
- past-date: the line's date has not passed.
- past-limit: the line's amount or number of uses is not used up.
- not-known: where the session's record shows no cost, spending is said to be not known and is never guessed.
- near-limit: at four fifths of a job's limit the part in hand is finished and nothing new is started.
- approval: a job line counts once the person, or the money keeper role within the person's maximum, has approved it.
- no-reason: a call to a tool listed under "money_tools" says why, in the call or in a line logged in the last ten minutes.
- how-paid: with "say_how_paid" switched on, every money figure in an answer says whether it is the plan's allowance or real dollars.
- check-lost: a paid command does not follow the person's own check in one line in a way that runs it even when the check refuses.
