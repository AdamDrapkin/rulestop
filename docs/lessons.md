# What we learned running our own agents

These come from the larger private setup this plugin grew out of.

1. **A check can say no and the thing still happens.** Ours did once. Its output went to another command, and the "no" got lost. Check that the action stopped, not only that the message appeared.
2. **Writing a rule down is not enforcing it.** Most of our rules still have nothing that refuses.
3. **Good news can drown the alarm.** Progress updates used up our limit on phone alerts. The alert that work had stalled never got through.
4. **"Done" can be written by a job that failed.** A timed job of ours lost queued items and still wrote DONE.
5. **A red check may be the check's own fault.** One failed only because the timer running it could not find a program it needed.
6. **"I couldn't find it" is not "it isn't there".** An agent said there was no paid key after looking in two places. There was one, and it was being charged.
7. **Writing a mistake down does not fix it.** Some of the ones we logged are still open.

The Money pack came from one of these: an agent does not know what it has used. It starts a helper, then another, and a
small job runs on. We hit this with our own agents, so ours have a money keeper: a job of any size needs a
limit before it starts.

Faults in Rulestop itself are on [another page](what-went-wrong.md).

## Our office screen

We watch our own agents on a drawn office screen. The picture is of ours, with its labels taken off. An office screen
comes with this plugin's code too, and you start it yourself: [the office](../office/README.md).

<img src="office.png" alt="A drawn office with rooms, most with figures at their desks">
