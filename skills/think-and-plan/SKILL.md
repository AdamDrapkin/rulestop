---
name: think-and-plan
description: Turn one loose idea into a decision and tickets without the person steering it. Use when the person gives a direction rather than a single task, or when a ticket has no thinking written down. Not for a fix whose answer is known.
---

One loose idea goes in. A decision and tickets come out. You do the thinking; the person is asked **at most two
questions** in the whole run, and only what only they know: money, their name, their accounts, what they want when
two wants clash. A fact you can look up, you look up. Where no answer comes, take your recommended one and say so.

1. **Say the question** in one sentence, with the person's own words beside it. Search the project's rules, notes and
   tickets for what was already decided.
2. **Try the thing as it is**: the easy case, the messy case, and the case where the other side does it better than
   us. Facts before opinions. Say what you ran or read, and "not tried" where you did not.
3. **Write two or three ways** that are really different, each with what it breaks.
4. **Pick one** and give the reason. **Turned down:** each other way and why.
5. **Name what would prove it wrong**, and the smallest try that would show it.
6. **What follows that was not said?** Who else is touched, what has to come first, what is promised that does not
   work yet.
7. **Cut it into tickets**, then tell the person the decision, what was turned down, what would prove it wrong and
   the tickets.

## Tickets
An idea too big for one session gets a map first: read the `wayfinder` skill's file and follow it, with the map in
`tickets/map.md`. Cut the slices by the `to-tickets` skill's file. You cannot start those two skills yourself, so read
them (`skills/wayfinder/SKILL.md` and `skills/to-tickets/SKILL.md` of this plugin). Where either says to ask the
person, the limit of two questions holds. Where either names another place for tickets, use `tickets/`.

One file each, `tickets/NN-short-name.md`:

    Status: open
    Owner:
    Skill: tdd
    Limit: <tokens, time or tries>
    Blocked by: none
    Waiting for:

    ## Goal
    ## Files
    ## Done looks like
    ## May not
    ## Thought through
    ## Proof

`## Thought through` holds the choice, what was turned down and what would prove it wrong, in a few lines. A ticket
with that section empty is not ready to be built. Do not build in this run unless the person asks.
