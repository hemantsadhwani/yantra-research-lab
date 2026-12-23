# eval/ — the evaluation harness (CI eval-gate)

Evaluation is where most RAG/agent systems quietly regress, so it's gated in CI (not optional).

- **`run_gate.py`** *(live)* — agent-loop regression: the research loop must still discover a
  variant that **beats the baseline** (`promote?`), else CI blocks the dev→prod promotion.
- **`noise_check.py`** — how often luck is approved, on 500 made-up markets.
- **`chooser_check.py`** — who picks the next study best: a rule, a small model or a large one.
- **`attack_check.py`** — eight hostile ideas against the real models (about $0.07).
- **`layout_eval.py`** — page layout routers side by side (`--fake` runs offline).

Same backtest-parity discipline the trading bot uses, applied to the pipeline itself.
</content>
