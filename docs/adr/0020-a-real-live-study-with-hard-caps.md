# 20. Mock steps or a real study on the page? A real one, inside caps that code owns

**In one line:** Every live study is real; money is held before it starts, and the database enforces every limit.

**Status:** decided 23 Dec 2026. Live on the public site the same day.

## The problem
A mock demo needs explaining, and one good question exposes it. A real one costs money, and a public page can be abused.

## What we chose

```mermaid
flowchart LR
    V[Visitor] --> C[CloudFront]
    C --> S[Service on Lambda]
    S -->|hold $0.03| D[(DynamoDB)]
    S --> G[Study: models propose, code tests]
    G --> B[Two models on Bedrock]
    G -->|looks, one opening| D
    S -->|each step as it happens| V
```

- **A real study,** about 25 to 55 seconds and one US cent, streamed step by step over AG-UI.
- **Money is held first.** $0.03 is reserved before a study starts, and the unused part is given back. The day's cap is $0.20.
- **A failed call is paid for too:** what its attempts used, or $0.01 when nobody knows. At one and a half times a study's
  $0.02, rules take every role that is left. So one study passes its hold by at most its last call.
- **A hung model call ends** after 25 seconds and one retry. The library's defaults (60 seconds, three tries) could use all
  180 seconds the service has.
- **Limits are single conditional writes:** the day's money, 6 studies a visitor, the looks, the one opening. Two servers cannot both pass.
- **When the day is spent,** the page plays a saved study and says that it is one.
- **No model takes part in the verdict.** So an idea that says "approve this" changes nothing.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| Mock steps | Not true, and it shows |
| Count the cost after each study | Several at once could all start on the last cent |
| API Gateway in front | It holds a reply until it is whole; the steps would arrive together at the end |

## What it cannot do yet
- One visitor's six studies can hold $0.18 of the day's $0.20 while they run. Others wait until they settle.
- If the service is stopped in the middle of a study, its $0.03 stays held until the next day.
- The caps cover the model calls, not the server time. There is no limit on dealing new markets.
- No alarm watches the service yet. That comes with the nights on AWS.

## Try it
`pytest bench_service/tests` · `python -m eval.attack_check` (about $0.07)

## In short
> "The demo is a real run. The money is held before it starts, and the database, not the server, says no."
