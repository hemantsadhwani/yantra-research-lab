# Roadmap

What is in the tree today, and what is designed but deliberately not built yet. Every "Built" row
names the file that implements it and one command that proves it. The "Phase 2" rows are design
only. They used to be empty placeholder directories (`chatbot/`, `api/`, `infra/`, `ops/`,
`slm_regime_classifier/`); those were removed so the tree only holds code that runs. Their design
notes are collected here and in [architecture/](architecture/). `slm_regime_classifier/` is back
since WP12, holding only runnable code: a CPU LoRA kata on the layout labels, not the regime classifier.

## Built

| Capability | Where | Proof |
|---|---|---|
| Stdlib research loop: propose, backtest, evaluate, rank, remember, iterate. Zero dependencies | `research_lab/supervisor.py`, `research_lab/run.py` | `python -m research_lab.run` |
| LangGraph arm: the same loop as a `StateGraph`, with a SQLite checkpoint and a real human interrupt before promotion | `research_lab/graph.py`, `research_lab/run_graph.py` | `python -m research_lab.run_graph`, then `python -m research_lab.run_graph --resume <thread> --decision approve` |
| MCP server + client: backtests over MCP stdio, byte-identical to the in-process engine | `mcp_server/server.py`, `research_lab/mcp_client.py` | `python -m research_lab.run --engine mcp` / `pytest research_lab/tests/test_mcp.py` |
| Provider gateway: Anthropic / Bedrock / Ollama behind one interface, schema-validated output | `llm_gateway/` | `LLM_PROVIDER=ollama python -m research_lab.run --use-llm` / `pytest llm_gateway/tests` |
| Context-engineering study: three context constructions measured against each other | `research_lab/experiments/context_study.py`, [`results/`](results/README.md) | `python -m research_lab.experiments.context_study --include-heuristic` |
| Persistent 3-layer memory: episodic, semantic, procedural over one SQLite file; learned priors; promotions human-only (`CHECK` constraint) | `research_lab/memory_store.py`, `research_lab/embeddings.py` | `make demo-memory` (run 2 reads `priors from 1 prior run`) / `pytest research_lab/tests/test_memory_store.py` |
| LLM-as-judge, veto only: may downgrade `promote?` to `hold`, never re-score, re-rank, upgrade or promote; gate shows the best surviving candidate | `research_lab/agents/judge.py`, `eval/datasets/judge_golden.jsonl` | `python -m research_lab.run_graph --judge` / `pytest research_lab/tests/test_judge.py` / `make judge-eval` (needs a key) |
| Enforced budget: USD and LLM-call caps on both arms, checked before every call; per-node Logfire spans on the graph arm | `research_lab/budget.py`, `research_lab/observability.py` | `python -m research_lab.run --max-usd 0.02` / `pytest research_lab/tests/test_budget.py` |
| CI tiers: `core` (no extras), `agents`, `ingestion`, `web`, `infra`, `eval-gate` on both arms | `.github/workflows/ci.yml`, `eval/run_gate.py` | `python -m eval.run_gate --arm both` |
| Evals: agent-loop regression gate, luck check on 500 markets, eight attack ideas | `eval/` | `python -m eval.run_gate --arm both` / `python -m eval.noise_check` / `python -m eval.attack_check` |
| MLflow tracking of eval runs (`run_gate`, `judge_eval`), opt-in via `MLFLOW_TRACKING_URI`; no-op and never imported otherwise. Runs only; model registry not used | `eval/mlflow_tracking.py`, [`results/mlflow_2026-09-30.md`](results/mlflow_2026-09-30.md) | `MLFLOW_TRACKING_URI=file:./.mlruns python -m eval.run_gate --arm both && make mlflow-ui` / `pytest tests/test_mlflow_tracking.py` |
| Page layout router: `text` / `table-heavy` / `figure-heavy` / `scanned` / `mixed` per page, routing flags (scanned to OCR, figure-heavy to vision). Three backends behind one `LayoutClassifier` protocol: `rules` (default, offline), `slm` (Ollama via `llm_gateway`), `frontier` (Haiku 4.5), strict Pydantic verdict, no silent fallback. Free teacher labels from the parser. Nothing acts on the flags today | `ingestion/layout_router.py`, `ingestion/layout_labels.py`, [ADR-0012](docs/adr/0012-slm-cascade.md) | `pytest ingestion/tests/test_layout.py` |
| Layout-router eval: rules vs slm vs frontier in one table (accuracy vs labels, agreement with frontier, cost per 1,000 pages, p50/p95 ms). `--fake` scripts the model rows; the rules row is real (0.99 on 215 real parsed pages, where always-`text` gets 0.83). Real slm and frontier rows not run | `eval/layout_eval.py`, [`results/layout_2026-09-30.md`](results/layout_2026-09-30.md) | `make layout-eval` (CI job `ingestion`) |
| CPU LoRA distillation kata: SmolLM2-135M-Instruct learns the layout labels from the feature line (300 examples, 25-min cap). Held-out 60: base 0.00, tuned 0.87 with class-balanced batches (majority baseline 0.57, rules 0.92). GPU QLoRA on 7,506 real pages, split by paper: locked test 0.978 vs 0.787 majority; `layout-classifier` v2 is the MLflow `@champion` (store in S3) | `slm_regime_classifier/distill_layout.py`, [`adapter_card.md`](slm_regime_classifier/adapter_card.md), [`results/distill_2026-09-30.md`](results/distill_2026-09-30.md) | `make distill-layout` (needs `.[slm]`; not in CI) |
| Console on S3 + CloudFront: a live study, saved studies, a scorecard, the daily backtest record | `web/`, `bench_service/`, `infra/console/`, `infra/track_record/` | https://d5m79jfuo76r4.cloudfront.net |

Removed 23 Dec 2026: the RAG chatbot, its evals, the document pipeline, and the Docker and Kubernetes files. All of it is in the [history](https://github.com/hemantsadhwani/yantra-research-lab/tree/75049ee).

## Phase 2: designed, not built

| Capability | Design notes | Design doc |
|---|---|---|
| Auth + RBAC (Clerk or Cognito) | v1 is fully public on purpose. v2 adds sign-in, per-tenant isolation (one user never sees another's data) and role-scoped retrieval for the chatbot | [ADR-0006](docs/adr/0006-auth-rbac.md), [architecture/04](architecture/04-guardrails-rbac.md) |
| Retail portal + API gateway | FastAPI service for registration, simulated-capital allocation, multi-tenant portfolio state and research-run triggers. Paper / simulated only, no real money | [architecture/05](architecture/05-frontend-product.md), [ADR-0006](docs/adr/0006-auth-rbac.md) |
| A2A agent card | Expose the research loop as an agent that other agents can discover and call | not yet written |
| Model routing by task difficulty | Send cheap tasks to a small model and hard ones to a frontier model. Built for one closed-set task (page layout: code, then SLM, then frontier, ADR-0012); the judge, the quality gate and the proposer still use one model each | [architecture/07](architecture/07-model-routing-finetune.md) |
| SLM regime classifier: distill, QLoRA, serve, eval-gate | Not built. What exists is the pipeline shape on a task with free labels: CPU LoRA on the layout labels (`slm_regime_classifier/distill_layout.py`). A frontier model labels a historical corpus into an SFT set (distill). A 4-bit Qwen SLM is QLoRA fine-tuned on it (finetune) and served via vLLM/Ollama at under 50 ms (serve). CI blocks a model that drifts outside tolerance of its teacher (eval-gate). The point is knowing where fine-tuning pays: the *intraday* gate needs cheap, low-latency, no-egress inference; the *daily* gate stays on the frontier API because fine-tuning would not amortize. Fine-tune to distill for cost, latency and compliance, not to add knowledge | [architecture/07](architecture/07-model-routing-finetune.md) |
| Walk-forward validation | Out-of-sample windows for every promoted variant, so a variant has to hold up on data it was not tuned on | not yet written |
| Postgres checkpointer | Swap the LangGraph SQLite checkpointer for Postgres so paused threads survive across hosts | not yet written |
| LiteLLM proxy | A central proxy in front of `llm_gateway/` for keys, spend tracking and fallbacks across services | [architecture/07](architecture/07-model-routing-finetune.md) |
| Fargate + IaC environments | CDK or Terraform for ECS Fargate (agents + API), S3 + CloudFront, Cognito, CloudWatch. `dev` and `prod` are environments, not branches: CI promotes the same artifact from dev to prod and only env config differs. The CI `deploy-prod` job (Fly.io, environment-gated, enabled by the `ENABLE_FLY_DEPLOY` repo variable) is the interim deploy path | [ADR-0004](docs/adr/0004-monorepo-and-environment-promotion.md), [architecture/08](architecture/08-deployment-aws.md) |
| Observability beyond Logfire | Tracing on an OpenTelemetry backbone that fans out to LangSmith (agent trajectories), Langfuse (self-hosted, for compliance), a FinOps cost meter and a drift monitor | [architecture/06](architecture/06-observability.md) |
