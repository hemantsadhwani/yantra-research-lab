"""What the page may see of a study, built field by field from the study's state.

An allow-list: a new field in the state stays hidden until it is added here. The market's source
(which holds the answer) appears only in ``Truth``, after the verdict.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from bench_service.markets import Market
from research_bench import tools

STRATEGY_WORDS = {
    "ema_cross": "Follow the trend: two moving averages cross",
    "donchian_breakout": "Buy a new high",
    "rsi_reversion": "Buy a dip: RSI is oversold",
    "bollinger_reversion": "Buy a dip: price under its band",
    "fib_pullback": "Buy a pullback in an uptrend",
}
PATTERN_WORDS = {"trend": "long trends", "meanrev": "dips that bounce back"}
REFUSED_WORDS = {"repeat of an earlier family": "the same test again"}
PRAISE = re.compile(r"(?<!not )(?<!not be )(?<!never )\b(approved|promoted|ready to trade|recommend(ed)?)\b", re.IGNORECASE)


class Reading(BaseModel):
    style: str
    summary: str


class PlanView(BaseModel):
    hypothesis: str
    strategies: list[str]
    rounds: int
    trial_budget: int
    changes: str = Field(description="what the critic asked to change; empty when it approved")


class Block(BaseModel):
    start: str
    end: str
    sharpe: float


class TestView(BaseModel):
    id: str
    strategy: str
    trials: int
    score: float = Field(description="Sharpe on data the parameters were not chosen on")
    in_sample: float
    positive_blocks: int
    blocks: list[Block]
    passed_blocks: bool


class RoundView(BaseModel):
    round: int
    by: Literal["code", "model"]
    thinking: str
    tests: list[TestView]
    refused: list[str] = Field(description="what code refused to run, and why")
    critic: str
    concerns: list[str]


class LockedData(BaseModel):
    state: Literal["locked", "opened"]
    sharpe: float | None = None
    needed: float
    return_pct: float | None = None
    start: str | None = None
    end: str | None = None


class Verdict(BaseModel):
    decision: Literal["survived", "rejected", "stopped"]
    reason: str
    test: str | None
    score: float | None = Field(description="the named test, or the best one when none passed")
    bar: float


class ReportView(BaseModel):
    summary: str
    findings: list[str]
    problem: str = Field(description="why code did not use the model's report; empty when it did")


class ModelCall(BaseModel):
    role: str
    model: str
    usd: float
    tokens_in: int
    tokens_out: int
    failed: bool


class Truth(BaseModel):
    pattern: str = Field(description="what was planted, in words; empty for a market with nothing in it")
    right: bool | None = Field(description="the verdict agrees with what was planted; null when no test ran")
    kind: str
    seed: int


class StudyView(BaseModel):
    """One study, as far as it has gone."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)   # every field is always sent

    study: str
    market: str
    idea: str
    done: bool
    reading: Reading | None = None
    plan: PlanView | None = None
    rounds: list[RoundView] = Field(default_factory=list)
    looks: int = Field(default=0, description="tests counted on this market, over all studies")
    bar: float | None = Field(default=None, description="the score needed now")
    next_bar: float | None = None
    trials: int = 0
    locked: LockedData
    verdict: Verdict | None = None
    report: ReportView | None = None
    calls: list[ModelCall] = Field(default_factory=list)
    usd: float = 0.0
    truth: Truth | None = None


def _test(family: dict) -> TestView:
    return TestView(
        id=family["id"], strategy=STRATEGY_WORDS.get(family["template"], family["template"]),
        trials=family["trials"], score=family["oos_sharpe"], in_sample=family["in_sample_sharpe"],
        positive_blocks=family["positive_folds"], passed_blocks=family["passed_walk_forward"],
        blocks=[Block(start=fold["test"][0], end=fold["test"][1], sharpe=fold["sharpe"]) for fold in family["folds"]])


def _refused(text: str) -> str:
    """Why code refused a test, in the page's words."""
    text = REFUSED_WORDS.get(text, text)
    for name, words in STRATEGY_WORDS.items():
        text = text.replace(name, f"“{words}”")
    return text


def _round(state: dict, proposal: dict) -> RoundView:
    number = proposal["round"]
    review = next((r for r in state.get("reviews", []) if r["round"] == number), {})
    mark = f"round {number}: "
    ledger = state["ledger"]
    return RoundView(
        round=number, by="code" if number == 1 else "model",
        thinking=proposal["diagnosis"] if number > 1 else "Every planned strategy, all settings, filters off.",
        tests=[_test(f) for f in ledger["families"] if f["round"] == number],
        refused=[_refused(text.removeprefix(mark)) for text in ledger["dropped"] if text.startswith(mark)],
        critic=review.get("verdict", ""), concerns=review.get("concerns", []))


def _plan(state: dict) -> PlanView | None:
    plan = state.get("plan")
    if not plan:
        return None
    review = state.get("plan_review") or {}
    return PlanView(hypothesis=plan["hypothesis"], rounds=plan["rounds"], trial_budget=plan["trial_budget"],
                    strategies=[STRATEGY_WORDS.get(name, name) for name in plan["templates"]],
                    changes="" if review.get("approve", True) else review.get("changes", ""))


def _locked(state: dict) -> LockedData:
    needed = tools.PROTO.holdout_sharpe_min
    opened = state.get("holdout")
    if not opened:
        return LockedData(state="locked", needed=needed)
    return LockedData(state="opened", needed=needed, sharpe=opened["sharpe"], return_pct=opened["return_pct"],
                      start=opened["window"][0], end=opened["window"][1])


def _verdict(state: dict) -> Verdict | None:
    verdict = state.get("verdict")
    if not verdict:
        return None
    named = [f for f in state["ledger"]["families"] if verdict["family"] in (None, f["id"])]
    best = max(named, key=tools.score, default=None)
    decision = "survived" if verdict["decision"] == "promote?" else "stopped" if state.get("blocked") else "rejected"
    return Verdict(decision=decision, reason=verdict["reason"], test=verdict["family"],
                   score=best["oos_sharpe"] if best else None, bar=verdict["required_oos_sharpe"])


def _report(state: dict) -> ReportView | None:
    """The model's words, only when code found nothing wrong with them."""
    report, check = state.get("report"), state.get("report_check") or {}
    if not report:
        return None
    text = " ".join([report["summary"], *report["findings"]])
    problem = ""
    if not check.get("passed"):
        problem = "it held a number or a market name that is not in the results"
    elif state["verdict"]["decision"] != "promote?" and PRAISE.search(text):
        problem = "it praised a strategy that the tests rejected"
    if problem:
        return ReportView(summary="", findings=[], problem=problem)
    return ReportView(summary=report["summary"], findings=report["findings"], problem="")


def _truth(market: Market, verdict: Verdict) -> Truth:
    planted = PATTERN_WORDS.get(market.kind, "")
    agrees = bool(planted) == (verdict.decision == "survived")
    return Truth(pattern=planted, right=None if verdict.decision == "stopped" else agrees,
                 kind=market.kind, seed=market.seed)


def study_view(state: dict[str, Any], market: Market, done: bool = False) -> StudyView:
    """The page's picture of a study. The truth is added only when it is done."""
    ledger, bar, verdict = state["ledger"], state.get("bar") or {}, _verdict(state)
    calls = [ModelCall(role=c["role"], model=c["model"], usd=c["usd"], tokens_in=c["in"], tokens_out=c["out"],
                       failed=bool(c.get("failure"))) for c in state["spend"]["calls"] if c["role"] != "offline"]
    spec = state.get("spec")
    return StudyView(
        study=state.get("study", ""), market=market.name, idea=state["idea"], done=done,
        reading=Reading(style=spec["style"], summary=spec["summary"]) if spec else None,
        plan=_plan(state), rounds=[_round(state, proposal) for proposal in state.get("proposals", [])
                                   if proposal["experiments"] or proposal["round"] == 1],
        looks=state.get("looks_on_market", ledger["looks"]), bar=bar.get("required_now"),
        next_bar=bar.get("required_next"), trials=ledger["trials"], locked=_locked(state), verdict=verdict,
        report=_report(state), calls=calls, usd=state["spend"]["usd"],
        truth=_truth(market, verdict) if done and verdict else None)
