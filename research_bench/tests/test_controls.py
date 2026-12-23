"""The controls around a study: bad data and a twice-refused plan stop it before any trial, a
decision must be signed, and the report names the market that was really tested."""

from __future__ import annotations

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from research_bench import checker, tools
from research_bench.agents import OfflineAgents
from research_bench.engine import LocalEngine
from research_bench.graph import build, new_state
from research_bench.schemas import PlanReview, Report

MARKET = "synthetic:meanrev:1006"
IDEA = "Buy short-term oversold dips"
SIGNED = {"choice": "approve", "by": "A Person", "reason": "passed both tests"}


def benchmark_study(agents: object, engine: LocalEngine | None = None) -> dict:
    return build(agents, engine=engine).invoke(new_state(IDEA, MARKET, mode="benchmark"), {"recursion_limit": 60})


def test_a_failed_data_check_stops_the_study_before_any_trial() -> None:
    class BadData(LocalEngine):
        def dataset_card(self, source: str) -> dict:
            return {**super().dataset_card(source), "passed": False}

    out = benchmark_study(OfflineAgents(), BadData())
    assert out["verdict"]["decision"] == "reject" and "data checks failed" in out["verdict"]["reason"]
    assert out["ledger"]["trials"] == 0 and "holdout" not in out


def test_a_plan_refused_twice_stops_the_study_before_any_trial() -> None:
    class Refuses(OfflineAgents):
        def review_plan(self, state):
            return PlanReview(approve=False, changes="tests another idea"), self.NONE

    out = benchmark_study(Refuses())
    assert out["plan_revisions"] == 2 and "plan refused twice" in out["verdict"]["reason"]
    assert out["ledger"]["trials"] == 0


def paused_study() -> tuple[object, dict]:
    graph = build(OfflineAgents(), checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "signed"}, "recursion_limit": 60}
    paused = graph.invoke(new_state(IDEA, MARKET), config)
    assert paused["__interrupt__"][0].value["verdict"]["decision"] == "promote?"
    return graph, config


def test_a_signed_decision_records_who_why_and_when() -> None:
    graph, config = paused_study()
    record = graph.invoke(Command(resume=SIGNED), config)["human"]
    assert {key: record[key] for key in SIGNED} == SIGNED and record["at"].endswith("+00:00")


@pytest.mark.parametrize("answer", ["approve", {**SIGNED, "by": " "}, {**SIGNED, "reason": ""}, {**SIGNED, "choice": "maybe"}])
def test_an_unsigned_decision_is_refused_and_the_study_stays_paused(answer: object) -> None:
    graph, config = paused_study()
    still_paused = graph.invoke(Command(resume=answer), config)
    assert still_paused["__interrupt__"][0].value["refused"] and "human" not in still_paused
    assert graph.invoke(Command(resume=SIGNED), config)["human"]["choice"] == "approve"


def test_the_report_title_names_the_market_and_a_wrong_market_is_flagged() -> None:
    class Misnames(OfflineAgents):
        def report(self, state, facts, fix=None):
            return Report(title="NIFTY 50 study", summary="Dips on Nifty worked.", findings=[], verdict="v"), self.NONE

    config = {"configurable": {"thread_id": "names"}, "recursion_limit": 60}
    out = build(Misnames(), checkpointer=MemorySaver()).invoke(new_state(IDEA, MARKET), config)
    assert out["report"]["title"] == f"{IDEA}: tested on synthetic market 1006"
    assert out["report_check"] == {"unsupported_numbers": [], "wrong_market": ["NIFTY"], "passed": False}
    assert checker.wrong_market("Dips on NIFTY 50 worked.", "NIFTY50+VIX") == []


def test_market_names_never_give_the_answer_away() -> None:
    assert tools.market_name("synthetic:noise:7") == "synthetic market 7"
    assert tools.market_name("NIFTY50+VIX") == "NIFTY 50 with India VIX"
