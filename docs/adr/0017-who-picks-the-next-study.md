# 0017. Who picks the next study: a rule, a small model or a large one?

**In one line:** We test all of them on the same unseen goals. The small decision model is the best so far, but it narrowly missed the mark we set, so the rule stays the default.
**Status:** decided 2026-12-23

## The problem
Six markets give 450 possible studies, and a night has room for about ten. The choice decides what is
found. A model is only worth having if it beats the best rule we can write.

## What we chose

```mermaid
flowchart LR
    L[Lessons so far] --> F[17 numbers per idea]
    F --> D[Decision model]
    D --> P[Chance to survive]
    P --> W[Divide by the cost in trials]
    W --> C{Code checks the pick}
    C --> S[Study]
```

- Four choosers behind one method: fixed order, best rule, decision model, large model.
- The decision model is a logistic regression. It is free, takes milliseconds, and gives a probability.
- Every programme judges a market as if it had 3 looks already, so luck is not approved.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| The large model picks | It found 0.56 times as many patterns per trial as the rule, at $0.02 a goal |
| A hosted decision model | Our own is free, runs in our account, and learns from our own studies |
| Trust the model without a test | On the first test it approved one noise market too many. We would not have known |

## What it cannot do yet
- It missed the mark: 1.145 times the rule, and we had asked for 1.15.
- Above a 25% chance it is too sure of itself. Most picks are below that.
- It was trained and tested on made-up markets only.

## Try it
```
python -m eval.chooser_check
python -m research_programme.run start night1 --by "Your Name" --world 10901 --chooser model
```

## In short
> I let four choosers compete on 300 unseen goals. A tiny model with honest probabilities beat my best rule
> by about 15%, and it beat the large language model by far. It missed the mark I had written down by a
> hair, so I report it as a miss.

## New words
| Word | Meaning |
|---|---|
| chooser | The part that picks the next study |
| honest probability | Of the ideas given a 13% chance, about 13% survive |
| practice goal | A made-up goal used for tuning. Test goals are never used for that |

<details>
<summary>Exact rules and numbers (open when you need them)</summary>

A goal has six markets, three with the same hidden pattern and three noise, and 12 studies.

**Second test**, 300 goals (30000 to 30299), `results/chooser_check_2026-12-23_second.json`, run once after commit `a7424f3`:

| Chooser | Real patterns per goal | Per 1,000 trials | Against the rule (95% range) | Noise markets approved |
|---|---|---|---|---|
| Fixed order | 0.71 | 4.0 | 0.33 (0.28 to 0.37) | 1.1% |
| Best rule | 1.39 | 12.4 | 1 | 1.7% |
| Decision model | 1.55 | 14.2 | **1.15** (1.06 to 1.24), exactly 1.145 | 1.2% |

The model said 13.1% on average, and 13.3% happened. Conditions: 15% more than the rule (missed), at most 2% of
noise (met), within 5 points of honest (met).

**First test**, 200 goals (20000 to 20199), 60 for the large model, `results/chooser_check_2026-12-23_first.json`:

| Chooser | Against the rule (95% range) | Noise markets approved |
|---|---|---|
| Decision model | 1.18 (1.07 to 1.29) | 23 of 600 |
| Best rule | 1 | 22 of 600 |
| Large model (DeepSeek V3.2), 60 goals | 0.56 (0.45 to 0.69) | 5 of 180 |

- The first test's second condition was "no more noise than the rule". The model failed it by one market.
- The choosers approved 2.8% to 3.8% of noise there. One-look studies met too low a bar. On practice goals, `LEAST_LOOKS = 3` cut that from 2.7% to about 1%.
- For the second test, condition 2 became the absolute 2% limit. That change was made after seeing the first result, and before running the second.
- The large model was not run again under the higher bar.
- Tuning used practice goals 10000 to 10149 only. The rule got the same hints and the same tuning as the model.
- Code: `research_programme/choosers.py`, `decision_model.py`, `train.py`, `eval/chooser_check.py`.

</details>
