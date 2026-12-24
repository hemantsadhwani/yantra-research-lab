# 22. Who may see a kept study? Only the team in the signed token

**In one line:** People sign in with Amazon Cognito, and the token's team decides the one private space they can read.

**Status:** decided 24 Dec 2026. Live on the dev copy. The public site has no sign-in yet. Replaces ADR-0006.

## The problem
The console forgot every study when the page closed. To keep studies, we must know whose they are.
A team's ideas are private: another team may not read them, or learn that they exist.

## Words
- **Token:** a note signed by Cognito that says who the person is. Nobody can change it without breaking the signature.
- **Space:** the private set of kept studies of one team. A person in no team has a space alone.

## What we chose

```mermaid
flowchart LR
    P[Person] --> C[Cognito's sign-in page]
    C -->|token, 60 minutes| W[Console]
    W -->|token on each call| S[Service: checks it, reads the team]
    S -->|only keys of this team| D[(DynamoDB)]
    V[Visitor, no token] --> W
```

- **The team comes from the token only.** It is the Cognito group `team-<name>`. A team name in a request changes nothing.
- **Two teams, or a name we cannot read, is refused.** The service never guesses.
- **Every kept row starts with the space's key.** A question to the table names one key, so it cannot reach two teams.
- **A stranger's study and one that never was look the same:** both are "not found".
- **A bad token is refused.** It never turns a person into a visitor without telling them.
- **The limit of 6 studies a day** counts by person after sign-in, and by address without it. The day's $0.20 stays above all.
- **Accounts come from an admin.** Nobody can sign up alone.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| Clerk (ADR-0006) | One more company to trust and pay, when all the rest runs on AWS |
| API Gateway checks the token | It holds a reply until it is whole; the live steps would arrive together at the end |
| One table or AWS account for each team | Safer against our own mistakes, but more to run for each team. The right step when a client asks for it |
| The team as a field that each query filters by | One forgotten filter shows everything. A key cannot be forgotten |

## What it cannot do yet
- A person moved to another team keeps the old one until the token ends: at most 60 minutes.
- The separation is in our code and its keys. The Lambda's own AWS rights reach the whole table.
- Nobody can delete a kept study from the page. Rows end after a year.
- No Google sign-in, no invitations, no roles inside a team, no log of who opened what.

## Try it
`pytest bench_service/tests/test_sign_in.py` · on a real deployment: `web/tests/e2e/real/teams.spec.ts`

## In short
> "The team is read from a signed token and becomes the first part of every key. So the database is never asked about two teams."
