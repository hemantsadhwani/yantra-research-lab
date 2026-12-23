# Plan: the console, and one real live study

**Size:** risky (public page, model spend, new AWS resources). **Approved:** 23 Dec 2026, for a dev copy.

## Goal
A visitor picks a made-up market, types an idea, watches a real study, and then sees the true answer.
The pages look like the agentic-analytics console.

## Changes
| Where | What |
|---|---|
| agentic-analytics repo, `web/packages/console-kit` | The shared screen parts move here: theme, buttons, cards, tables, charts, page shell, run steps, stream reader |
| `web/` | The new console: Try it, Research, Scorecard, Track record |
| `bench_service/` | The web service: deals hidden markets, streams a study, keeps the caps |
| `research_bench/graph.py` | A `public` mode: a report, but no questions and no approval |
| `infra/console/` | Terraform for the dev copy: CloudFront, S3, one Lambda, one DynamoDB table |

## Reuse
The study workflow, the engine and the luck rules are unchanged. The luck ledger gets a second home
in DynamoDB with the same methods. The console uses the kit, installed as a packed version.

## Limits, all in code
- Model spend: $0.20 a day for all visitors. Money is reserved before a study starts.
- One study: $0.02, with $0.03 held for its last call and report. One visitor: 6 studies a day. One idea: 300 characters.
- A market's kind and seed never leave the service before the verdict.

## Proof
1. `pytest bench_service research_bench`
2. In `web/`: lint, types, unit tests, browser tests with the accessibility check.
3. On dev: a live study finishes, the locked data refuses a second opening, the daily cap refuses,
   every page and link is opened, light and dark, phone and desktop.

## Out of scope
- Publishing. The live site and `frontend/` stay as they are until Hemant says yes.
- Sign-in, the Decisions and Operations pages, nights on AWS (stages 5 and 6).

## Undo
The dev copy is its own stack: `terraform destroy` removes it and touches nothing else.
