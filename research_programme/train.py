"""Train the decision model on practice goals.

    python -m research_programme.study_table          # once: every study of the practice goals
    python -m research_programme.train                # -> research_programme/decision_model.json

At every step of a practice programme, a sample of the ideas on the table is labelled: would this
study have been approved right now? The model learns from those labels only. It never sees which
markets are real. Goals 10000-10099 train it, 10100-10149 check it; test goals start at 20000.
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from research_bench import tools
from research_bench.luck import strategy_key
from research_programme import blocks
from research_programme.choosers import BestRule, Choice, Context, evidence
from research_programme.decision_model import (
    FEATURES,
    WEIGHTS,
    DecisionModel,
    features,
    probability,
)
from research_programme.loop import Programme, start
from research_programme.schemas import Proposal
from research_programme.store import Store
from research_programme.study_table import TableEngine
from research_programme.worlds import world

TRAIN, CHECK = range(10000, 10100), range(10100, 10150)
SAMPLE = 12             # ideas labelled at each step, besides the one that is chosen
RANDOM_SHARE = 0.4      # how often the practice run takes a random idea, to see more situations
RIDGE = 1.0             # keeps weights small
Row = tuple[list[float], int]


class Practice:
    """Runs a chooser with some random picks, and labels a sample of ideas at every step."""

    name = "practice"
    failure_usd = 0.0

    def __init__(self, goal_seed: int, engine: TableEngine, chooser: BestRule | DecisionModel) -> None:
        self.rng = random.Random(goal_seed)
        self.engine, self.chooser = engine, chooser
        self.rows: list[Row] = []

    def label(self, context: Context, proposal: Proposal) -> int:
        """1 when this study would be approved now: walk-forward, today's bar and the holdout."""
        source = context.history.goal.markets[proposal.market]
        space, _ = tools.clamp(proposal.entry, blocks.params(proposal), blocks.catalogue())
        row = self.engine.table[f"{source} {strategy_key(proposal.entry, space)}"]
        cleared = row["family"]["passed_walk_forward"] and tools.score(row["family"]) >= context.bars[proposal.market]
        return int(bool(cleared and row["holdout"]["passed"]))

    def choose(self, context: Context) -> Choice:
        chosen = Choice(self.rng.choice(context.allowed))
        if self.rng.random() >= RANDOM_SHARE:
            chosen = self.chooser.choose(context)
        sample = self.rng.sample(context.allowed, min(SAMPLE, len(context.allowed)))
        for proposal in [chosen.proposal, *sample]:
            found = evidence(context.history.lessons, proposal)
            self.rows.append((features(context, proposal, found), self.label(context, proposal)))
        return chosen


def practise(goal_seed: int, weights: Path | None) -> list[Row]:
    """The labelled ideas of one practice programme."""
    engine = TableEngine(goal_seed)
    practice = Practice(goal_seed, engine, DecisionModel(weights) if weights else BestRule())
    store = Store()
    start(store, "practice", world(goal_seed))
    Programme(store, "practice", practice, engine).run()
    return practice.rows


def solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """Solve a small linear system by elimination."""
    size = len(vector)
    rows = [[*line, value] for line, value in zip(matrix, vector, strict=True)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda line: abs(rows[line][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for line in range(column + 1, size):
            factor = rows[line][column] / rows[column][column]
            rows[line] = [a - factor * b for a, b in zip(rows[line], rows[column], strict=True)]
    answer = [0.0] * size
    for line in reversed(range(size)):
        known = sum(rows[line][column] * answer[column] for column in range(line + 1, size))
        answer[line] = (rows[line][size] - known) / rows[line][line]
    return answer


def fit(rows: list[Row], steps: int = 12) -> list[float]:
    """Logistic regression by Newton's method."""
    size = len(FEATURES)
    weights = [0.0] * size
    for _ in range(steps):
        slope = [-RIDGE * weight for weight in weights]
        curve = [[RIDGE if a == b else 0.0 for b in range(size)] for a in range(size)]
        for row, label in rows:
            chance = probability(weights, row)
            spread = chance * (1 - chance)
            for a in range(size):
                slope[a] += (label - chance) * row[a]
                for b in range(size):
                    curve[a][b] += spread * row[a] * row[b]
        weights = [weight + step for weight, step in zip(weights, solve(curve, slope), strict=True)]
    return weights


def reliability(weights: list[float], rows: list[Row]) -> list[dict]:
    """Said against happened: ideas grouped by the probability the model gave them."""
    edges = [0.0, 0.05, 0.1, 0.2, 0.4, 0.6, 1.01]
    scored = [(probability(weights, row), label) for row, label in rows]
    table = []
    for low, high in itertools.pairwise(edges):
        group = [(chance, label) for chance, label in scored if low <= chance < high]
        if group:
            table.append({"ideas": len(group), "said": round(sum(c for c, _ in group) / len(group), 3),
                          "happened": round(sum(label for _, label in group) / len(group), 3)})
    return table


def save(weights: list[float], rows: int, check: list[dict]) -> None:
    """Write the weights and how they were made."""
    record = {"trained_on": f"practice goals {TRAIN.start}-{TRAIN.stop - 1}, {rows} labelled ideas",
              "weights": {name: round(weight, 5) for name, weight in zip(FEATURES, weights, strict=True)},
              "check_on_other_goals": check}
    WEIGHTS.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workers", type=int, default=11)
    options = parser.parse_args()
    rows: list[Row] = []
    with ProcessPoolExecutor(options.workers) as pool:
        for weights_path in (None, WEIGHTS):       # first behind the rule, then behind the model itself
            batches = pool.map(practise, TRAIN, [weights_path] * len(TRAIN), chunksize=4)
            rows += [row for batch in batches for row in batch]
            weights = fit(rows)
            save(weights, len(rows), [])
        held_back = [row for batch in pool.map(practise, CHECK, [WEIGHTS] * len(CHECK), chunksize=4) for row in batch]
    check = reliability(weights, held_back)
    save(weights, len(rows), check)
    print(WEIGHTS.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
