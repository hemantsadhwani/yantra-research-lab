# 18. What does a visitor try the bench on? Markets we made, with the answer hidden until the end

**In one line:** Each visitor gets three new made-up markets; the service keeps the answer and shows it after the verdict.

**Status:** decided 23 Dec 2026. Live on the public site the same day.

## The problem
A visitor cannot judge a verdict on real prices. Nobody can. A saved replay raises a fair doubt: was it picked?

## What we chose
- **New markets for each visitor.** Half hold a pattern, half hold nothing. The seeds are far from every seed used to build or test the rules.
- **The answer stays in the service.** The page gets a name and a price line. The kind and the seed are sent only with the final result.
- **After that, everything is open.** The page gives the command that makes the same market again.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| Live index prices | On real data nobody can say which verdict was right. The exchange's terms also limit giving its data to others. |
| One fixed market for everyone | Its locked data opens once, ever. The second visitor would find it closed. |
| Hide the answer in the page | Anyone can read the page's data. |

## What it cannot do yet
- Made-up markets are cleaner than real ones. Finding patterns here does not prove profit anywhere.
- A second study on a market whose answer was shown is no longer blind. Its locked data is already used, so it can approve nothing.

## Try it
`pytest bench_service/tests -k "answer or tells_nothing"`

## In short
> "The site tests the agent on markets where we planted the answer. The visitor sees the verdict first, then the truth."
