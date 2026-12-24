# Plan: sign-in with Cognito, and one private space for each team

**Size:** risky (sign-in, access rules, infrastructure)
**Date:** 2026-12-23
**Status:** approved 24 Dec 2026, built, and live on the dev copy the same day (ADR-0022, which replaces ADR-0006).

## Goal
On the dev copy, a signed-in person keeps their own studies, and nobody outside their team can read them.
The public demo stays open without sign-in.

## Words
- **Tenant:** one team with its own private data. A person in no team is a tenant of one.
- **Token:** a signed note from Cognito that says who the person is. The service checks the signature on every request.

## Design

```mermaid
flowchart LR
    P[Person] --> C[Cognito sign-in page]
    C -->|signed token| W[Console]
    W -->|token on each request| S[Service: checks the token, reads the team from it]
    S -->|only this team's rows| D[(DynamoDB)]
    V[Visitor without sign-in] --> W
```

- **The team comes from the token only.** It is a Cognito group named `team-<name>`. A team name in a request is ignored.
- **Two teams on one person is refused.** The service never guesses which one was meant.
- **Every saved row starts with the team's key,** so one query cannot reach two teams.
- **Limits by person, not by address:** a signed-in person has their own daily count. The day's $0.20 stays above everyone.
- **The service checks the token itself.** API Gateway would hold back the live steps, so it cannot do the check here.

## Changes
| Part | What |
|---|---|
| `infra/console/auth.tf` (new) | User pool, app client (code flow with PKCE), sign-in page address, two example teams |
| `infra/console/site.tf` | CloudFront passes the `Authorization` header to the service |
| `bench_service/identity.py` (new) | Token check, then `Person(id, team)` |
| `bench_service/studies.py` (new) | Save a finished study; list and open the team's own |
| `bench_service/app.py`, `spend.py` | Who is asking; the count by person |
| `web/` | Sign in, sign out, and a "My studies" page |
| `web/csp.json` | The page may call the sign-in address, and nothing else new |
| Docs | A new decision page; ADR-0006 marked as replaced |

## Reuse
The settings already proven in agentic-analytics: Cognito Lite, no self sign-up, code flow with PKCE, access tokens only.
The code is written here, because the two projects share only the console-kit package.

## Proof
1. Tests first: no token, a changed token, an expired one, an ID token, another app's token, two teams. Each is refused.
2. A test with two teams: list, open and guess the other team's study id. Each finds nothing.
3. On dev: two temporary users in two teams run one study each. Neither sees the other's. Both users are then removed.
4. The public demo works as before, without sign-in.

## Cost
Cognito Lite is free up to 10,000 active users a month. Saved studies are small rows in the table that exists.

## Rollback
Terraform switches sign-in off with one variable. The public demo does not depend on it.

## Not now
- Google sign-in. It needs a new return address in the Google console. Dev starts with users an admin creates.
- The public site. It gets sign-in after dev is tested, with its own yes.
- Vector search over past ideas (ADR-0021). Saved studies are its first condition.
- A separate database or AWS account for each team, billing by team, and inviting people from the page.

## Record (24 Dec 2026)
**What changed.** The dev copy has sign-in, team spaces and a "My studies" page. The public site is unchanged.

**Why.** The console forgot every study. Keeping one is only safe when we know whose it is.

**Proof.**
| Check | Result |
|---|---|
| `pytest bench_service/tests` (12 kinds of bad token, two teams, a guessed study id) | pass |
| `web/`: lint, types, 16 unit tests, 40 browser tests with accessibility rules | pass |
| On dev: two temporary users in two teams, real sign-in, one study each | neither can list or open the other's |
| On dev: the public demo and every page, light and dark, desktop and phone | pass |
| `terraform plan -var sign_in=false` | changes only the service's settings; accounts and studies stay |

**Changed on the way.**
- CloudFront passes the `Authorization` header only when it is part of the cache key. So `/api/*` has its own cache rule, which keeps nothing.
- `web/csp.json` did not change. Terraform adds each console's own sign-in address to the policy.
- The console's address is written in `auth.tf`. Reading it from CloudFront would make a circle that Terraform refuses.

**A second review found seven things, all fixed the same day.** It found no way to read another team's studies.
- An ended sign-in, or a failed health check, could turn a person into a visitor without a word. Now the page says so.
- Signing out now clears the page at once, also in the other tabs, and after the Back button.
- Teams in an unknown shape are refused, and unreadable keys give "try later". Both gave an error 500.
- A password now works only on Cognito's own page. An old team's name must never be used again (runbook).

**Not tested on a real browser cache.** The Back button showed nothing private on dev, but the browser had not kept the page whole.
The rule for a page kept whole is tested with a made event only.
