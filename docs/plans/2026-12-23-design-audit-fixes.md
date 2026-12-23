# Plan and record: fixes from the design audit

**Size:** feature (three behaviour fixes, and corrected statements)
**Date:** 2026-12-23
**Status:** approved by the owner on 23 Dec 2026, on a local branch. Push, merge and publish wait for a separate yes.

## Goal
Every statement in this repo about money, blindness and scale is true, and code or a test backs it.

## What was wrong, and what changed
| Found | Changed | Proof |
|---|---|---|
| A model call that failed was recorded as $0, so no cap saw it | Every provider raises `ModelCallFailed` with what its attempts used. An unknown cost is $0.01, never zero | `llm_gateway/tests/test_failed_calls.py`; `test_the_day_pays_for_a_failed_call` |
| Some roles could still ask a model after a study's money was gone | Past 1.5 times the budget, rules take every role that is left | `test_no_model_is_asked_once_the_money_is_gone` |
| One hung call could use all 180 seconds of the console's function (boto3: 60 s, 3 tries) | 25 s, 2 tries | `test_a_hung_call_ends_long_before_the_function_does` |
| A market whose answer was shown could still get an approval | The answer takes the market's one opening before it is sent. A later study is refused (409) before money is held | `test_a_market_whose_answer_was_shown_is_closed_for_good`, `test_the_market_is_closed_before_its_answer_is_sent` |
| Two studies reaching the opening together: the slower one ended as "an error on our side" | It ends with a verdict that says another study was first | `test_of_two_studies_at_once_...` |
| The page said a person signs next; the public demo has no such step | The page says where the demo stops | `web/tests/e2e/pages.spec.ts` |
| Comments and pages described services that are not built, or numbers beyond their test | Corrected in place: README, ROADMAP, ADR 4, 7, 9, 10, 13, 14, 18, 20, architecture 01 and 08, code comments | Each checked against the code |

## Decisions
- **A failed call costs money, not patience.** It does not count towards `--max-llm-calls`, which counts answers.
- **The answer uses up the opening** instead of adding a second flag. One row, one conditional write, so no two servers
  can disagree.
- `infra/platform/` stays, labelled as an unused draft (`infra/README.md`).

## Open
- `neighbourhood` runs backtests that are not counted as trials. Counting them changes the bar, so it needs a new
  calibration run.
- The wrong-approval rate of the live models is not measured (10 noise markets so far).
- A visitor who leaves early: on Lambda the study may be frozen with its money held until the next day. Not tested.
- No tracing or alarm on the console. No limit on dealing new markets.
- Goals and extensions accept a name of one space.
