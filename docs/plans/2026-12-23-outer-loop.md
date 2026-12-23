# Plan: the outer loop, an agent that picks its own next study

**Size:** feature
**Date:** 2026-12-23 (stages 3 and 4 of the yantra build plan; built on the branch, not pushed)

## Goal
Given a goal and a budget, yantra chooses studies, runs them, learns and stops, with nobody present.

## Assumptions
- One night is about 10 studies over 6 markets. Some markets hide the same pattern; the rest are noise.
- A pattern may work only in calm or only in stormy times. The agent is not told so.
- The large model never sees a market's real name, because the name says what is hidden in it.

## Changes
| File | What changes |
|---|---|
| `quant_engine/templates.py` | Three more optional blocks: stormy only, below-trend only, sell after N days |
| `quant_engine/synthetic.py` | Markets whose pattern works only in calm, or only in stormy, times |
| `research_bench/graph.py` | A focused study: the idea is already precise, so intake and planning are skipped |
| `research_programme/schemas.py`, `blocks.py` | New. Goal, Idea, Lesson; the blocks an idea is built from |
| `research_programme/store.py` | New. Records written once and never replaced |
| `research_programme/choosers.py`, `decision_model.py` | New. Four ways to pick the next study |
| `research_programme/loop.py`, `run.py` | New. The steps, the limits, the command line |
| `eval/chooser_check.py` | New. The four choosers on the same unseen goals |

## Reuse
The study graph, the engine seam, the luck ledger, the number checker, the signed decision.

## Steps
1. Blocks and conditional markets. **Check:** the look-ahead test covers every block.
2. The loop with rules. **Check:** killed after any step, it ends with the same records.
3. Limits. **Check:** no chooser, however bad, can pass one.
4. Decision model, then the large model. **Check:** `python -m eval.chooser_check`

## Proof
`pytest research_programme` and `python -m eval.chooser_check`, on a laptop.

## Out of scope
- AWS, the screens, publishing. The private engine.

## Not now
- A shared store in DynamoDB. The records are shaped for it: one conditional write each.

---

## Record
- **What changed:** the package `research_programme`, three new blocks, conditional markets, a focused study in the bench.
- **Why:** a person had to start every study by hand, and nothing learned from the last one.
- **Proof:** `pytest research_programme`: 28 tests. `python -m eval.chooser_check`, on a laptop: the decision model found
  1.145 times as many real patterns per trial as the best rule on 300 unseen goals. The mark was 1.15, so it is a miss.
- **Found on the way:** a crash after the locked data was opened locked the study out; days of waiting used up the
  time limit; one-look studies met too low a bar. All three are fixed and tested.
