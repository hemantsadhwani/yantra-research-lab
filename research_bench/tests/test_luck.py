"""The luck budget: looks add up across studies, a repeat is free, and the holdout opens once."""

from __future__ import annotations

import pytest

from research_bench import tools
from research_bench.agents import OfflineAgents
from research_bench.engine import LocalEngine
from research_bench.graph import build, new_state
from research_bench.luck import HoldoutSealed, LuckLedger

MARKET = "synthetic:meanrev:1006"   # calibration seed; its pattern is approved by the offline rules
DIPS, TRENDS = "Buy short-term oversold dips", "Ride sustained trends"


def study(idea: str, engine: LocalEngine, name: str) -> dict:
    graph = build(OfflineAgents(), engine=engine, study=name)
    return graph.invoke(new_state(idea, MARKET, mode="benchmark"), {"recursion_limit": 60})


def test_looks_add_up_and_a_repeat_is_free() -> None:
    ledger = LuckLedger()
    ledger.record_look(MARKET, "ema_cross", {"fast": [5], "slow": [50]})
    ledger.record_look(MARKET, "ema_cross", {"slow": [50], "fast": [5]})
    assert ledger.looks(MARKET) == 1
    ledger.record_look(MARKET, "ema_cross", {"fast": [10], "slow": [50]})
    assert ledger.looks(MARKET) == 2 and ledger.looks("another market") == 0


def test_the_ledger_survives_a_restart(tmp_path) -> None:
    path = tmp_path / "luck.sqlite"
    first = LuckLedger(path)
    first.record_look(MARKET, "ema_cross", {"fast": [5]})
    first.claim_holdout(MARKET, "study-a", "F1")
    second = LuckLedger(path)
    assert second.looks(MARKET) == 1 and not second.holdout_available(MARKET)
    with pytest.raises(HoldoutSealed):
        second.claim_holdout(MARKET, "study-b", "F1")
    assert second.log(MARKET)["studies"][0]["study"] == "study-a"


def test_a_crashed_study_gets_the_same_opening_back_and_nobody_else_does() -> None:
    engine = LocalEngine()
    family = {"id": "F1", "template": "rsi_reversion", "space": tools.clamp("rsi_reversion", {})[0]}
    first = engine.open_holdout(MARKET, family, "s1")
    assert engine.open_holdout(MARKET, family, "s1") == first          # resumed after a crash
    other = {**family, "space": {**family["space"], "n": [2]}}
    for strategy, name in [(other, "s1"), (family, "s2")]:             # same name, new strategy; new name
        with pytest.raises(HoldoutSealed):
            engine.open_holdout(MARKET, strategy, name)
    assert engine.seal_log(MARKET)["openings"] == 1


def test_a_second_study_faces_a_higher_bar() -> None:
    engine = LocalEngine()
    first, second = study(TRENDS, engine, "s1"), study(DIPS, engine, "s2")
    alone = study(DIPS, LocalEngine(), "s3")
    assert second["verdict"]["required_oos_sharpe"] > alone["verdict"]["required_oos_sharpe"]
    assert second["bar"]["required_now"] == tools.required_oos_sharpe(
        first["ledger"]["looks"] + second["ledger"]["looks"])


def test_after_an_opening_no_later_study_can_be_approved_or_spend_trials() -> None:
    engine = LocalEngine()
    first = study(DIPS, engine, "s1")
    assert first["holdout"], "pick a market whose pattern reaches the holdout"
    again = study(DIPS, engine, "s2")
    assert again["verdict"]["decision"] == "reject" and "already opened" in again["verdict"]["reason"]
    assert again["ledger"]["trials"] == 0 and "holdout" not in again


def test_a_study_that_loses_the_race_for_the_opening_says_so() -> None:
    class Slow(LocalEngine):
        """Another study takes the opening while this one is at the bar."""

        def open_holdout(self, source, family, study):
            super().open_holdout(source, family, "the faster study")
            return super().open_holdout(source, family, study)

    out = study(DIPS, Slow(), "s1")
    assert out["verdict"]["decision"] == "reject" and "another study used" in out["verdict"]["reason"]
    assert out["ledger"]["trials"] > 0 and "holdout" not in out
