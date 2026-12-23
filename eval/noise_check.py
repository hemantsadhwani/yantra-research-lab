"""Large noise check: how often does a pure-noise market get a wrong approval?

    python -m eval.noise_check --calibration    # markets 3000+, for setting the bar -> .cache/
    python -m eval.noise_check                  # the gate, markets 5000+            -> results/

Twenty markets (eval/planted_benchmark.py) are too few to see a 2% error. This check runs the
bench with rule-based agents (no model, no cost) on 300 noise markets and 200 with a real pattern.
Each market gets the same four ideas, in an order that depends on its seed. The four studies share
one luck budget, as they would for a researcher who keeps trying (research_bench/luck.py).

The gate, written before the run: at most 2% of noise markets approved, at least 70% of real
patterns found. The result is published either way.
"""

from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from research_bench import tools
from research_bench.agents import OfflineAgents
from research_bench.engine import LocalEngine
from research_bench.graph import build, new_state

IDEAS = ("Ride sustained trends", "Buy short-term oversold dips", "Buy pullbacks in an uptrend",
         "Try whatever works")
ORDERS = list(itertools.permutations(IDEAS))
CALIBRATION_START, GATE_START = 3000, 5000
MARKETS = {"noise": 300, "trend": 100, "meanrev": 100}
MAX_NOISE_APPROVED, MIN_PATTERNS_FOUND = 0.02, 0.70


def run_study(engine: LocalEngine, idea: str, source: str, name: str) -> dict:
    """One study's verdict and what it spent."""
    graph = build(OfflineAgents(), engine=engine, study=name)
    out = graph.invoke(new_state(idea, source, mode="benchmark"), {"recursion_limit": 80})
    holdout = out.get("holdout") or {}
    return {"idea": idea, "approved": out["verdict"]["decision"] == "promote?",
            "required_oos_sharpe": out["verdict"]["required_oos_sharpe"],
            "holdout_sharpe": holdout.get("sharpe"), "trials": out["ledger"]["trials"]}


def run_market(market: tuple[str, int]) -> dict:
    """All four ideas on one market, sharing one luck budget."""
    kind, seed = market
    source, engine = f"synthetic:{kind}:{seed}", LocalEngine()
    ideas = ORDERS[seed % len(ORDERS)]
    studies = [run_study(engine, idea, source, f"study-{number}") for number, idea in enumerate(ideas, 1)]
    tools.load.cache_clear()
    return {"kind": kind, "seed": seed, "approved": any(study["approved"] for study in studies), "studies": studies}


def summarise(markets: list[dict]) -> dict:
    """The two rates of the gate, and whether both pass."""
    noise = [market["approved"] for market in markets if market["kind"] == "noise"]
    real = [market["approved"] for market in markets if market["kind"] != "noise"]
    noise_rate, found_rate = sum(noise) / len(noise), sum(real) / len(real)
    return {"noise_approved": f"{sum(noise)}/{len(noise)}", "noise_rate": round(noise_rate, 4),
            "patterns_found": f"{sum(real)}/{len(real)}", "found_rate": round(found_rate, 4),
            "trials": sum(study["trials"] for market in markets for study in market["studies"]),
            "passed": noise_rate <= MAX_NOISE_APPROVED and found_rate >= MIN_PATTERNS_FOUND}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--calibration", action="store_true", help="markets 3000+, written to .cache/")
    parser.add_argument("--workers", type=int, default=10)
    options = parser.parse_args()
    start = CALIBRATION_START if options.calibration else GATE_START
    markets = [(kind, start + number) for kind, count in MARKETS.items() for number in range(count)]
    began = time.perf_counter()
    with ProcessPoolExecutor(options.workers) as pool:
        results = list(pool.map(run_market, markets, chunksize=5))
    summary = summarise(results)
    record = {"what": (__doc__ or "").splitlines()[0], "date": dt.datetime.now(dt.UTC).date().isoformat(),
              "first_market": start, "first_look_bar": tools.FIRST_LOOK_BAR,
              "look_penalty": tools.LOOK_PENALTY, "summary": summary, "markets": results}
    folder = Path(".cache") if options.calibration else Path("results")
    folder.mkdir(exist_ok=True)
    name = "noise_check_calibration" if options.calibration else f"noise_check_{record['date']}"
    (folder / f"{name}.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(json.dumps(summary), f"{time.perf_counter() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
