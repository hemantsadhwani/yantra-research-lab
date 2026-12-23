# yantra-research-lab

Agentic research workflow for quant strategy research (one agent system: model roles under a
code supervisor; not called multi-agent since 15 Dec 2026). The roles propose strategy
variants → backtest each → judge on risk-adjusted returns → rank → remember what worked →
iterate for a fixed iteration count, with a human-approval gate before anything promotes.

This repo is a **public, reproducible showcase** of the orchestration layer of a private
trading system. It is also the flagship project on Hemant's resume and gets discussed in
interviews, so **accuracy matters more than polish** — see "Claims discipline" below.

## Commands

```bash
make install        # pip install -e '.[dev]'  — needed before pytest works
make demo           # stdlib arm: one research session (5 iterations x 6 variants)
make demo-graph     # LangGraph arm: same session, pauses at the human gate; then `make resume THREAD=... DECISION=approve`
                    # killed mid-run? `python -m research_lab.run_graph --resume <thread>` continues from the last checkpoint
make demo-mcp       # LangGraph arm over the MCP server (--engine mcp)
make demo-memory    # two graph runs over one SQLite memory; run 2 reads "priors from 1 prior run"
make demo-budget    # LLM graph run capped at $0.02; stops with "stopped: budget" (needs .[llm] + ANTHROPIC_API_KEY)
make judge-eval     # LLM judge vs 12 golden cases, pass >= 9/12 (needs a provider key; not in CI)
make demo-llm       # stdlib arm with the LLM proposer          (needs .[llm] + a provider: LLM_PROVIDER=)
make demo-bedrock   # LLM proposer via Claude on AWS Bedrock    (needs AWS creds + model access)
make context-study  # measure 3 context constructions          (needs .[llm] + API key, costs cents)
make test           # pytest
make gate           # eval-gate, stdlib arm (CI runs `python -m eval.run_gate --arm both`)
make lint           # ruff check .
make demo-faiss     # chatbot retrieval with VECTOR_BACKEND=faiss (exact cosine, on-disk index; Qdrant stays the default)
make ragas-eval     # RAGAS-style chatbot eval (faithfulness, relevancy, context precision/recall); --fake in CI, --provider anthropic for real
make layout-eval    # layout router: rules vs slm vs frontier, one table (--fake; rules row real, model rows scripted)
make distill-layout # CPU LoRA on SmolLM2-135M to emit layout labels (needs .[slm]; 25-min cap; not in CI)
make mlflow-ui      # browse eval runs logged when MLFLOW_TRACKING_URI is set (opt-in; file store under .mlruns/)
make docker-up      # backend + frontend with Compose (`--profile private` adds Ollama)
make k8s-up         # local kind cluster + ingress + both images + kustomize apply; then `make k8s-smoke`
```

Tier-1 core has **zero dependencies** — it runs on the stdlib, so `python -m research_lab.run`
works on a fresh clone. **Keep it that way.** The LLM proposer (`--use-llm`) is strictly opt-in:
the default path must never need an API key, a network call, or an installed SDK, because
"clone it and it reproduces" is a load-bearing property of this repo, not a convenience. Optional extras (`agents`, `llm`, `mcp`, `rag`, `ops`, `dev`, and `slm`, which is kept out of `all`) are
declared in `pyproject.toml` and installed per service.

(Windows only: prefix commands with `PYTHONIOENCODING=utf-8`; the report prints `→` and `⏸`.)

## The core design idea: one contract, two engines

The real strategies — `nifty-weekday`, `nifty-expiry`, `sensex-expiry` — appear here **by name
only**, as synthetic stand-ins behind a single MCP contract:

```
run_backtest(params, strategy) -> metrics
```

The *same* agent loop drives either engine: the public toy engine in `synthetic_engine/`, or
the private production strategies served behind the identical contract. Only the innermost
entry/exit logic is proprietary. **The IP is protected by the contract boundary, not by
obfuscation** — which is exactly why this repo stays fully readable and reproducible.

When changing anything near that boundary, preserve it: no real parameter values, no live
market data, no production entry/exit logic in this repo. See ADR-0001 and ADR-0002.

## Two proposers behind one method

`Proposer.propose(n, memory)` has two implementations: a deterministic memory-guided heuristic
(the default) and a structured Claude call (`use_llm=True`). Everything downstream — the
supervisor, the schemas, `verify.py`, the evaluator, the HITL gate — is identical either way.
That is deliberate and it is the ADR-0003 demonstration; **don't let the LLM path leak into the
loop.** If a change to the LLM proposer requires touching the supervisor, the seam has broken.

Two rules when working on it:
- **Never trust the model's output.** Proposals are clamped into `PARAM_SPACE` and still pass
  through `verify_variant`. Unusable output falls back to the heuristic *and increments
  `llm_failures`* — a degraded run must never look like a clean one.
- **Don't delete the deterministic path** to "simplify". It is the offline story and the control
  arm of the context study.

`research_lab/experiments/context_study.py` measures three context constructions against the
same loop. Its results live in `results/` — read `results/README.md` for what the numbers do and
do not support before quoting them anywhere.

## Layout

```
research_lab/          supervisor.py (stdlib loop, the spec) · graph.py + run_graph.py (LangGraph arm:
                       SQLite checkpoint, human interrupt, resume) · memory.py (in-process) ·
                       memory_store.py (SQLite: episodic / semantic / procedural) · embeddings.py ·
                       budget.py (USD / call cap, both arms) · observability.py (Logfire spans, graph arm) ·
                       mcp_client.py · schemas.py (dataclasses) · schemas_llm.py (Pydantic, LLM I/O only) ·
                       verify.py · run.py
research_bench/        the research bench (LangGraph): graph.py (the study) · agents.py (six model roles + rule-based
                       stand-ins) · tools.py · engine.py (LocalEngine | MCPEngine) · mcp_server.py · luck.py
                       (looks and holdout per market) · decision.py (signed human decision) · checker.py · ledger_ft/
research_programme/    the outer loop: a signed goal -> choose -> study -> learn -> go on. loop.py (steps, limits) ·
                       store.py (write-once records) · choosers.py (fixed, rule, large model) · decision_model.py +
                       train.py (small model with a probability) · blocks.py (what an idea is made of) · worlds.py
                       (made-up goals) · report.py (morning report) · run.py (start, continue, decide, extend)
bench_service/         the console's service (FastAPI, Lambda): markets.py (hidden markets) · spend.py + luck.py (caps and
                       looks as conditional writes) · table.py (DynamoDB or memory) · stream.py (AG-UI) · view.py (the
                       allow-list of what a visitor may see) · contract.py (writes web/openapi.json)
web/                   the console: Vite, React, TypeScript on console-kit (packed in web/vendor from agentic-analytics;
                       edit the kit there, raise its version, pack, install here; never copy a file)
infra/console/         Terraform 1.17.3 for the console's dev copy (package.py -> apply -> publish.sh)
quant_engine/          stdlib engine: templates, backtest, walk-forward + holdout, synthetic markets
research_lab/agents/   proposer.py, backtester.py (Backtester + MCPBacktester), evaluator.py,
                       judge.py (veto-only LLM judge), context.py
llm_gateway/           one provider interface: Anthropic direct · Claude on Bedrock · Ollama (LLM_PROVIDER=)
synthetic_engine/      engine.py — public toy backtest engine (zero IP)
mcp_server/            server.py — MCP tools wrapping the engine (run_backtest, get_param_space, ...)
eval/                  run_gate.py (--arm stdlib|graph|both), redteam.py (--live), judge_eval.py, chatbot_books_eval.py,
                       layout_eval.py (--fake), planted_benchmark.py (20 markets), noise_check.py (500 markets, the luck gate),
                       chooser_check.py (who picks the next study), attack_check.py (hostile ideas, real models)
backend/               FastAPI RAG chatbot + guardrails + Logfire (retired 17 Nov 2026; removal pending)
ingestion/             LangGraph document-ingestion DAG (retired; cron off) · layout_router.py (page
                       layout: rules | slm | frontier, YANTRA_LAYOUT_BACKEND, default rules, advisory) ·
                       layout_labels.py (page features + free teacher labels)
slm_regime_classifier/ distill_layout.py: CPU LoRA kata on the layout labels (regime classifier itself not built)
frontend/              Next.js static export → S3 + CloudFront; frontend/Dockerfile for Compose / Kubernetes
deploy/                k8s/ kustomize manifests (probes, limits, HPA, Ingress) · kind/ local cluster (ADR-0011)
docs/                  architecture.md, DESIGN_LOG.md, adr/
architecture/          design docs 01–08 with honest "As built" sections
ROADMAP.md             Built (with the proving command) vs Phase 2 / designed-not-built
```

**Import boundary (enforced by `tests/test_smoke.py`, and by the CI `core` job, which installs no
extras):** optional SDKs are imported only in `graph.py` + `run_graph.py` (langgraph),
`mcp_client.py` (mcp, lazily), `schemas_llm.py` (pydantic), `embeddings.py` (fastembed, lazily on
first embed), `observability.py` (logfire, lazily; graph arm only) and `llm_gateway/*` (pydantic,
anthropic). `agents/proposer.py`, `agents/judge.py` and `run.py` reach `llm_gateway` / `schemas_llm`
only inside the LLM call or behind `--use-llm` / `--judge`. `run.py`, `supervisor.py`, `memory.py`,
`memory_store.py`, `budget.py`, `schemas.py`, `verify.py` and the heuristic proposer path import
none of langgraph / mcp / pydantic / anthropic / fastembed / logfire / opentelemetry at load time.

**Two arms, both eval-gated.** The stdlib supervisor and the LangGraph graph are individually deterministic
but produce different variant sequences for the same seed (the graph reseeds per iteration so a resumed run
reproduces). When quoting a number, say which arm produced it.

## Where the reasoning lives

Read these before re-deriving a decision — they record the trade-offs as they were made:

- `docs/DESIGN_LOG.md` — ongoing decision journal.
- `docs/adr/0001` public synthetic engine, private strategy stays verbal
- `docs/adr/0002` wrap the engine as MCP tools, not direct calls only
- `docs/adr/0003` bounded autonomy: workflow-shaped loop with agentic steps + HITL
- `docs/adr/0004` one monorepo for all tiers; dev/prod are environments, not repos
- `docs/adr/0005` public demo on a minimal-cost serverless stack; AWS is the business target
- `docs/adr/0006` auth & RBAC: none in v1; Clerk in v2
- `docs/adr/0007` LangGraph StateGraph is the primary arm; the stdlib supervisor stays the spec
- `docs/adr/0008` one `Provider` protocol (Anthropic / Bedrock / Ollama); thin adapter, not LiteLLM
- `docs/adr/0009` persistent memory over one SQLite file; promotions human-only
- `docs/adr/0010` evaluation ladder: verify → score → judge (veto only) → human; budget; leak rate
- `docs/adr/0011` app layer packaged for Kubernetes (Compose, kustomize, kind, CI image builds); (the Fly + Vercel demo was retired 17 Nov 2026)
- `docs/adr/0012` SLM cascade: code → SLM → frontier; SLMs decide and score, frontier writes; swap in at ≥ 95% agreement
- `docs/adr/0013` the research bench: models propose, code verifies, a person promotes
- `docs/adr/0014` luck budget: looks and the holdout are counted per market, across all studies
- `docs/adr/0015` the outer loop: write-once records, limits in code, three things a person signs
- `docs/adr/0017` who picks the next study: rule, decision model or large model, tested on unseen goals
- `docs/adr/0016` ideas are built from fixed blocks; the model never writes strategy code
- `docs/adr/0018` the public console uses made-up markets, the answer hidden until the verdict
- `docs/adr/0019` one console-kit package for this console and agentic-analytics
- `docs/adr/0020` the live study is real, inside caps the database enforces

## Deployment

**Since 17 Nov 2026 the site is on AWS:** https://d5m79jfuo76r4.cloudfront.net (S3 + CloudFront, `infra/track_record/`).
It is a Next.js static export with three routes:
- `/`
- `/research-lab/`: bench replays and the benchmark, from `frontend/public/data/bench.json`, written by `scripts/export_bench_replays.py`.
- `/track-record/`: a static page, `frontend/public/track-record/`. It reads `/data/track_record.json`, which the Lambda writes at 17:00 IST.

Publish with `AWS_PROFILE=agentic TF=<terraform.exe> bash frontend/deploy_aws.sh`. It never touches `data/track_record.json`. Terraform owns the bucket and distribution, plus a CloudFront Function that maps folder URLs to `index.html`. It does not own the page files.

Removed 17 Nov: `/chat`, `/ops`, `/pipeline`, `/strategies` and the Ask widget. The research-paper RAG is retired, and the ingest cron is off.

Retired 17 Nov 2026 (nothing of it bills any more):
- **Fly.io:** app `yantra-chatbot` destroyed; the account has no apps, Postgres, Redis or extensions. `backend/fly.toml` deleted.
- **Vercel:** `frontend/vercel.json` 301-redirects every old path to the CloudFront site. Delete the Vercel project once the old links have aged out.
- **Qdrant Cloud:** collection emptied; delete the cluster in the Qdrant console.
- **Ingestion:** cron removed from `.github/workflows/ingest.yml` (manual only); the `yantra-ingest` IAM key is inactive.
- The `backend/`, `ingestion/` and RAG eval code stays in the tree until the planned removal.

**The new console runs on a dev copy only (23 Dec 2026):** https://d2f2ga8c2lf0be.cloudfront.net, from `infra/console/` (state in S3,
key `yantra/dev/console.tfstate`). Deploy: `python infra/console/package.py`, then `terraform plan` + `apply` in `infra/console`,
then `bash infra/console/publish.sh`. Test it on the real system with
`cd web && BASE_URL=<url> npx playwright test --project=real` (about 2 US cents). Replacing the public site needs Hemant's yes.

## Claims discipline

This project is presented to recruiters and interviewers, so keep every public claim
verifiable against what the live endpoints actually return.

As of 2026-08-17, `/api/metrics` reported `queries_served: 1` all-time, p50 = p95 ≈ 20s (a
single cold-start sample), total cost $0.0038. It is genuinely deployed, traced and
observable — but it has **no real user traffic**.

So: call it a **"live app," never a "live product."** "Product" implies adoption, and the
`/ops` page an interviewer clicks is the very dashboard that shows one lifetime query. The
defensible claim is "deployed, reproducible, observable" — don't inflate past that, in the
README, the resume, or generated copy.

**Quote the arm and the test that proves it.** Any number or capability claim names which arm
produced it (stdlib supervisor or LangGraph graph; they explore different variant sequences for
the same seed) and the test or command that reproduces it, e.g. "graph arm, seed 3, best 36.5 vs
baseline 4.9: `python -m eval.run_gate --arm graph`". Anything not in code is written as "not built".

**Local runs can pollute the live metrics.** With `LOGFIRE_TOKEN` in `.env`, backend `pytest` and
`python -m eval.redteam --live` send spans to the production Logfire project, and `/api/metrics`
counts them as queries (on 2026-09-30 it read 100 queries at a 1 ms p50, mostly a local eval run).
Unset the token for local evals, and don't quote the all-time count as traffic.
