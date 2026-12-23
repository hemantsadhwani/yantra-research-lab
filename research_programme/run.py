"""Run a research programme from the command line.

    python -m research_programme.run start night1 --by "Your Name" --world 20000
    python -m research_programme.run continue night1                 # after a crash, or an extension
    python -m research_programme.run show night1
    python -m research_programme.run decide night1 --study 3 --choice approve --by "Your Name" --reason "why"
    python -m research_programme.run extend night1 --by "Your Name" --reason "why" --studies 5

Choosers: ``--chooser rule`` (default), ``model`` (the trained decision model), ``fixed``, or ``llm``
(needs AWS_PROFILE and Bedrock). Records live in ``.cache/programmes.sqlite``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from research_bench.engine import LocalEngine
from research_bench.luck import LuckLedger
from research_programme.choosers import BestRule, Chooser, FixedOrder, LargeModel
from research_programme.decision_model import DecisionModel
from research_programme.loop import Programme, decide, extend, start
from research_programme.report import morning_report
from research_programme.schemas import Extension
from research_programme.store import History, Store
from research_programme.worlds import world

RECORDS, LUCK = Path(".cache") / "programmes.sqlite", Path(".cache") / "luck.sqlite"
CHOOSERS: dict[str, type] = {"rule": BestRule, "model": DecisionModel, "fixed": FixedOrder, "llm": LargeModel}


def parse(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=["start", "continue", "show", "decide", "extend"])
    parser.add_argument("name")
    parser.add_argument("--by", default="", help="who signs")
    parser.add_argument("--reason", default="")
    parser.add_argument("--world", type=int, default=20000, help="which made-up goal to start")
    parser.add_argument("--studies", type=int, default=10, help="study limit, or how many more with extend")
    parser.add_argument("--study", type=int, help="which study to decide on")
    parser.add_argument("--choice", choices=["approve", "reject"])
    parser.add_argument("--chooser", choices=sorted(CHOOSERS), default="rule")
    return parser.parse_args(arguments)


def act(options: argparse.Namespace, store: Store) -> str:
    """Do what a person asked before the loop runs. Returns a problem, or ""."""
    if options.action == "start":
        goal = world(options.world, options.studies).model_copy(update={"max_usd": 0.20, "patience": 6})
        signed = type(goal).model_validate({**goal.model_dump(), "signed_by": options.by})
        return "" if start(store, options.name, signed) else f"{options.name} already exists"
    if options.action == "extend":
        number = len(History(store, options.name).stops)
        more = Extension(number=number, by=options.by, reason=options.reason, more_studies=options.studies)
        return "" if extend(store, options.name, more) else "nothing to extend: the run is not stopped"
    if options.action == "decide":
        answer = {"choice": options.choice, "by": options.by, "reason": options.reason}
        return "" if decide(store, options.name, options.study, answer) else "that study is not waiting"
    return ""


def main(arguments: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    options, store = parse(arguments), Store(RECORDS)
    try:
        problem = act(options, store)
    except ValueError as error:
        problem = f"refused: {error}"
    if problem:
        print(problem)
        return 1
    if options.action in ("start", "continue", "extend"):
        chooser: Chooser = CHOOSERS[options.chooser]()
        Programme(store, options.name, chooser, LocalEngine(LuckLedger(LUCK))).run()
    print(morning_report(History(store, options.name)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
