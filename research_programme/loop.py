"""The loop: go on? -> choose -> study -> learn -> go on?

``advance`` does exactly the next missing step, from the records alone, and writes one record. So a
run killed at any point continues where it stopped. It runs from the command line today. One state per step in AWS Step
Functions is planned (stage 5), not built.

Code owns every limit: studies, trials, money, time, patience, and which markets are still open.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from research_bench import tools
from research_bench.agents import OfflineAgents
from research_bench.decision import decision_record
from research_bench.engine import Engine, LocalEngine
from research_bench.graph import build, focused_state
from research_bench.luck import LuckLedger
from research_programme import blocks
from research_programme.choosers import Choice, Chooser, Context
from research_programme.schemas import (
    Decision,
    Extension,
    Goal,
    Idea,
    Lesson,
    Proposal,
    Stop,
    Study,
)
from research_programme.store import History, Store

log = logging.getLogger(__name__)
CHOICE_RESERVE_USD = 0.01      # kept back for one choice, so the last one cannot pass the money limit
REGIMES = {"vix<15": "calm", "vix>25": "stormy", "uptrend": "uptrend", "downtrend": "downtrend"}
LEAST_LOOKS = 3                # every market is judged as if it had 3 looks already (ADR-0017)
ATTEMPTS = 2                   # a chooser gets one retry, then code takes the first allowed idea


def new_engine(luck: LuckLedger | None = None) -> LocalEngine:
    """The engine a programme must use: its bar never starts lower than after LEAST_LOOKS looks."""
    return LocalEngine(luck, least_looks=LEAST_LOOKS)


def start(store: Store, name: str, goal: Goal, now: float | None = None) -> bool:
    """Record a new programme. False when the name is taken; its goal cannot be replaced."""
    started = time.time() if now is None else now
    return store.add(name, goal.model_copy(update={"started_at": started}))


def extend(store: Store, name: str, extension: Extension, now: float | None = None) -> bool:
    """A person answers the last stop. False when the run is not stopped, or was already answered."""
    history = History(store, name)
    if history.stop is None or extension.number != len(history.stops):
        return False
    answered = time.time() if now is None else now
    return store.add(name, extension.model_copy(update={"at": answered}), extension.number)


def decide(store: Store, name: str, number: int, answer: dict) -> bool:
    """A person approves or rejects one surviving study. False when it is not waiting for a decision."""
    if number not in {study.number for study in History(store, name).waiting}:
        return False
    return store.add(name, Decision(number=number, **decision_record(answer)), number)


def dry_studies(lessons: list[Lesson]) -> int:
    """How many studies in a row brought nothing new: no approval and no better margin."""
    best, dry = float("-inf"), 0
    for lesson in lessons:
        margin = float("-inf") if lesson.margin is None else lesson.margin
        learned = lesson.approved or margin > best
        dry = 0 if learned else dry + 1
        best = max(best, margin)
    return dry


def refusal(proposal: Proposal, context: Context) -> str:
    """Why code turns a proposal down, or "" to accept it."""
    if proposal.market not in context.bars:
        return f"{proposal.market} is not an open market"
    if blocks.key(proposal) not in {blocks.key(allowed) for allowed in context.allowed}:
        return f"{'/'.join(blocks.key(proposal))} was tried already or costs too many trials"
    numbers = {lesson.number for lesson in context.history.lessons}
    if not set(proposal.because) <= numbers:
        return f"because names lessons that do not exist: {sorted(set(proposal.because) - numbers)}"
    return ""


@dataclass
class Programme:
    """One programme and the parts it runs with."""

    store: Store
    name: str
    chooser: Chooser
    engine: Engine = field(default_factory=new_engine)
    clock: Callable[[], float] = time.time

    @cached_property
    def study_graph(self) -> Any:
        """The bench's study graph. One is enough: each study's name travels in its state."""
        return build(OfflineAgents(), engine=self.engine)

    def run(self) -> History:
        """Every step until a stop rule fires."""
        while self.advance() != "stopped":
            pass
        return History(self.store, self.name)

    def advance(self) -> str:
        """The next missing step. Returns what was done, or "stopped"."""
        history = History(self.store, self.name)
        if history.stop:
            return "stopped"
        done = len(history.lessons)
        if len(history.studies) > done:
            self.store.add(self.name, self.learn(history.ideas[done], history.studies[done]), done + 1)
            return "learned"
        if len(history.ideas) > done:
            self.store.add(self.name, self.study(history, history.ideas[done]), done + 1)
            return "studied"
        context = self.context(history)
        reason = self.reason_to_stop(history, context)
        if reason:
            stop = Stop(reason=reason, studies=done, trials=history.trials, usd=history.usd, at=self.clock())
            self.store.add(self.name, stop, len(history.stops) + 1)
            return "stopped"
        self.store.add(self.name, self.choose(context, done + 1), done + 1)
        return "chose"

    # ---------- the steps ----------
    def context(self, history: History) -> Context:
        """What is open and affordable now. Read from the engine, so other programmes' looks count too."""
        bars = {}
        for market, source in history.goal.markets.items():
            protocol = self.engine.protocol(source, 0)
            if protocol["holdout_available"]:
                bars[market] = protocol["required_next"]
        tried = {blocks.key(idea.proposal) for idea in history.ideas}
        left = history.goal.max_trials - history.trials
        allowed = [proposal for proposal in blocks.all_proposals(tuple(bars))
                   if blocks.key(proposal) not in tried and blocks.trials(proposal) <= left]
        return Context(history, bars, allowed)

    def reason_to_stop(self, history: History, context: Context) -> str:
        """The first limit that is reached, or "" to go on."""
        goal = history.goal
        if len(history.studies) >= goal.max_studies:
            return "study limit reached"
        if goal.max_usd - history.usd < CHOICE_RESERVE_USD:
            return "money limit reached"
        if self.clock() - goal.started_at - history.waited >= 60 * goal.max_minutes:
            return "time limit reached"
        if not context.bars:
            return "every market's locked data is used"
        if not context.allowed:
            return "no study left that fits the trial limit"
        since_extended = history.stops[-1].studies if history.stops else 0
        if dry_studies(history.lessons[since_extended:]) >= goal.patience:
            return f"nothing new in {goal.patience} studies"
        return ""

    def choose(self, context: Context, number: int) -> Idea:
        """Ask the chooser, check the answer, and fall back to the first allowed idea if it keeps failing."""
        refused: list[str] = []
        usd = 0.0
        for _ in range(ATTEMPTS):
            try:
                choice = self.chooser.choose(Context(context.history, context.bars, context.allowed, refused))
            except Exception as error:  # noqa: BLE001 - any model or provider failure is one refused attempt
                log.warning("chooser failed: %s", error)
                usd += self.chooser.failure_usd
                refused.append(f"{type(error).__name__}: {str(error)[:160]}")
                continue
            usd += choice.usd
            problem = refusal(choice.proposal, context)
            if not problem:
                return Idea(number=number, proposal=choice.proposal, chosen_by=self.chooser.name, refused=refused, usd=usd)
            refused.append(problem)
        fallback = Choice(context.allowed[0])
        return Idea(number=number, proposal=fallback.proposal, chosen_by="fallback", refused=refused, usd=usd)

    def study(self, history: History, idea: Idea) -> Study:
        """Run the study graph on exactly this idea. Repeating it after a crash costs no extra look."""
        proposal, source = idea.proposal, history.goal.markets[idea.proposal.market]
        name = f"{self.name}-{idea.number}"
        state = focused_state(blocks.words(proposal), source,
                              {"template": proposal.entry, "params": blocks.params(proposal)},
                              blocks.catalogue(), self.engine.protocol(source, 0)["text"], name)
        out = self.study_graph.invoke(state, {"recursion_limit": 40})
        families, verdict = out["ledger"]["families"], out["verdict"]
        best = families[0] if families else {}
        regimes = self.engine.diagnostics(source, best)["by_regime"] if best else {}
        return Study(number=idea.number, approved=verdict["decision"] == "promote?", verdict=verdict["reason"],
                     score=tools.score(best) if best else None, bar=verdict["required_oos_sharpe"],
                     positive_folds=best.get("positive_folds", 0), trials=out["ledger"]["trials"],
                     holdout_sharpe=(out.get("holdout") or {}).get("sharpe"), regimes={name: regimes[bucket]["sharpe"] for bucket, name in REGIMES.items() if bucket in regimes})

    def learn(self, idea: Idea, study: Study) -> Lesson:
        """The lesson, facts and sentence, by code."""
        proposal = idea.proposal
        margin = None if study.score is None else round(study.score - study.bar, 3)
        result = "survived every test" if study.approved else study.verdict
        return Lesson(number=idea.number, market=proposal.market, entry=proposal.entry, condition=proposal.condition,
                      exit=proposal.exit, approved=study.approved, score=study.score, margin=margin,
                      calm=study.regimes.get("calm"), stormy=study.regimes.get("stormy"),
                      uptrend=study.regimes.get("uptrend"), downtrend=study.regimes.get("downtrend"),
                      note=f"{blocks.words(proposal)} Result: {result}.")
