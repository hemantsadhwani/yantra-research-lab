"""Does a model earn its place as the one who picks the next study?

    python -m eval.chooser_check                       # fixed, rule, model on 300 unseen goals; free
    AWS_PROFILE=agentic python -m eval.chooser_check --llm   # + the large model on the first 60; about $1.50

Each goal has six markets: three hide the same pattern, three are noise. Every chooser gets the same
goals, the same 12 studies and the same engine; only the choice differs. Practice goals (tuning,
training) are 10000-10999. Test goals are used once.

The pass mark, written before the run. A model earns its place when it
  1. finds at least 15% more real patterns per 1,000 trials than the best rule,
  2. approves at most 2% of the noise markets, and
  3. gives honest probabilities: over all its picks, said and happened differ by at most 5 points.
The result is published either way.

This is the second test. The first (goals 20000-20199, results/chooser_check_2026-12-23_first.json)
had "no more noise than the rule" as its second condition. The decision model failed it by one market,
23 against 22. The same run showed that every chooser approved 3 to 4% of noise markets, because
one-look studies met too low a bar. So the bar was raised (loop.LEAST_LOOKS), the model was trained
again on practice goals, and condition 2 became the absolute 2% limit. Test goals now start at 30000.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from research_programme.choosers import BestRule, Chooser, FixedOrder, LargeModel
from research_programme.decision_model import DecisionModel
from research_programme.loop import Programme, new_engine, start
from research_programme.store import History, Store
from research_programme.worlds import MARKETS, REAL, is_real, world

FIRST_GOAL, GOALS, LLM_GOALS = 30000, 300, 60
FREE: dict[str, type] = {"fixed order": FixedOrder, "best rule": BestRule, "decision model": DecisionModel}
MORE_FOUND, MAX_NOISE, HONEST_WITHIN = 1.15, 0.02, 0.05


def run_goal(seed: int, chooser: Chooser) -> dict:
    """One chooser on one goal: what it found, what it cost, and what it said about its chances."""
    goal, store = world(seed), Store()
    start(store, "check", goal)
    began = time.perf_counter()
    history: History = Programme(store, "check", chooser, new_engine()).run()
    approved = [lesson.market for lesson in history.lessons if lesson.approved]
    said = [[idea.proposal.probability, int(study.approved)]
            for idea, study in zip(history.ideas, history.studies, strict=True) if idea.proposal.probability is not None]
    return {"goal": seed, "real": sum(is_real(goal, market) for market in approved),
            "noise": sum(not is_real(goal, market) for market in approved), "trials": history.trials,
            "usd": history.usd, "fallbacks": sum(idea.chosen_by == "fallback" for idea in history.ideas),
            "said": said, "seconds": round(time.perf_counter() - began, 1)}


def run_free(seed: int) -> dict[str, dict]:
    """The three choosers that cost nothing, on one goal."""
    return {name: run_goal(seed, kind()) for name, kind in FREE.items()}


def per_thousand(rows: list[dict]) -> float:
    """Real patterns found per 1,000 trials."""
    return 1000 * sum(row["real"] for row in rows) / sum(row["trials"] for row in rows)


def ratio_range(rows: list[dict], rule: list[dict], draws: int = 2000) -> list[float]:
    """The 95% range of "times as many as the rule", by drawing the goals again and again."""
    rng = random.Random(0)
    ratios = []
    for _ in range(draws):
        picks = [rng.randrange(len(rows)) for _ in rows]
        ratios.append(per_thousand([rows[i] for i in picks]) / per_thousand([rule[i] for i in picks]))
    ratios.sort()
    return [round(ratios[int(draws * share)], 2) for share in (0.025, 0.975)]


def summarise(rows: list[dict], rule: list[dict]) -> dict:
    """One chooser's line in the table, and whether it earns its place."""
    said = [pair for row in rows for pair in row["said"]]
    ratio = per_thousand(rows) / per_thousand(rule)
    noise = sum(row["noise"] for row in rows) / (len(rows) * (MARKETS - REAL))
    line = {"goals": len(rows), "real_per_goal": round(sum(row["real"] for row in rows) / len(rows), 2),
            "noise_markets_approved": round(noise, 4), "real_per_1000_trials": round(per_thousand(rows), 2),
            "times_the_rule": round(ratio, 2), "range_95": ratio_range(rows, rule),
            "usd_per_goal": round(sum(row["usd"] for row in rows) / len(rows), 4),
            "fallbacks": sum(row["fallbacks"] for row in rows)}
    if said:
        line["said"] = round(sum(chance for chance, _ in said) / len(said), 3)
        line["happened"] = round(sum(result for _, result in said) / len(said), 3)
        line["earns_its_place"] = (ratio >= MORE_FOUND and noise <= MAX_NOISE
                                   and abs(line["said"] - line["happened"]) <= HONEST_WITHIN)
    return line


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--llm", action="store_true")
    parser.add_argument("--practice", action="store_true", help="practice goals 10900+, printed only")
    parser.add_argument("--workers", type=int, default=12)
    options = parser.parse_args()
    first, count = (10900, 60) if options.practice else (FIRST_GOAL, GOALS)
    seeds = list(range(first, first + count))
    with ProcessPoolExecutor(options.workers) as pool:
        free = list(pool.map(run_free, seeds, chunksize=2))
    results = {name: [row[name] for row in free] for name in FREE}
    summary = {name: summarise(rows, results["best rule"]) for name, rows in results.items()}
    if options.llm:
        with ThreadPoolExecutor(options.workers) as pool:
            rows = list(pool.map(lambda seed: run_goal(seed, LargeModel()), seeds[:LLM_GOALS]))
        results["large model"] = rows
        for name in ("best rule", "decision model", "large model"):
            summary[f"{name}, first {len(rows)} goals"] = summarise(
                results[name][:len(rows)], results["best rule"][:len(rows)])
    for name, line in summary.items():
        print(name, json.dumps(line))
    if not options.practice:
        date = dt.datetime.now(dt.UTC).date().isoformat()
        path = Path("results") / f"chooser_check_{date}{'_llm' if options.llm else ''}_second.json"
        path.write_text(json.dumps({"date": date, "summary": summary, "goals": results}, indent=1), encoding="utf-8")
        print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
