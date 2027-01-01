# A company of agents

This part was tried on Linux only, and this pre-release is for a Mac, so do not rely on it yet.

For work with many agents at once: what helps with each thing a company needs, and what the
[office screen](../office/README.md) shows of it.

New here? [A team of agents](company-team.md): who leads whom, and how to set it up.

## Where each thing stands

| | What a company needs | Where it is here | What the office screen shows |
|---|---|---|---|
| a | Leads over helpers, and a senior over several leads | [leads.md](leads.md), [roles/lead.md](../roles/lead.md), `scripts/relay.py`; the senior: [the template](../templates/company/senior-lead.md), below | Whom each agent reports to, where `TEAM.md` says it; the handovers |
| b | One claim for each job, so nobody gets the same one twice | See [company-work.md](company-work.md) | A ticket's owner and status |
| c | Orders a helper picks up alone | See [company-work.md](company-work.md) | Nothing |
| d | A lead that frees its window only when told | See [company-work.md](company-work.md) | Nothing |
| e | A keeper of the money who sees what was decided before | [The money pack](../packs/money/README.md): `budget.py history`, [roles/money-keeper.md](../roles/money-keeper.md) | Spending limits and who approved each; not the refusals |
| f | A second round of fixes approved with the first | `budget.py ask ... --fixes N`, then `budget.py fixes J-1` ([money pack](../packs/money/README.md)) | The job's limit, larger once the round is opened; not the round itself |
| g | A note of what stands open that survives a cleared window | `scripts/handover.py` and [the handover pack](../packs/handover/README.md): **Not done**, **Waiting on the person**; `QUESTIONS.md` | The handovers with what is not done, and the next step |
| h | Done means done, with a proof | [The tickets pack](../packs/tickets/README.md): no ticket is resolved with nothing under **Proof**; [honest reports](../packs/honest-reports/README.md) | A ticket's state; not its proof. It does not check that work was done |
| i | Helpers that start light | [light.md](light.md): `scripts/light.py` | Nothing |

## A senior over several leads

The relay knows leads only, so the senior is one more named handover, kept by an agent that hands work to the leads.

```sh
mkdir -p handovers
cp "$R/templates/company/senior-lead.md" handovers/senior.md
python3 "$R/scripts/handover.py" check senior
```

([`$R` is set as shown here](turn-off.md#run-a-command-yourself).) Read the answers chosen under **Asked** and change what
does not fit. Then open your tool in the project and say "take up handovers/senior.md", or let the relay keep it going:
`python3 "$R/scripts/relay.py" start senior`. Nothing makes the senior keep to its answers: they are instructions, not
locks. How a senior and its leads work together was thought out here and not tried with a real tool.

## Three made-up companies

`tests/test_company_three.py` takes three of them from start to end. Stand-ins did the work: no tool and no model was
started.

| Company | What was done | What a newcomer should know |
|---|---|---|
| One person, three helpers | Set up, orders, take, done, a lead told to clear | `init` names two helpers; the first order for a third makes its file |
| Eight teams under a senior | Eight lead handovers, two helpers each, each lead cleared; money history and a second round | The relay runs at most six leads in one folder. For eight, start two yourself, or give some to a second senior in a second worktree with its own relay |
| A hundred helpers | 100 orders files, one job each and five jobs ordered to everyone, 100 stand-ins at once | No job was done twice and none was lost. On 4 cores: writing 600 orders took about 24 s, working 105 jobs about 13 s |

**Still open:** a real tool following the orders files and the clearing rule; eight leads running at once (the second
relay was not run); macOS, Windows, two computers. After an update of Rulestop, older orders files hold the old path
until `company/PROGRAM.txt` is renewed with `init`.

## Limits

- The money history is as true as `.rulestop/budget.json`: a line removed by hand is gone from it.
- A proof is words under a heading. Nothing checks that they are true.
- Tried on Linux with made-up projects. Not tried: macOS, Windows, a real model.
