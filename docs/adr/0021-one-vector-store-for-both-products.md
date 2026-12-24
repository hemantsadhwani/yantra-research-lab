# 21. Which vector store will yantra use? Amazon S3 Vectors, once a feature needs one

**In one line:** Yantra will use the same store agentic-analytics is moving to, for one job: finding past ideas like a new one.

**Status:** decided 23 Dec 2026. **Not built.** No vector store runs in yantra today.

## The problem
A vector is a list of numbers that stands for the meaning of a text. A vector store finds the texts closest in meaning.

- The first loop (`research_lab`) can compare past trials by meaning, in a Python loop over a SQLite file. It is off by default.
- The bench, the outer loop and the public console use no vectors.
- Nobody has measured that this recall helps the research.

One job would need it. A person brings an idea in their own words. The bench should answer:
"was something like this tried, on this kind of market, and how did it end?"

## What we chose

```mermaid
flowchart LR
    P[New idea in plain words] --> E[Embedding model on Bedrock]
    E --> V[(S3 Vectors: past ideas)]
    V -->|closest past studies| D[(DynamoDB: finished studies)]
    D --> I[Intake: shows what was tried and how it ended]
```

- **S3 Vectors finds, DynamoDB decides.** The index holds the idea's meaning and an id. The study record is the truth.
- **It advises only.** A past result never changes the luck count, the tests or the verdict.
- **Hidden answers stay hidden.** A study whose answer has not been shown is never returned.

## Why not another way
| Other way | Why we did not pick it |
|---|---|
| Postgres with pgvector on Aurora | It needs a private network, and 15 seconds or more to wake after sleeping. Yantra needs no other SQL |
| OpenSearch Serverless | A second search product to run, for a few hundred short texts |
| `sqlite-vec` in a file | A Lambda has no lasting disk, and two servers cannot share the file |
| No vectors, only the fixed blocks an idea is made of | Still the first thing to try: an exact match on blocks is free. Vectors must beat it |

## What must be true before it is built
1. Finished studies are stored in DynamoDB. Since 24 Dec 2026 the dev console keeps a signed-in person's
   studies there (ADR-0022). The command line writes local files.
2. A test set of ideas with known look-alikes. Vectors must find more of them than matching on blocks does.
3. The search has passed its own tests in agentic-analytics.

## What it cannot do yet
Everything above is a design. AWS gives about 100 ms for a warm query and under a second for a cold one; we have not measured it.
[AWS's guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-query.html), read 23 Dec 2026.
