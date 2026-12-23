"""Who picks the next study. Four choosers behind one method: ``choose(context) -> Choice``.

    FixedOrder      simple ideas first, one market after another; learns nothing (the baseline)
    BestRule        a hand-written score over the lessons (the bar a model has to beat)
    DecisionModel   a small trained model that gives a probability (decision_model.py)
    LargeModel      an LLM reads the lessons and composes an idea

A chooser only proposes. The loop checks every proposal, and no chooser can change a limit.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Protocol

from quant_engine.templates import TEMPLATES
from research_programme import blocks
from research_programme.schemas import Lesson, Proposal
from research_programme.store import History


@dataclass(frozen=True)
class Context:
    """All a chooser may know: the records, the bar each open market would set, and what is still allowed."""

    history: History
    bars: dict[str, float]            # open market -> the bar after one more look
    allowed: list[Proposal]           # open market, not tried yet, affordable
    refused: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Choice:
    proposal: Proposal
    usd: float = 0.0


class Chooser(Protocol):
    name: str
    failure_usd: float        # what a failed call is charged, because its real cost is unknown

    def choose(self, context: Context) -> Choice: ...


class FixedOrder:
    """The first idea nobody has tried."""

    name = "fixed order"
    failure_usd = 0.0

    def choose(self, context: Context) -> Choice:
        return Choice(context.allowed[0])


# ---------- what the lessons say about an idea ----------
UNSEEN_PULL = 0.25         # how strongly an idea without evidence is pulled towards zero
REGIME_DISCOUNT = 0.3      # a regime's Sharpe is in-sample and covers only part of the days


def lesson_value(lesson: Lesson, condition: str) -> float | None:
    """What a lesson says about its entry under a condition: its own score, or its result in that regime."""
    if lesson.condition == condition:
        return lesson.score
    if lesson.condition != "any" or condition == "any":
        return None
    regime = getattr(lesson, condition)
    return None if regime is None else REGIME_DISCOUNT * regime


def similarity(lesson: Lesson, proposal: Proposal) -> float:
    """How much a lesson counts for an idea: same entry beats same style, same market beats another."""
    if lesson.entry == proposal.entry:
        weight = 1.0
    elif TEMPLATES[lesson.entry].style == TEMPLATES[proposal.entry].style:
        weight = 0.6
    else:
        return 0.0
    return weight if lesson.market == proposal.market else 0.5 * weight


def winners(lessons: list[Lesson], proposal: Proposal) -> tuple[int, int]:
    """How many approvals went to the idea's own family of entries, and how many to other families."""
    styles = [TEMPLATES[lesson.entry].style for lesson in lessons if lesson.approved]
    own = styles.count(TEMPLATES[proposal.entry].style)
    return own, len(styles) - own


@dataclass(frozen=True)
class Evidence:
    """The lessons that speak about one idea, added up."""

    estimate: float
    weight: float
    lessons: list[int]


def evidence(lessons: list[Lesson], proposal: Proposal) -> Evidence:
    """The weighted average of what similar lessons say, pulled to zero when there are few."""
    total, weight, used = 0.0, 0.0, []
    for lesson in lessons:
        value, counts = lesson_value(lesson, proposal.condition), similarity(lesson, proposal)
        if value is None or not counts:
            continue
        total += counts * value
        weight += counts
        used.append((counts, lesson.number))
    strongest = [number for _, number in sorted(used, reverse=True)[:3]]
    return Evidence(total / (weight + UNSEEN_PULL), weight, sorted(strongest))


class BestRule:
    """The idea with the best expected score above its market's bar. It is curious about the unknown,
    tires of a market that keeps failing, stays with a family that won, and minds the cost. Tuned on practice goals 10000-10149 only."""

    name = "best rule"
    failure_usd = 0.0
    CURIOSITY = 0.8
    TIRED = 0.1
    EXTRA_BLOCK_COST = 0.15
    LOYAL = 0.5
    TRIAL_PRICE = 0.2

    def value(self, context: Context, proposal: Proposal, found: Evidence) -> float:
        """Expected margin over the bar, adjusted by the rule's habits."""
        lessons = context.history.lessons
        studies_here = sum(lesson.market == proposal.market for lesson in lessons)
        own, others = winners(lessons, proposal)
        return (found.estimate + self.CURIOSITY / (1 + found.weight) - self.TIRED * studies_here
                - self.LOYAL * (others > own) - self.TRIAL_PRICE * math.log(blocks.trials(proposal))
                - self.EXTRA_BLOCK_COST * (proposal.exit != "own") - context.bars[proposal.market])

    def choose(self, context: Context) -> Choice:
        best, best_value = context.allowed[0], float("-inf")
        for proposal in context.allowed:
            found = evidence(context.history.lessons, proposal)
            value = self.value(context, proposal, found)
            if value > best_value:
                reason = f"similar lessons expect a score of {found.estimate:.2f}" if found.lessons else "not tried yet"
                best = proposal.model_copy(update={"because": found.lessons, "reason": reason})
                best_value = value
        return Choice(best)


SYSTEM = (
    "You run a research programme on daily market data. Pick the ONE study to run next. Some markets hide a "
    "real pattern, others are pure noise, and markets in one programme often share the same pattern. There "
    "are two opposite families: trend entries (ema_cross, donchian_breakout) and dip entries (rsi_reversion, "
    "bollinger_reversion). Once one family has an approval, leave the other. Until then test both, on "
    "different markets. A pattern may work only in some conditions, so compare calm with stormy in the "
    "lessons; those numbers are optimistic, and small differences are luck. Each study on a market raises "
    "that market's bar, so move on after two weak results there. When a study is approved, try the same entry "
    "and condition on the other open markets first. Success is approvals per trial spent, so prefer the "
    "cheaper entry when two look alike. In 'because', list the numbers of the lessons you used. In "
    "'probability', give your honest chance that this study is approved: most studies fail, about one in ten "
    "passes without evidence. Use only the listed markets and blocks. Never repeat anything in already_tried."
)


class LargeModel:
    """An LLM composes the next idea from the lessons. Provider: any with ``complete(..., schema=)``."""

    name = "large model"
    failure_usd = 0.005

    def __init__(self, provider: Any = None, model: str = "deepseek.v3.2") -> None:
        if provider is None:
            from llm_gateway.router import get_provider
            provider = get_provider("converse", model)
        self.provider = provider

    @staticmethod
    def brief(context: Context) -> str:
        """The model's whole input: facts and choices, no chat history."""
        history = context.history
        lessons = [lesson.model_dump(exclude={"note"}) for lesson in history.lessons]
        return json.dumps({
            "goal": history.goal.text,
            "studies_left": history.goal.max_studies - len(history.studies),
            "trials_left": history.goal.max_trials - history.trials,
            "open_markets_and_their_bar": context.bars,
            "entries": {entry: {"what": what, "trials": blocks.block_trials(entry, "any", "own")}
                        for entry, what in blocks.ENTRY_WORDS.items()}, "conditions": list(blocks.CONDITIONS), "exits": list(blocks.EXITS),
            "lessons": lessons, "already_tried": ["/".join(blocks.key(idea.proposal)) for idea in history.ideas],
            "refused_just_now": context.refused})

    def choose(self, context: Context) -> Choice:
        reply = self.provider.complete(
            system=SYSTEM, messages=[{"role": "user", "content": self.brief(context)}], max_tokens=500, schema=Proposal)
        return Choice(reply.parsed, reply.cost_usd)
