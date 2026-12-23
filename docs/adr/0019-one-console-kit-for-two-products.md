# 19. How do two products get the same screens? One small package, not a copy

**In one line:** The shared look and screen parts live in `console-kit`, in the agentic-analytics repo; this console installs a packed version.

**Status:** decided 23 Dec 2026. Used by both consoles; the agentic-analytics side is on a branch, not merged yet.

## The problem
Yantra must look and behave like the agentic-analytics console. A copy would drift, and then every bug exists twice.

## What we chose
- **One home.** `web/packages/console-kit` in agentic-analytics: colours, page frame, buttons, tables, charts, run steps, stream reader.
- **A packed version here.** `web/vendor/agentic-console-kit-<version>.tgz`, installed by npm and pinned by its hash.
- **No product words in it.** Each console passes its own links, texts and data.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| Copy the files | Two copies, two bugs |
| Publish to the npm registry | A public release to maintain, for two users |
| One repo for both products | They have separate stories, releases and history |

## What it cannot do yet
- A change needs three steps: edit there, raise the version and pack, install here. Nothing reminds you.

## Proof
The move changed no style: the built stylesheet of agentic-analytics has the same file hash before and after. The first
shared bug was found here and fixed there: a wide table could not be reached with the keyboard.

## In short
> "Both consoles are built from one package. We moved the parts out of the first product, and the second one installs them."
