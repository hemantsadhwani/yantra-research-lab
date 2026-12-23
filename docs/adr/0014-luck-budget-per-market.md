# 0014. How do we stop luck from being approved when many ideas are tried?

**In one line:** Count every test on a market across all studies, raise the bar with the count, and open the market's locked data once, ever.
**Status:** decided 2026-12-23

## The problem
Try enough ideas on the same data, and one will look good by luck. Until now each study had its own
fresh allowance, so a tenth study was judged as if it were the first. With four ideas per market,
6 to 9 of every 100 pure-noise markets got a wrong approval.

## What we chose

```mermaid
flowchart LR
    A[New study] --> B{Data good and holdout unused?}
    B -- no --> C[Stop, no trials]
    B -- yes --> D[Test, each test counted for the market]
    D --> E{Score above the market's bar?}
    E -- no --> F[Reject, holdout stays locked]
    E -- yes --> G[Open the holdout, once ever]
    G --> H[A person decides, with name and reason]
```

- The bar is `0.5 + 0.1 x log2(tests on this market)`, over all studies.
- The holdout opens once per market. A second study is refused.
- Repeating the same test is free. A crashed study gets its own opening back.
- The engine keeps the count, so the agents cannot reset it.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| One flat bar of 0.75 | It scores about the same with four studies, but gives no protection against a hundred |
| Published methods that spend an error budget over a stream of tests | They need test scores that behave in ways ours may not |
| Only a robustness check on neighbours | It would have stopped 11 of 39 wrong approvals |

## What it cannot do yet
- It finds only half of the trend patterns. That is the price of the higher bar.
- One market under two names gets two budgets.
- The count is one SQLite file on a laptop. The public console keeps the same count in a shared DynamoDB table.
- The rate of 1.7% was measured with rule-based agents. The models' rate is not measured.
- Two kinds of read are not counted: the split of a result by market mood, and the check of nearby settings.
- A private engine keeps its own seal, which today opens once per study, not per market.

## Try it
```
python -m eval.noise_check
python -m pytest research_bench/tests/test_luck.py
```

## In short
> Our first benchmark said zero of ten noise markets approved. Ten is too few, so I ran hundreds and found the leak:
> every study started with a clean slate. Now luck is counted per market. On 500 unused markets, wrong
> approvals fell from 6% to 1.7% with rule-based agents, and we still find 70% of real patterns.

## New words
| Word | Meaning |
|---|---|
| look | One test whose result an agent sees and can react to |
| holdout | The last two years of data, locked until the final check |
| noise market | Made-up data with no pattern in it, so any approval is wrong |

<details>
<summary>Exact rules and numbers (open when you need them)</summary>

- Code: `research_bench/luck.py` (`LuckLedger`), `research_bench/tools.py` (`required_oos_sharpe`), `research_bench/graph.py` (`blocked_by_data`).
- A test is a template plus its parameter lists. Same test, same market: counted once.
- An opening belongs to one study and one exact strategy. The same pair may read it again after a crash; the result is the same number.
- Default store: `.cache/luck.sqlite`. The MCP server reads `BENCH_LUCK_DB`.
- **Setting the bar.** Calibration: 1,000 noise and 600 real-pattern markets, seeds 3000 to 3999, averaged over all 24 orders of four ideas. Chosen rule: 1.7% noise approved, 71.3% found. A first try at 0.55 gave 1.3% and 69.8%.
- **The gate**, run once after the rule was committed (`f888b36`), seeds 5000 and up, rule-based agents:

| Rule | Noise markets approved | Real patterns found |
|---|---|---|
| Old (per study, 0.4) | 18/300 (6.0%) | 160/200 (80%) |
| New (per market, 0.5) | 5/300 (1.7%) | 141/200 (70.5%) |

- Found by type: 49 of 100 trend, 92 of 100 mean-reversion.
- 95% ranges for the new rule: 0.7% to 3.8% of noise, 64% to 76% of real patterns.
- An earlier sweep of the old rule on seeds 3000 to 3299 gave 26/300 (8.7%).
- The gate used rules, not models. The 20-market benchmark ran the models on 10 noise markets and approved none. Ten is too few
  to show a rate this small, so the models' own rate is not measured.
- `Seal` (one opening per study) stays in `engine.py` only for private engines that import it.

</details>
