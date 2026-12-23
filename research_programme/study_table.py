"""Every possible study of a practice goal, computed once, so choosers can be tuned in seconds.

    python -m research_programme.study_table --first 10000 --goals 150     # -> .cache/study_table/

``TableEngine`` answers from the table and falls back to the real engine. The luck budget still
runs live, so a programme on the table behaves exactly like one on the engine (tested).
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from pathlib import Path

from research_bench import tools
from research_bench.engine import LocalEngine
from research_bench.luck import strategy_key
from research_programme import blocks
from research_programme.loop import LEAST_LOOKS
from research_programme.worlds import world

FOLDER = Path(".cache") / "study_table"


def compute(goal_seed: int, folder: Path = FOLDER) -> Path:
    """All 450 studies of one practice goal, saved as one JSON file. Skips a file that exists."""
    path = folder / f"{goal_seed}.json"
    if path.exists():
        return path
    goal, table = world(goal_seed), {}
    for proposal in blocks.all_proposals(tuple(goal.markets)):
        source = goal.markets[proposal.market]
        space, _ = tools.clamp(proposal.entry, blocks.params(proposal), blocks.catalogue())
        family = tools.run_family(source, proposal.entry, space, "F1", 1)
        holdout = tools.open_holdout(source, family) if family["passed_walk_forward"] else None
        table[f"{source} {strategy_key(proposal.entry, space)}"] = {
            "family": family, "diagnostics": tools.diagnostics(source, family), "holdout": holdout}
    tools.load.cache_clear()
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(table), encoding="utf-8")
    return path


class TableEngine(LocalEngine):
    """The real engine, with the slow answers looked up."""

    def __init__(self, goal_seed: int, folder: Path = FOLDER) -> None:
        super().__init__(least_looks=LEAST_LOOKS)
        self.table = json.loads((folder / f"{goal_seed}.json").read_text(encoding="utf-8"))

    @lru_cache(maxsize=16)  # noqa: B019 - one engine lives for one short replay
    def dataset_card(self, source: str) -> dict:
        return super().dataset_card(source)

    def row(self, source: str, template: str, space: dict) -> dict:
        return self.table.get(f"{source} {strategy_key(template, space)}", {})

    def run_family(self, source: str, template: str, space: dict, fid: str, round_no: int) -> dict:
        row = self.row(source, template, space)
        if not row:
            return super().run_family(source, template, space, fid, round_no)
        self.luck.record_look(source, template, space)
        return {**row["family"], "id": fid, "round": round_no}

    def diagnostics(self, source: str, family: dict) -> dict:
        row = self.row(source, family["template"], family["space"])
        return row["diagnostics"] if row else super().diagnostics(source, family)

    def open_holdout(self, source: str, family: dict, study: str) -> dict:
        row = self.row(source, family["template"], family["space"])
        if not row.get("holdout"):
            return super().open_holdout(source, family, study)
        self.luck.claim_holdout(source, study, strategy_key(family["template"], family["space"]))
        return row["holdout"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--first", type=int, default=10000)
    parser.add_argument("--goals", type=int, default=150)
    parser.add_argument("--workers", type=int, default=11)
    options = parser.parse_args()
    seeds = range(options.first, options.first + options.goals)
    with ProcessPoolExecutor(options.workers) as pool:
        print(len(list(pool.map(partial(compute, folder=FOLDER), seeds))), "goals ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
