# 0015. How does yantra run a whole night of studies by itself?

**In one line:** A small loop picks a study, runs it, writes a lesson and goes on, and every step is one record that is never replaced.
**Status:** decided 2026-12-23

## The problem
A person started every study by hand. An agent that works alone for hours must also survive a crash,
stay inside its limits, and be able to wait days for a person.

## What we chose

```mermaid
flowchart LR
    G[Goal, signed by a person] --> Q{Go on?}
    Q -- yes --> C[Choose a study]
    C --> S[Run it]
    S --> L[Write the lesson]
    L --> Q
    Q -- a limit is reached --> W[Stop and wait]
    W -- signed extension --> Q
    S -. survivor .-> P[A person approves or rejects]
```

- The loop keeps nothing in memory. It reads the records and does the next missing step.
- Code owns every limit: studies, trials, money, time, patience and open markets.
- Every proposal is checked by code. After two bad ones, code picks a simple study.
- A person signs three things: the goal, each survivor, and any extension.
- A survivor waits for its decision while the loop goes on.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| One free agent with every tool | Nobody could repeat its runs, or prove its limits |
| LangGraph for the outer loop too | It would hold hours of work in one process. Separate steps fit Step Functions |
| The chooser as part of the study | Then we could not compare choosers fairly |

## What it cannot do yet
- It runs from the command line. AWS comes in stage 5.
- It has not run overnight, so we do not call it long-running in public yet.
- A crash during a model call can lose the record of that one call's cost.

## Try it
```
python -m research_programme.run start night1 --by "Your Name" --world 10901 --studies 6
python -m research_programme.run extend night1 --by "Your Name" --reason "one more look" --studies 4
python -m pytest research_programme/tests/test_loop.py
```

## In short
> The agent is a loop over records that are written once. Kill it at any step and it continues.
> It cannot pass a limit, because the limits are not in the model's hands. When it reaches one, it
> stops and asks a person for more.

## New words
| Word | Meaning |
|---|---|
| lesson | What one study taught: scores in calm and stormy times, and whether it survived |
| chooser | The part that picks the next study. It can be a rule or a model |
| extension | A person's signed permission to go past a limit |

<details>
<summary>Exact rules and numbers (open when you need them)</summary>

- Code: `research_programme/loop.py` (`Programme.advance`), `store.py` (`Store.add` returns False when the place is taken), `schemas.py`.
- Stop order: studies, money, time, no open market, no affordable study, patience (6 studies without an approval or a better margin).
- $0.01 is kept back for one choice, so the last choice cannot pass the money limit.
- Repeating a study after a crash adds no look and gets its own holdout opening back (ADR-0014).
- A study inside the loop is the bench's graph started at the data step: the idea is already exact, so intake and planning have nothing to decide, and no model is called.
- Tests kill the run after each of the first six steps and compare every record with an unbroken run.

</details>
