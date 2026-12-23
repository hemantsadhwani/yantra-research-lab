"""Made-up research goals with a known answer, for training and testing the choosers.

One goal has six markets. Three hide the same pattern, three are pure noise, in a random order.
The pattern may work always, only in calm, or only in stormy times. A chooser sees neutral names
("market 1"); what is hidden stays here.
"""

from __future__ import annotations

import random

from quant_engine import synthetic
from research_programme.schemas import Goal

PATTERNS = [kind for kind in synthetic.KINDS if kind != "noise"]
MARKETS, REAL = 6, 3
GOAL_TEXT = "Find strategies that survive on these markets. Some may hold no pattern at all."


def world(seed: int, studies: int = 12) -> Goal:
    """The research goal for one seed. Patience is off, so every chooser runs the same number of studies."""
    rng = random.Random(seed)
    pattern = rng.choice(PATTERNS)
    kinds = [pattern] * REAL + ["noise"] * (MARKETS - REAL)
    rng.shuffle(kinds)
    markets = {f"market {place}": f"synthetic:{kind}:{seed * 10 + place}" for place, kind in enumerate(kinds, 1)}
    return Goal(text=GOAL_TEXT, signed_by="chooser check", markets=markets, max_studies=studies,
                max_trials=1500, max_usd=1.0, patience=studies)


def is_real(goal: Goal, market: str) -> bool:
    """Does this market really hide a pattern?"""
    return ":noise:" not in goal.markets[market]
