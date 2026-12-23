# frontend/ — yantra-research-lab public web (v1)

The **"Signal Desk"** public frontend: a dark AI+quant terminal look (with a light theme) for the
autonomous strategy-research showcase. Built with **Next.js (App Router) + TypeScript + Tailwind CSS**.

> **ALL PAPER / SIMULATED — educational, not investment advice.** Strategy numbers are labeled
> backtest outputs (simulated fills, not live-executed); the research-lab run is from the public
> synthetic engine. No real funds are held, moved, or managed.

## Screens

| Route | What it is |
| --- | --- |
| `/` | The landing page |
| `/research-lab/` | Saved bench runs and the benchmark, from `public/data/bench.json` (`python scripts/export_bench_replays.py`) |
| `/track-record/` | The daily backtest record, a static page that reads `/data/track_record.json` |

The new console in `web/` replaces this site once it is published.

## Run locally

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

## Deploy (S3 + CloudFront)

`AWS_PROFILE=agentic TF=<terraform> bash frontend/deploy_aws.sh` builds the static export
(`STATIC_EXPORT=1`) and syncs it to the bucket behind CloudFront (`infra/track_record/`).
Vercel only serves `vercel.json` redirects to the AWS site since 17 Nov 2026.

## Theming

Dark-first. Respects `prefers-color-scheme` and offers a toggle (persisted to `localStorage`, applied
before paint to avoid a flash). Fully responsive with no horizontal body scroll.
