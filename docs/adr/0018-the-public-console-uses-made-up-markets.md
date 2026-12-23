# 18. What does a visitor try the bench on? Markets we made, with the answer hidden until the end

**In one line:** Each visitor gets three new made-up markets; the service keeps the answer and shows it after the verdict.

**Status:** decided 23 Dec 2026. Live on the public site the same day.

## The problem
A visitor cannot judge a verdict on real prices. Nobody can. A saved replay raises a fair doubt: was it picked?

## What we chose
- **New markets for each visitor.** Half hold a pattern, half hold nothing. The seeds are far from every seed used to build or test the rules.
- **The answer stays in the service.** The page gets a name and a price line. The kind and the seed are sent only with the final result.
- **After that, everything is open.** The page gives the command that makes the same market again.
- **Then the market is closed.** The service takes the market's one opening just before it sends the answer, in the same
  conditional write that guards the locked data. A later study on it is refused before any money is held. (Added later on
  23 Dec 2026: at first a rejected study left the market open, so a second one could still approve something.)

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| Live index prices | On real data nobody can say which verdict was right. The exchange's terms also limit giving its data to others. |
| One fixed market for everyone | Its locked data opens once, ever. The second visitor would find it closed. |
| Hide the answer in the page | Anyone can read the page's data. |

## What it cannot do yet
- Made-up markets are cleaner than real ones. Finding patterns here does not prove profit anywhere.
- A visitor gets one study per market. A second one would not be blind, because the answer is already on the page.

## Try it
`pytest bench_service/tests -k "answer or tells_nothing or two_studies"`

## In short
> "The site tests the agent on markets where we planted the answer. The visitor sees the verdict first, then the truth."
