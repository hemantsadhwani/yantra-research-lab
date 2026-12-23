# 0016. What may the agent invent?

**In one line:** An idea is one market, one entry, one condition and one exit, all from a fixed list of tested blocks.
**Status:** decided 2026-12-23

## The problem
The agent needs enough freedom for its choices to matter. But code written by a model needs a sandbox,
and it can look into the future by accident, which makes a bad strategy look brilliant.

## What we chose

```mermaid
flowchart LR
    M[Market] --> I[Idea]
    E[5 entries] --> I
    C[5 conditions] --> I
    X[3 exits] --> I
    I --> K{Code: known, new, affordable?}
    K -- yes --> S[Study]
    K -- no --> R[Refused, with the reason]
```

- 75 ideas on every market. Six markets give 450, and one night tries about ten.
- The conditions are: any, calm, stormy, uptrend, downtrend.
- A test cuts off the future and checks that no block changes its past answers.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| The model writes strategy code | It needs a sandbox and an automatic look-ahead test first |
| Only the five templates | Five ideas can simply all be tried. There is nothing to choose |

## What it cannot do yet
- It cannot invent a new kind of entry. A person adds a block.
- It cannot combine two conditions.

## Try it
```
python -m pytest quant_engine/tests -k lookahead
```

## In short
> The model composes, it does not write code. Every block is tested once for looking ahead, so every
> one of the 450 combinations is safe to run.

## New words
| Word | Meaning |
|---|---|
| look-ahead | Using a price that was not known yet at that moment |
| calm, stormy | Volatility index at or below 20, or at or above 20, when the trade is opened |

<details>
<summary>Exact rules and numbers (open when you need them)</summary>

- Code: `research_programme/blocks.py`; filters in `quant_engine/templates.py` (`EXTRA_FILTERS` are the new ones, kept out of the published benchmark's grid).
- One idea costs 9 to 36 trials: the entry's own grid under one condition and one exit.
- Practice and test goals: `research_programme/worlds.py`. Six markets, three with the same hidden pattern, three noise. The pattern works always, only in calm, or only in stormy times.
- The chooser sees "market 1", never the data source, because the source name says what is hidden.

</details>
