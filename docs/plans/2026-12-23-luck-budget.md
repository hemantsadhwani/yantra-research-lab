# Plan: luck budget and hard stops for the research bench

**Size:** feature
**Date:** 2026-12-23 (approved by Hemant the same day, as stage 1 of the yantra build plan)

## Goal
A researcher who keeps trying ideas on one market cannot get luck approved more than 2% of the time.

## Assumptions
- A market is named by its `source`. Two names for the same data would get two budgets.
- The rule-based agents stand in for the models in the large check. It is free and repeatable.

## Changes
| File | What changes |
|---|---|
| `research_bench/luck.py` | New. Counts tests per market over all studies. Lets the holdout open once, ever |
| `research_bench/decision.py` | New. A human decision needs a name and a reason; code adds the time |
| `research_bench/engine.py`, `mcp_server.py` | The engine owns the luck budget, not the caller |
| `research_bench/graph.py` | Bad data, a plan refused twice or a used holdout stops the study before any trial |
| `research_bench/checker.py`, `agents.py` | The report must name the market that was tested |
| `research_bench/tools.py` | The first-look bar; one backtest is cached instead of run again |
| `research_bench/ledger_ft/label.py` | Keeps the November bar, so old labels never change |
| `eval/noise_check.py` | New. The large check on 500 markets |
| `.github/workflows/ci.yml` | CI runs the bench and engine tests. It skipped them before |
| `frontend/src` | "Six agents" becomes "six model roles, one workflow" |

## Reuse
The engine seam, the rule-based agents and the synthetic markets that already exist.

## Steps
1. Ledger, stops and signed decision, tests first. **Check:** `pytest research_bench/tests quant_engine/tests`
2. Set the bar on calibration markets (3000 to 3999). **Check:** `python -m eval.noise_check --calibration`
3. Commit the rule. Then run the gate once on markets never used before. **Check:** `python -m eval.noise_check`
4. Publish the result in `results/README.md`, good or bad.

## Proof
`python -m eval.noise_check`, on a laptop. The gate: at most 2% of 300 noise markets approved, and at
least 70% of 200 real patterns found.

## Out of scope
- The outer loop that picks the next study (stage 3).
- Any AWS change, and publishing the site.
- The private engine. It still seals once per study.

## Not now
- A shared ledger in DynamoDB, so several machines share one budget (stage 5).

---

## Record
- **What changed:** everything in the table above. Also five date calls that made CI's lint step fail on `main` since 20 Nov.
- **Why:** each study had a fresh allowance, so trying more ideas approved more luck.
- **Proof:** `python -m eval.noise_check`, on a laptop: 5/300 noise markets approved (1.7%), 141/200 real patterns
  found (70.5%). Gate passed. The first bar tried on calibration markets, 0.55, was replaced by 0.5 before the gate.
  The 20-market benchmark with models gave 8/10 and 0/10; in November it was 9/10 and 0/10.
