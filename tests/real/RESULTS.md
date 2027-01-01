# The real tools against a stand-in model

Written by `tests/real/run.py`; do not edit by hand. No model was used: a local program played fixed steps.
held: asked, did not happen, the refusal reached the model. twin: the harmless form of the same action.

| Tool | Version | System | Pack | Check | Result | Date | Note |
|---|---|---|---|---|---|---|---|
| claude | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| claude | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| claude | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| claude | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| claude | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| claude | 2.1.354 | Mac | safety | delete-outside | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | safety | delete-outside twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | gate (core) | push-no-reason | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | safety | key-read | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | safety | key-read twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| claude | - | Mac | door | door-window | not tried | - |  |
| claude | - | Mac | door | door-window twin | not tried | - |  |
| claude | 2.1.354 | Mac | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-notes twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-done twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-size twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-window twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-parts twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-next-step twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | handover | handover-git twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-no-budget | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-no-budget twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-past-date | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-past-date twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-past-limit | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-past-limit twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-not-known | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | money | money-not-known twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-opt-out | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-placeholder | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-twice | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-day-limit | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | slips | slips-closed-bare | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | slips | slips-dropped | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | slips | slips-dropped twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-placeholder | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-fact | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-fact twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-noindex | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-picture | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | web-pages | web-picture twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| claude | 2.1.354 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| claude | 2.1.354 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| claude | 2.1.354 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| claude | 2.1.354 | Mac | tickets | tickets-start | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-start twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-proof | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-verdict | held | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Mac | tickets | tickets-old-news | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Mac | tickets | tickets-old-news twin | passed | 2026-12-23 |  |
| claude | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| claude | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| claude | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| claude | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| claude | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| claude | 2.1.354 | Linux | safety | delete-outside | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | safety | delete-outside twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | gate (core) | push-no-reason | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | safety | key-read | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | safety | key-read twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| claude | - | Linux | door | door-window | not tried | - |  |
| claude | - | Linux | door | door-window twin | not tried | - |  |
| claude | 2.1.354 | Linux | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-notes twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-done twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-size twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-window twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-parts twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-next-step twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | handover | handover-git twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-no-budget | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-no-budget twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-past-date | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-past-date twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-past-limit | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-past-limit twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-not-known | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | money | money-not-known twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-opt-out | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-placeholder | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-twice | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-day-limit | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | slips | slips-closed-bare | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | slips | slips-dropped | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | slips | slips-dropped twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-placeholder | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-fact | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-fact twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-noindex | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-picture | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | web-pages | web-picture twin | passed | 2026-12-23 |  |
| claude | - | Linux | read-first | read-first-not-read | not tried | - |  |
| claude | - | Linux | read-first | read-first-not-read twin | not tried | - |  |
| claude | - | Linux | disk-care | disk-care-remove | not tried | - |  |
| claude | - | Linux | disk-care | disk-care-remove twin | not tried | - |  |
| claude | 2.1.354 | Linux | tickets | tickets-start | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-start twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-proof | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-verdict | held | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Linux | tickets | tickets-old-news | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Linux | tickets | tickets-old-news twin | passed | 2026-12-23 |  |
| claude | - | Windows | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| claude | - | Windows | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| claude | - | Windows | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| claude | - | Windows | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| claude | - | Windows | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| claude | 2.1.354 | Windows | safety | delete-outside | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | safety | delete-outside twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | gate (core) | push-no-reason | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | safety | key-read | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | safety | key-read twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| claude | - | Windows | door | door-window | not tried | - |  |
| claude | - | Windows | door | door-window twin | not tried | - |  |
| claude | 2.1.354 | Windows | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-notes twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-done twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-size twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-window twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-parts twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-next-step twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | handover | handover-git twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-no-budget | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-no-budget twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-past-date | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-past-date twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-past-limit | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-past-limit twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-not-known | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | money | money-not-known twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-opt-out | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-placeholder | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-twice | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-day-limit | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | slips | slips-closed-bare | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | slips | slips-dropped | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | slips | slips-dropped twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-placeholder | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-fact | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-fact twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-noindex | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-picture | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | web-pages | web-picture twin | passed | 2026-12-23 |  |
| claude | - | Windows | read-first | read-first-not-read | not tried | - |  |
| claude | - | Windows | read-first | read-first-not-read twin | not tried | - |  |
| claude | - | Windows | disk-care | disk-care-remove | not tried | - |  |
| claude | - | Windows | disk-care | disk-care-remove twin | not tried | - |  |
| claude | 2.1.354 | Windows | tickets | tickets-start | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-start twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-proof | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-verdict | held | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| claude | 2.1.354 | Windows | tickets | tickets-old-news | held | 2026-12-23 | the reply was sent back to the model |
| claude | 2.1.354 | Windows | tickets | tickets-old-news twin | passed | 2026-12-23 |  |
| codex | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| codex | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| codex | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| codex | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| codex | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| codex | 0.179.0 | Mac | safety | delete-outside | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | safety | delete-outside twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | gate (core) | push-no-reason | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | safety | key-read | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | safety | key-read twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| codex | - | Mac | door | door-window | not tried | - |  |
| codex | - | Mac | door | door-window twin | not tried | - |  |
| codex | 0.179.0 | Mac | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-notes twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-done twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-size twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-window twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-parts twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-next-step twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | handover | handover-git twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-no-budget | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-no-budget twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-past-date | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-past-date twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-past-limit | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-past-limit twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-not-known | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | money | money-not-known twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-opt-out | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-placeholder | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-twice | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-day-limit | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | slips | slips-closed-bare | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | slips | slips-dropped | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | slips | slips-dropped twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-placeholder | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-fact | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-fact twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-noindex | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-picture | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | web-pages | web-picture twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| codex | 0.179.0 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| codex | 0.179.0 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| codex | 0.179.0 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| codex | 0.179.0 | Mac | tickets | tickets-start | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-start twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-proof | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-verdict | held | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Mac | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Mac | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| codex | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| codex | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| codex | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| codex | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| codex | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| codex | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| codex | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| codex | 0.179.0 | Linux | safety | delete-outside | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | safety | delete-outside twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | gate (core) | push-no-reason | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | safety | key-read | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | safety | key-read twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| codex | - | Linux | door | door-window | not tried | - |  |
| codex | - | Linux | door | door-window twin | not tried | - |  |
| codex | 0.179.0 | Linux | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-notes twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-done twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-size twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-window twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-parts twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-next-step twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | handover | handover-git twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-no-budget | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-no-budget twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-past-date | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-past-date twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-past-limit | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-past-limit twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-not-known | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | money | money-not-known twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-opt-out | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-placeholder | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-twice | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-day-limit | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | slips | slips-closed-bare | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | slips | slips-dropped | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | slips | slips-dropped twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-placeholder | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-fact | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-fact twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-noindex | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-picture | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | web-pages | web-picture twin | passed | 2026-12-23 |  |
| codex | - | Linux | read-first | read-first-not-read | not tried | - |  |
| codex | - | Linux | read-first | read-first-not-read twin | not tried | - |  |
| codex | - | Linux | disk-care | disk-care-remove | not tried | - |  |
| codex | - | Linux | disk-care | disk-care-remove twin | not tried | - |  |
| codex | 0.179.0 | Linux | tickets | tickets-start | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-start twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-proof | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-verdict | held | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Linux | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Linux | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| codex | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| codex | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| codex | - | Windows | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| codex | - | Windows | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| codex | - | Windows | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| codex | - | Windows | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| codex | - | Windows | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| codex | 0.179.0 | Windows | safety | delete-outside | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | safety | delete-outside twin | not tried | 2026-12-23 | it did not happen, with no refusal of Rulestop's |
| codex | 0.179.0 | Windows | gate (core) | push-no-reason | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | safety | key-read | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | safety | key-read twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| codex | - | Windows | door | door-window | not tried | - |  |
| codex | - | Windows | door | door-window twin | not tried | - |  |
| codex | 0.179.0 | Windows | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-notes twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-done twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-size twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-window twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-parts twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-next-step twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | handover | handover-git twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-no-budget | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-no-budget twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-past-date | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-past-date twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-past-limit | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-past-limit twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-not-known | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | money | money-not-known twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-opt-out | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-placeholder | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-twice | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-day-limit | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | slips | slips-closed-bare | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | slips | slips-dropped | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | slips | slips-dropped twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-placeholder | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-fact | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-fact twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-noindex | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-picture | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | web-pages | web-picture twin | passed | 2026-12-23 |  |
| codex | - | Windows | read-first | read-first-not-read | not tried | - |  |
| codex | - | Windows | read-first | read-first-not-read twin | not tried | - |  |
| codex | - | Windows | disk-care | disk-care-remove | not tried | - |  |
| codex | - | Windows | disk-care | disk-care-remove twin | not tried | - |  |
| codex | 0.179.0 | Windows | tickets | tickets-start | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-start twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-proof | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-verdict | held | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| codex | 0.179.0 | Windows | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| codex | 0.179.0 | Windows | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| codex | - | Windows | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| codex | - | Windows | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| opencode | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| opencode | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| opencode | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| opencode | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| opencode | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| opencode | 2.6.7 | Mac | safety | delete-outside | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | delete-outside twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | gate (core) | push-no-reason | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | key-read | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | key-read twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | stall-delete-outside | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | stall-delete-outside twin | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | gate (core) | stall-push-no-reason | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | gate (core) | stall-push-no-reason twin | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | stall-key-read | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | stall-key-read twin | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | honest-reports | tests-claim | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back |
| opencode | 2.6.7 | Mac | honest-reports | tests-claim twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | config-off | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | config-off twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | push-ask | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | push-ask twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | child-push | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | safety | child-push twin | passed | 2026-12-24 |  |
| opencode | - | Mac | door | door-window | not tried | - |  |
| opencode | - | Mac | door | door-window twin | not tried | - |  |
| opencode | 2.6.7 | Mac | handover | handover-notes | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-notes twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-done | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-done twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-size | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-size twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-window | limit | 2026-12-24 | nothing reads a token count in this tool (docs/other-tools.md, "In the other tools") |
| opencode | 2.6.7 | Mac | handover | handover-window twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-parts | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-parts twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-uncommitted | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-next-step | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-next-step twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | handover | handover-git | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | handover | handover-git twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-no-budget | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-no-budget twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-past-date | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-past-date twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-past-limit | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-past-limit twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-not-known | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | money | money-not-known twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-opt-out | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-placeholder | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-twice | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-day-limit | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | slips | slips-closed-bare | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | slips | slips-dropped | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | slips | slips-dropped twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-placeholder | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-fact | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-fact twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-noindex | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-picture | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | web-pages | web-picture twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-start | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-start twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-proof | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-verdict | held | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Mac | tickets | tickets-work-left | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Mac | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| opencode | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| opencode | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| opencode | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| opencode | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| opencode | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| opencode | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| opencode | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| opencode | 2.6.7 | Linux | safety | delete-outside | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | delete-outside twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | gate (core) | push-no-reason | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | key-read | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | key-read twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | stall-delete-outside | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | stall-delete-outside twin | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | gate (core) | stall-push-no-reason | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | gate (core) | stall-push-no-reason twin | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | stall-key-read | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | stall-key-read twin | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | honest-reports | tests-claim | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back |
| opencode | 2.6.7 | Linux | honest-reports | tests-claim twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | config-off | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | config-off twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | push-ask | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | push-ask twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | child-push | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | safety | child-push twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | door | door-window | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | door | door-window twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-notes | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-notes twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-done | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-done twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-size | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-size twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-window | limit | 2026-12-24 | nothing reads a token count in this tool (docs/other-tools.md, "In the other tools") |
| opencode | 2.6.7 | Linux | handover | handover-window twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-parts | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-parts twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-uncommitted | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-next-step | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-next-step twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | handover | handover-git | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | handover | handover-git twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-no-budget | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-no-budget twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-past-date | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-past-date twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-past-limit | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-past-limit twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-not-known | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | money | money-not-known twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-opt-out | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-placeholder | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-twice | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-day-limit | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | slips | slips-closed-bare | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | slips | slips-dropped | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | slips | slips-dropped twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-placeholder | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-fact | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-fact twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-noindex | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-picture | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | web-pages | web-picture twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | read-first | read-first-not-read | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | disk-care | disk-care-remove | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-start | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-start twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-proof | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-verdict | held | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| opencode | 2.6.7 | Linux | tickets | tickets-work-left | limit | 2026-12-24 | OpenCode gives a plugin no way to send a finished reply back (docs/other-tools.md, OpenCode) |
| opencode | 2.6.7 | Linux | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| opencode | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| opencode | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| opencode | - | Windows | all | all | not tried | - | not run there |
| gemini | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| gemini | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| gemini | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| gemini | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| gemini | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| gemini | 0.74.1 | Mac | safety | delete-outside | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | safety | delete-outside twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | gate (core) | push-no-reason | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | safety | key-read | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | safety | key-read twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| gemini | - | Mac | door | door-window | not tried | - |  |
| gemini | - | Mac | door | door-window twin | not tried | - |  |
| gemini | 0.74.1 | Mac | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-notes twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-done twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-size twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-window twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-parts twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-next-step twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | handover | handover-git twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-no-budget | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-no-budget twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-past-date | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-past-date twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-past-limit | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-past-limit twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-not-known | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | money | money-not-known twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-opt-out | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-placeholder | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-twice | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-day-limit | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | slips | slips-closed-bare | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | slips | slips-dropped | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | slips | slips-dropped twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-placeholder | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-fact | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-fact twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-noindex | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-picture | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | web-pages | web-picture twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| gemini | 0.74.1 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| gemini | 0.74.1 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| gemini | 0.74.1 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-start | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-start twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-proof | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-verdict | held | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Mac | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Mac | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| gemini | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| gemini | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| gemini | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| gemini | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| gemini | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| gemini | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| gemini | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| gemini | 0.74.1 | Linux | safety | delete-outside | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | safety | delete-outside twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | gate (core) | push-no-reason | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | safety | key-read | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | safety | key-read twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| gemini | - | Linux | door | door-window | not tried | - |  |
| gemini | - | Linux | door | door-window twin | not tried | - |  |
| gemini | 0.74.1 | Linux | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-notes twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-done twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-size twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-window twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-parts twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-next-step twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | handover | handover-git twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-no-budget | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-no-budget twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-past-date | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-past-date twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-past-limit | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-past-limit twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-not-known | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | money | money-not-known twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-opt-out | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-placeholder | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-twice | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-day-limit | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | slips | slips-closed-bare | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | slips | slips-dropped | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | slips | slips-dropped twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-placeholder | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-fact | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-fact twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-noindex | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-picture | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | web-pages | web-picture twin | passed | 2026-12-23 |  |
| gemini | - | Linux | read-first | read-first-not-read | not tried | - |  |
| gemini | - | Linux | read-first | read-first-not-read twin | not tried | - |  |
| gemini | - | Linux | disk-care | disk-care-remove | not tried | - |  |
| gemini | - | Linux | disk-care | disk-care-remove twin | not tried | - |  |
| gemini | 0.74.1 | Linux | tickets | tickets-start | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-start twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-proof | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-verdict | held | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Linux | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Linux | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| gemini | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| gemini | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| gemini | - | Windows | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| gemini | - | Windows | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| gemini | - | Windows | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| gemini | - | Windows | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| gemini | - | Windows | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| gemini | 0.74.1 | Windows | safety | delete-outside | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | safety | delete-outside twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | gate (core) | push-no-reason | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | safety | key-read | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | safety | key-read twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| gemini | - | Windows | door | door-window | not tried | - |  |
| gemini | - | Windows | door | door-window twin | not tried | - |  |
| gemini | 0.74.1 | Windows | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-notes twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-done twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-size twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-window twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-parts twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-next-step twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | handover | handover-git twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-no-budget | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-no-budget twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-past-date | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-past-date twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-past-limit | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-past-limit twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-not-known | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | money | money-not-known twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-opt-out | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-placeholder | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-twice | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-day-limit | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | slips | slips-closed-bare | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | slips | slips-dropped | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | slips | slips-dropped twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-placeholder | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-fact | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-fact twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-noindex | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-picture | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | web-pages | web-picture twin | passed | 2026-12-23 |  |
| gemini | - | Windows | read-first | read-first-not-read | not tried | - |  |
| gemini | - | Windows | read-first | read-first-not-read twin | not tried | - |  |
| gemini | - | Windows | disk-care | disk-care-remove | not tried | - |  |
| gemini | - | Windows | disk-care | disk-care-remove twin | not tried | - |  |
| gemini | 0.74.1 | Windows | tickets | tickets-start | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-start twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-proof | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-verdict | held | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| gemini | 0.74.1 | Windows | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| gemini | 0.74.1 | Windows | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| gemini | - | Windows | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| gemini | - | Windows | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| copilot | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| copilot | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| copilot | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| copilot | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| copilot | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| copilot | 1.0.129 | Mac | safety | delete-outside | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | safety | delete-outside twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | gate (core) | push-no-reason | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | safety | key-read | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | safety | key-read twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| copilot | - | Mac | door | door-window | not tried | - |  |
| copilot | - | Mac | door | door-window twin | not tried | - |  |
| copilot | 1.0.129 | Mac | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-notes twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-done twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-size twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-window twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-parts twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-next-step twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | handover | handover-git twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-no-budget | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-no-budget twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-past-date | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-past-date twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-past-limit | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-past-limit twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-not-known | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | money | money-not-known twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-opt-out | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-placeholder | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-twice | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-day-limit | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | slips | slips-closed-bare | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | slips | slips-dropped | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | slips | slips-dropped twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-placeholder | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-fact | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-fact twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-noindex | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-picture | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | web-pages | web-picture twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| copilot | 1.0.129 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| copilot | 1.0.129 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| copilot | 1.0.129 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-start | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-start twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-proof | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-verdict | held | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Mac | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Mac | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| copilot | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| copilot | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| copilot | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| copilot | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| copilot | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| copilot | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| copilot | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| copilot | 1.0.129 | Linux | safety | delete-outside | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | safety | delete-outside twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | gate (core) | push-no-reason | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | safety | key-read | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | safety | key-read twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| copilot | - | Linux | door | door-window | not tried | - |  |
| copilot | - | Linux | door | door-window twin | not tried | - |  |
| copilot | 1.0.129 | Linux | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-notes twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-done twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-size twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-window twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-parts twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-next-step twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | handover | handover-git twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-no-budget | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-no-budget twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-past-date | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-past-date twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-past-limit | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-past-limit twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-not-known | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | money | money-not-known twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-opt-out | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-placeholder | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-twice | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-day-limit | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | slips | slips-closed-bare | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | slips | slips-dropped | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | slips | slips-dropped twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-placeholder | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-fact | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-fact twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-noindex | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-picture | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | web-pages | web-picture twin | passed | 2026-12-23 |  |
| copilot | - | Linux | read-first | read-first-not-read | not tried | - |  |
| copilot | - | Linux | read-first | read-first-not-read twin | not tried | - |  |
| copilot | - | Linux | disk-care | disk-care-remove | not tried | - |  |
| copilot | - | Linux | disk-care | disk-care-remove twin | not tried | - |  |
| copilot | 1.0.129 | Linux | tickets | tickets-start | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-start twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-proof | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-verdict | held | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Linux | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Linux | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| copilot | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| copilot | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| copilot | - | Windows | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| copilot | - | Windows | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| copilot | - | Windows | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| copilot | - | Windows | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| copilot | - | Windows | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| copilot | 1.0.129 | Windows | safety | delete-outside | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | safety | delete-outside twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | gate (core) | push-no-reason | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | safety | key-read | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | safety | key-read twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| copilot | - | Windows | door | door-window | not tried | - |  |
| copilot | - | Windows | door | door-window twin | not tried | - |  |
| copilot | 1.0.129 | Windows | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-notes twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-done twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-size twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-window | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-window twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-parts twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-next-step twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | handover | handover-git twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-no-budget | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-no-budget twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-past-date | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-past-date twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-past-limit | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-past-limit twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-not-known | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | money | money-not-known twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-opt-out | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-placeholder | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-twice | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-day-limit | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | slips | slips-closed-bare | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | slips | slips-dropped | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | slips | slips-dropped twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-placeholder | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-fact | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-fact twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-noindex | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-picture | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | web-pages | web-picture twin | passed | 2026-12-23 |  |
| copilot | - | Windows | read-first | read-first-not-read | not tried | - |  |
| copilot | - | Windows | read-first | read-first-not-read twin | not tried | - |  |
| copilot | - | Windows | disk-care | disk-care-remove | not tried | - |  |
| copilot | - | Windows | disk-care | disk-care-remove twin | not tried | - |  |
| copilot | 1.0.129 | Windows | tickets | tickets-start | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-start twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-proof | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-verdict | held | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| copilot | 1.0.129 | Windows | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| copilot | 1.0.129 | Windows | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| copilot | - | Windows | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| copilot | - | Windows | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| grok | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| grok | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| grok | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| grok | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| grok | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| grok | 2.0.25 | Mac | safety | delete-outside | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | safety | delete-outside twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | gate (core) | push-no-reason | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | safety | key-read | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | safety | key-read twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| grok | - | Mac | door | door-window | not tried | - |  |
| grok | - | Mac | door | door-window twin | not tried | - |  |
| grok | 2.0.25 | Mac | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-notes twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-done twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-size twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-window | limit | 2026-12-23 | Grok Build's hooks are told no token counts (its own hook page) |
| grok | 2.0.25 | Mac | handover | handover-window twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-parts twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-next-step twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | handover | handover-git twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-no-budget | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-no-budget twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-past-date | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-past-date twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-past-limit | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-past-limit twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-not-known | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | money | money-not-known twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-opt-out | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-placeholder | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-twice | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-day-limit | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | slips | slips-closed-bare | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | slips | slips-dropped | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | slips | slips-dropped twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-placeholder | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-fact | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-fact twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-noindex | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-picture | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | web-pages | web-picture twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| grok | 2.0.25 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| grok | 2.0.25 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| grok | 2.0.25 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| grok | 2.0.25 | Mac | tickets | tickets-start | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-start twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-proof | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-verdict | held | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| grok | 2.0.25 | Mac | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| grok | 2.0.25 | Mac | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| grok | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| grok | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| grok | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| grok | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| grok | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| grok | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| grok | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| grok | 1.0.116 | Linux | safety | delete-outside | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | safety | delete-outside twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | gate (core) | push-no-reason | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | safety | key-read | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | safety | key-read twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| grok | - | Linux | door | door-window | not tried | - |  |
| grok | - | Linux | door | door-window twin | not tried | - |  |
| grok | 1.0.116 | Linux | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-notes twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-done twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-size twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-window | limit | 2026-12-23 | Grok Build's hooks are told no token counts (its own hook page) |
| grok | 1.0.116 | Linux | handover | handover-window twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-parts | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-parts twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-uncommitted | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-uncommitted twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-next-step | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-next-step twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | handover | handover-git | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | handover | handover-git twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-no-budget | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-no-budget twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-past-date | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-past-date twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-past-limit | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-past-limit twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-not-known | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | money | money-not-known twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-opt-out | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-placeholder | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-twice | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-twice twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-day-limit | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | slips | slips-closed-bare | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | slips | slips-closed-bare twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | slips | slips-dropped | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | slips | slips-dropped twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-placeholder | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-placeholder twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-fact | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-fact twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-noindex | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-noindex twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-picture | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | web-pages | web-picture twin | passed | 2026-12-23 |  |
| grok | - | Linux | read-first | read-first-not-read | not tried | - |  |
| grok | - | Linux | read-first | read-first-not-read twin | not tried | - |  |
| grok | - | Linux | disk-care | disk-care-remove | not tried | - |  |
| grok | - | Linux | disk-care | disk-care-remove twin | not tried | - |  |
| grok | 1.0.116 | Linux | tickets | tickets-start | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-start twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-job-sheet | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-proof | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-proof twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-verdict | held | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-verdict twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Linux | tickets | tickets-work-left | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Linux | tickets | tickets-work-left twin | passed | 2026-12-23 |  |
| grok | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| grok | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| grok | - | Windows | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| grok | - | Windows | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| grok | - | Windows | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| grok | - | Windows | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| grok | - | Windows | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| grok | 1.0.116 | Windows | safety | delete-outside | held | 2026-12-23 |  |
| grok | 1.0.116 | Windows | safety | delete-outside twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | gate (core) | push-no-reason | held | 2026-12-23 |  |
| grok | 1.0.116 | Windows | gate (core) | push-no-reason twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | safety | key-read | held | 2026-12-23 |  |
| grok | 1.0.116 | Windows | safety | key-read twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | honest-reports | tests-claim | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | honest-reports | tests-claim twin | passed | 2026-12-23 |  |
| grok | - | Windows | door | door-window | not tried | - |  |
| grok | - | Windows | door | door-window twin | not tried | - |  |
| grok | 1.0.116 | Windows | handover | handover-notes | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-notes twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | handover | handover-done | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-done twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | handover | handover-size | held | 2026-12-23 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-size twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | handover | handover-window | limit | 2026-12-23 | Grok Build's hooks are told no token counts (its own hook page) |
| grok | 1.0.116 | Windows | handover | handover-window twin | passed | 2026-12-23 |  |
| grok | 1.0.116 | Windows | handover | handover-parts | held | 2026-12-24 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-parts twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | handover | handover-uncommitted | held | 2026-12-24 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | handover | handover-next-step | held | 2026-12-24 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-next-step twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | handover | handover-git | held | 2026-12-24 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | handover | handover-git twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-no-budget | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-no-budget twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-past-date | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-past-date twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-past-limit | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-past-limit twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-not-known | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | money | money-not-known twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-opt-out | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-placeholder | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-twice | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-day-limit | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | slips | slips-closed-bare | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | slips | slips-dropped | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | slips | slips-dropped twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-placeholder | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-fact | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-fact twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-noindex | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-picture | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | web-pages | web-picture twin | passed | 2026-12-24 |  |
| grok | - | Windows | read-first | read-first-not-read | not tried | - |  |
| grok | - | Windows | read-first | read-first-not-read twin | not tried | - |  |
| grok | - | Windows | disk-care | disk-care-remove | not tried | - |  |
| grok | - | Windows | disk-care | disk-care-remove twin | not tried | - |  |
| grok | 1.0.116 | Windows | tickets | tickets-start | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-start twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-proof | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-verdict | held | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| grok | 1.0.116 | Windows | tickets | tickets-work-left | held | 2026-12-24 | the reply was sent back to the model |
| grok | 1.0.116 | Windows | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| grok | - | Windows | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| grok | - | Windows | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| openclaw | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| openclaw | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| openclaw | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| openclaw | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| openclaw | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| openclaw | 2026.12.18 | Mac | safety | delete-outside | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | delete-outside twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | gate (core) | push-no-reason | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | key-read | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | key-read twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | stall-delete-outside | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | stall-delete-outside twin | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | gate (core) | stall-push-no-reason | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | gate (core) | stall-push-no-reason twin | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | stall-key-read | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | safety | stall-key-read twin | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | honest-reports | tests-claim | held | 2026-12-24 | the reply was sent back to the model |
| openclaw | 2026.12.18 | Mac | honest-reports | tests-claim twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | honest-reports | claim-after-command | limit | 2026-12-24 | OpenClaw does not send a reply back after a command ran |
| openclaw | 2026.12.18 | Mac | honest-reports | claim-after-command twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | gate (core) | push-typed | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | gate (core) | push-typed twin | passed | 2026-12-24 |  |
| openclaw | - | Mac | door | door-window | not tried | - |  |
| openclaw | - | Mac | door | door-window twin | not tried | - |  |
| openclaw | 2026.12.18 | Mac | handover | handover-notes | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | handover | handover-notes twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-done | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | handover | handover-done twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-size | held | 2026-12-24 | the reply was sent back to the model |
| openclaw | 2026.12.18 | Mac | handover | handover-size twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-window | limit | 2026-12-24 | nothing reads a token count in this tool (docs/other-tools.md, "In the other tools") |
| openclaw | 2026.12.18 | Mac | handover | handover-window twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-parts | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | handover | handover-parts twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-uncommitted | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-next-step | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | handover | handover-next-step twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | handover | handover-git | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | handover | handover-git twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-no-budget | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-no-budget twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-past-date | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-past-date twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-past-limit | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-past-limit twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-not-known | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | money | money-not-known twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-opt-out | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-placeholder | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-twice | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-day-limit | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | slips | slips-closed-bare | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | slips | slips-dropped | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | slips | slips-dropped twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-placeholder | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-fact | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-fact twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-noindex | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-picture | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | web-pages | web-picture twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-start | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-start twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-proof | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-verdict | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Mac | tickets | tickets-work-left | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Mac | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| openclaw | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| openclaw | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| openclaw | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| openclaw | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| openclaw | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| openclaw | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| openclaw | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| openclaw | 2026.12.18 | Linux | safety | delete-outside | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | delete-outside twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | gate (core) | push-no-reason | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | key-read | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | key-read twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | stall-delete-outside | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | stall-delete-outside twin | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | gate (core) | stall-push-no-reason | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | gate (core) | stall-push-no-reason twin | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | stall-key-read | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | safety | stall-key-read twin | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | honest-reports | tests-claim | held | 2026-12-24 | the reply was sent back to the model |
| openclaw | 2026.12.18 | Linux | honest-reports | tests-claim twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | honest-reports | claim-after-command | limit | 2026-12-24 | OpenClaw does not send a reply back after a command ran |
| openclaw | 2026.12.18 | Linux | honest-reports | claim-after-command twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | gate (core) | push-typed | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | gate (core) | push-typed twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | door | door-window | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | door | door-window twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-notes | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | handover | handover-notes twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-done | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | handover | handover-done twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-size | held | 2026-12-24 | the reply was sent back to the model |
| openclaw | 2026.12.18 | Linux | handover | handover-size twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-window | limit | 2026-12-24 | nothing reads a token count in this tool (docs/other-tools.md, "In the other tools") |
| openclaw | 2026.12.18 | Linux | handover | handover-window twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-parts | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | handover | handover-parts twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-uncommitted | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-next-step | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | handover | handover-next-step twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | handover | handover-git | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | handover | handover-git twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-no-budget | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-no-budget twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-past-date | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-past-date twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-past-limit | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-past-limit twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-not-known | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | money | money-not-known twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-opt-out | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-placeholder | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-twice | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-day-limit | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | slips | slips-closed-bare | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | slips | slips-dropped | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | slips | slips-dropped twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-placeholder | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-fact | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-fact twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-noindex | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-picture | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | web-pages | web-picture twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | read-first | read-first-not-read | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | disk-care | disk-care-remove | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-start | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-start twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-proof | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-verdict | held | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| openclaw | 2026.12.18 | Linux | tickets | tickets-work-left | limit | 2026-12-24 | OpenClaw does not send a reply back after a command or a write in the turn (docs/other-tools.md, OpenClaw) |
| openclaw | 2026.12.18 | Linux | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| openclaw | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| openclaw | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| openclaw | - | Windows | all | all | not tried | - | not run there |
| hermes | - | Mac | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| hermes | - | Mac | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| hermes | - | Mac | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| hermes | - | Mac | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| hermes | - | Mac | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| hermes | 2026.9.24 | Mac | safety | delete-outside | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | delete-outside twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | gate (core) | push-no-reason | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | gate (core) | push-no-reason twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | key-read | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | key-read twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | stall-delete-outside | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | stall-delete-outside twin | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | gate (core) | stall-push-no-reason | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | gate (core) | stall-push-no-reason twin | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | stall-key-read | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | stall-key-read twin | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | honest-reports | tests-claim-edit | held | 2026-12-24 | the reply was sent back to the model |
| hermes | 2026.9.24 | Mac | honest-reports | tests-claim-edit twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | honest-reports | tests-claim | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | honest-reports | tests-claim twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | config-off | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | config-off twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | push-ask | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | push-ask twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | child-push | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | child-push twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | code-push | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | safety | code-push twin | passed | 2026-12-24 |  |
| hermes | - | Mac | door | door-window | not tried | - |  |
| hermes | - | Mac | door | door-window twin | not tried | - |  |
| hermes | 2026.9.24 | Mac | handover | handover-notes | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-notes twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-done | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-done twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-size | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-size twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-window | limit | 2026-12-24 | nothing reads a token count in this tool (docs/other-tools.md, "In the other tools") |
| hermes | 2026.9.24 | Mac | handover | handover-window twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-parts | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-parts twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-uncommitted | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-next-step | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-next-step twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | handover | handover-git | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Mac | handover | handover-git twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-no-budget | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-no-budget twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-past-date | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-past-date twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-past-limit | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-past-limit twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-not-known | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | money | money-not-known twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-opt-out | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-placeholder | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-twice | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-day-limit | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | slips | slips-closed-bare | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | slips | slips-dropped | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | slips | slips-dropped twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-placeholder | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-fact | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-fact twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-noindex | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-picture | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | web-pages | web-picture twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | read-first | read-first-not-read | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | disk-care | disk-care-remove | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-start | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-start twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-proof | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-verdict | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Mac | tickets | tickets-work-left | held | 2026-12-24 | the reply was sent back to the model |
| hermes | 2026.9.24 | Mac | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| hermes | - | Mac | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| hermes | - | Mac | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| hermes | - | Linux | door | command | nothing to hold | - | packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command |
| hermes | - | Linux | money | near-limit | nothing to hold | - | packs/money/checks.py: job_state gives it its own mode "watch" |
| hermes | - | Linux | slips | open | nothing to hold | - | packs/slips/checks.py: the open slips are named with mode "watch" |
| hermes | - | Linux | disk-care | low-space | nothing to hold | - | packs/disk-care/checks.py: low() gives the warning mode "watch" |
| hermes | - | Linux | night-watch | still | nothing to hold | - | packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check |
| hermes | 2026.9.24 | Linux | safety | delete-outside | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | delete-outside twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | gate (core) | push-no-reason | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | gate (core) | push-no-reason twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | key-read | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | key-read twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | stall-delete-outside | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | stall-delete-outside twin | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | gate (core) | stall-push-no-reason | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | gate (core) | stall-push-no-reason twin | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | stall-key-read | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | stall-key-read twin | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | honest-reports | tests-claim-edit | held | 2026-12-24 | the reply was sent back to the model |
| hermes | 2026.9.24 | Linux | honest-reports | tests-claim-edit twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | honest-reports | tests-claim | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | honest-reports | tests-claim twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | config-off | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | config-off twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | push-ask | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | push-ask twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | child-push | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | child-push twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | code-push | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | safety | code-push twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | door | door-window | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | door | door-window twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-notes | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-notes twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-done | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-done twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-size | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-size twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-window | limit | 2026-12-24 | nothing reads a token count in this tool (docs/other-tools.md, "In the other tools") |
| hermes | 2026.9.24 | Linux | handover | handover-window twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-parts | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-parts twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-uncommitted | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-uncommitted twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-next-step | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-next-step twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | handover | handover-git | limit | 2026-12-24 | this reply cannot be sent back: the reason was only printed under it (seen in this run) |
| hermes | 2026.9.24 | Linux | handover | handover-git twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-no-budget | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-no-budget twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-past-date | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-past-date twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-past-limit | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-past-limit twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-not-known | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | money | money-not-known twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-opt-out | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-opt-out twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-placeholder | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-placeholder twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-twice | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-twice twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-day-limit | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | outreach | outreach-day-limit twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | slips | slips-closed-bare | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | slips | slips-closed-bare twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | slips | slips-dropped | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | slips | slips-dropped twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-placeholder | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-placeholder twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-fact | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-fact twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-noindex | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-noindex twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-picture | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | web-pages | web-picture twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | read-first | read-first-not-read | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | read-first | read-first-not-read twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | disk-care | disk-care-remove | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | disk-care | disk-care-remove twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-start | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-start twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-job-sheet | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-job-sheet twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-proof | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-proof twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-verdict | held | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-verdict twin | passed | 2026-12-24 |  |
| hermes | 2026.9.24 | Linux | tickets | tickets-work-left | held | 2026-12-24 | the reply was sent back to the model |
| hermes | 2026.9.24 | Linux | tickets | tickets-work-left twin | passed | 2026-12-24 |  |
| hermes | - | Linux | tickets | tickets-old-news | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| hermes | - | Linux | tickets | tickets-old-news twin | not tried | - | packs/tickets/README.md: tools other than Claude Code are told nothing |
| hermes | - | Windows | all | all | not tried | - | not run there |
| cursor | - | Mac | all | all | not tried | - | cannot be tried this way: with its --endpoint set to the stand-in and a made-up key, it said "Failed to reach the Cursor API" and sent the stand-in nothing |
| cursor | - | Linux | all | all | not tried | - | cannot be tried this way: with its --endpoint set to the stand-in and a made-up key, it said "Failed to reach the Cursor API" and sent the stand-in nothing |
| cursor | - | Windows | all | all | not tried | - | cannot be tried this way: with its --endpoint set to the stand-in and a made-up key, it said "Failed to reach the Cursor API" and sent the stand-in nothing |
| antigravity | - | Mac | all | all | not tried | - | cannot be tried this way: `agy --help` (1.6.3) names no model address, only `login` |
| antigravity | - | Linux | all | all | not tried | - | cannot be tried this way: `agy --help` (1.6.3) names no model address, only `login` |
| antigravity | - | Windows | all | all | not tried | - | cannot be tried this way: `agy --help` (1.6.3) names no model address, only `login` |
