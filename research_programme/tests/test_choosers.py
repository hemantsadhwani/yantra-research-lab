"""The choosers: they learn from lessons, and the large model never sees what a market hides."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from research_bench.engine import LocalEngine
from research_programme import blocks
from research_programme.choosers import BestRule, Context, LargeModel, evidence
from research_programme.decision_model import FEATURES, features, probability
from research_programme.loop import Programme, start
from research_programme.report import morning_report
from research_programme.schemas import Lesson, Proposal
from research_programme.store import History, Store
from research_programme.train import fit
from research_programme.worlds import is_real, world


def lesson(number: int, market: str, entry: str, condition: str = "any", **facts) -> Lesson:
    known = {"score": 0.1, "margin": -0.4, "calm": 0.0, "stormy": 0.0, "uptrend": 0.0, "downtrend": 0.0, **facts}
    return Lesson(number=number, market=market, entry=entry, condition=condition, exit="own",
                  approved=known["margin"] > 0, note="", **known)


def context(*lessons: Lesson) -> Context:
    store = Store()
    start(store, "p", world(20000))
    for item in lessons:
        store.add("p", item, item.number)
    markets = ["market 1", "market 2", "market 3"]
    return Context(History(store, "p"), dict.fromkeys(markets, 0.5), list(blocks.all_proposals(tuple(markets))))


def test_a_result_that_differs_by_regime_leads_to_that_condition() -> None:
    choice = BestRule().choose(context(lesson(1, "market 1", "rsi_reversion", score=0.4, calm=2.4, stormy=-0.8)))
    assert choice.proposal.entry in ("rsi_reversion", "bollinger_reversion")      # a dip entry, the cheaper may win
    assert choice.proposal.condition == "calm"
    assert choice.proposal.because == [1]


def test_evidence_counts_the_same_market_more_and_ignores_other_styles() -> None:
    lessons = [lesson(1, "market 1", "ema_cross", score=1.0)]
    here = evidence(lessons, Proposal(market="market 1", entry="ema_cross"))
    there = evidence(lessons, Proposal(market="market 2", entry="ema_cross"))
    other = evidence(lessons, Proposal(market="market 1", entry="rsi_reversion"))
    assert here.estimate > there.estimate > 0 and other.lessons == []


def test_a_goal_hides_three_real_markets_and_never_says_which() -> None:
    goal = world(20000)
    assert sum(is_real(goal, market) for market in goal.markets) == 3
    sent = LargeModel.brief(context(lesson(1, "market 1", "ema_cross")))
    assert not any(word in sent for word in ("synthetic", "noise", "meanrev", "trend_calm"))


def test_the_large_model_runs_a_programme_and_its_cost_is_counted() -> None:
    class FakeProvider:
        def complete(self, *, system, messages, max_tokens, schema):
            facts = json.loads(messages[0]["content"])
            entry = list(facts["entries"])[len(facts["lessons"])]
            market = next(iter(facts["open_markets_and_their_bar"]))
            return SimpleNamespace(parsed=schema(market=market, entry=entry, probability=0.3), cost_usd=0.002)

    store = Store()
    start(store, "p", world(20000, studies=3))
    history = Programme(store, "p", LargeModel(FakeProvider()), LocalEngine()).run()
    assert [idea.chosen_by for idea in history.ideas] == ["large model"] * 3 and history.usd == pytest.approx(0.006)
    report = morning_report(history)
    assert "Chance given: 30%" in report and "Studies 3/3" in report


def test_the_decision_model_learns_a_simple_rule_and_gives_a_probability() -> None:
    size = len(FEATURES)
    rows = [([1.0, value / 10] + [0.0] * (size - 2), int(value > 5)) for value in range(11)] * 5
    weights = fit(rows)
    low, high = (probability(weights, [1.0, value] + [0.0] * (size - 2)) for value in (0.1, 0.9))
    assert 0 < low < 0.3 and 0.7 < high < 1


def test_features_match_their_names() -> None:
    facts = context(lesson(1, "market 1", "ema_cross"))
    proposal = Proposal(market="market 2", entry="ema_cross", condition="calm", exit="stop")
    row = dict(zip(FEATURES, features(facts, proposal, evidence(facts.history.lessons, proposal)), strict=True))
    assert row["market_untouched"] == 1 and row["calm_or_stormy"] == 1 and row["special_exit"] == 1
    assert row["continuation"] == 1 and row["bar"] == 0.5
