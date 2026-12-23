"""The decision model: a small logistic regression that says how likely an idea is to survive.

It is the "fast model that returns a probability". It reads the same lessons as the rule, turns an
idea into seventeen numbers, and answers in milliseconds with no model call and no cost. The weights
come from ``python -m research_programme.train`` and are plain JSON, so anyone can read them.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

from quant_engine.templates import TEMPLATES
from research_programme import blocks
from research_programme.choosers import Choice, Context, Evidence, evidence, winners
from research_programme.schemas import Lesson, Proposal

WEIGHTS = Path(__file__).with_name("decision_model.json")
FEATURES = ("one", "estimate", "evidence", "estimate_x_evidence", "best_similar_margin", "best_on_market",
            "tries_on_market", "market_untouched", "similar_approved", "bar", "calm_or_stormy", "trend_side",
            "special_exit", "continuation", "reversal", "family_won", "other_family_won")


def best_margin(lessons: list[Lesson]) -> float:
    """The best margin among these lessons, or a neutral -0.5 when there are none."""
    return max((lesson.margin for lesson in lessons if lesson.margin is not None), default=-0.5)


def features(context: Context, proposal: Proposal, found: Evidence) -> list[float]:
    """One idea as numbers, in the order of FEATURES. Only things a chooser may know."""
    lessons = context.history.lessons
    here = [lesson for lesson in lessons if lesson.market == proposal.market]
    alike = [lesson for lesson in lessons
             if lesson.entry == proposal.entry and lesson.condition == proposal.condition]
    style = TEMPLATES[proposal.entry].style
    approved = [lesson for lesson in alike if lesson.approved]
    own, others = winners(lessons, proposal)
    return [1.0, found.estimate, math.log1p(found.weight), found.estimate * math.log1p(found.weight),
            best_margin(alike), best_margin(here), len(here) / 5, float(not here), min(len(approved), 2) / 2,
            context.bars[proposal.market], float(proposal.condition in ("calm", "stormy")),
            float(proposal.condition in ("uptrend", "downtrend")), float(proposal.exit != "own"),
            float(style == "continuation"), float(style == "reversal"), float(own > 0), float(others > own)]


def probability(weights: Sequence[float], row: Sequence[float]) -> float:
    """The logistic function of the weighted sum."""
    total = sum(weight * value for weight, value in zip(weights, row, strict=True))
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, total))))


class DecisionModel:
    """Picks the idea with the best probability of surviving for its cost in trials."""

    name = "decision model"
    failure_usd = 0.0
    THRIFT = 1.0        # 0 ignores the cost, 1 divides the probability by the trials

    def __init__(self, path: Path = WEIGHTS) -> None:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if tuple(saved["weights"]) != FEATURES:
            raise ValueError("the saved weights do not match FEATURES; train again")
        self.weights = list(saved["weights"].values())

    def choose(self, context: Context) -> Choice:
        best, best_worth = context.allowed[0], -1.0
        for proposal in context.allowed:
            found = evidence(context.history.lessons, proposal)
            chance = probability(self.weights, features(context, proposal, found))
            worth = chance / blocks.trials(proposal) ** self.THRIFT
            if worth > best_worth:
                best_worth = worth
                best = proposal.model_copy(update={
                    "because": found.lessons, "probability": round(chance, 3),
                    "reason": f"{chance:.0%} chance to survive, the best for its cost of {len(context.allowed)} ideas"})
        return Choice(best)
