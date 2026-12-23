"""The bench, offline: the graph runs end to end, code clamps what agents propose, the looks bar
rises, the holdout opens at most once, the human gate interrupts, and report numbers are checked."""

from __future__ import annotations

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from llm_gateway.base import LOST_CALL_USD, ModelCallFailed
from research_bench import checker, tools
from research_bench.agents import OfflineAgents
from research_bench.graph import build, new_state, report_facts
from research_bench.schemas import Experiment, Report, RoundProposal, StrategySpec

SRC = "synthetic:meanrev:1003"   # a calibration seed, never a benchmark seed


def test_benchmark_mode_runs_to_a_verdict_without_a_human() -> None:
    out = build(OfflineAgents()).invoke(new_state("Buy short-term oversold dips", SRC, mode="benchmark"),
                                        {"recursion_limit": 60})
    assert out["verdict"]["decision"] in ("promote?", "reject") and out["stop_reason"]
    assert out["ledger"]["trials"] == sum(f["trials"] for f in out["ledger"]["families"])
    assert out["ledger"]["looks"] == len(out["ledger"]["families"]) and "report" not in out


def test_clamp_keeps_catalogue_values_and_reports_the_rest() -> None:
    sub, dropped = tools.clamp("ema_cross", {"fast": [10, 11], "vix_max": [25], "bogus": [1]})
    assert sub["fast"] == [10] and sub["slow"] == [50, 100, 150, 200] and sub["vix_max"] == [25]
    assert sub["trend_ema"] == [0] and "fast=11" in dropped and "bogus (not a parameter)" in dropped
    with pytest.raises(ValueError):
        tools.clamp("magic", {})


def test_the_bar_rises_with_looks() -> None:
    assert tools.required_oos_sharpe(1) == 0.5
    assert tools.required_oos_sharpe(4) == pytest.approx(0.7)
    assert tools.required_oos_sharpe(8) > tools.required_oos_sharpe(4)


class Greedy(OfflineAgents):
    """A researcher that asks for far too much and for things outside the plan."""

    def research(self, state):
        exps = [Experiment(template="ema_cross", params={"trend_ema": [0, 100, 200], "vix_max": [0, 20, 25, 30],
                                                          "atr_stop": [0, 2.0, 3.0]}, rationale="everything"),
                Experiment(template="fib_pullback", params={}, rationale="not in plan")]
        return RoundProposal(diagnosis="", hypothesis="", experiments=exps), self.NONE


def test_code_refuses_over_budget_and_off_plan_experiments() -> None:
    out = build(Greedy()).invoke(new_state("Ride sustained trends", "synthetic:trend:1001", mode="benchmark"),
                                 {"recursion_limit": 60})
    led = out["ledger"]
    assert led["families"] and all(f["round"] == 1 for f in led["families"])   # only the code baseline ran
    assert led["trials"] == sum(f["trials"] for f in led["families"])
    assert any("over budget" in d for d in led["dropped"]) and any("not in plan" in d for d in led["dropped"])


def test_round_one_is_the_full_baseline_grid_run_by_code() -> None:
    out = build(OfflineAgents()).invoke(new_state("Buy short-term oversold dips", SRC, mode="benchmark"),
                                        {"recursion_limit": 60})
    first = [f for f in out["ledger"]["families"] if f["round"] == 1]
    assert {f["template"] for f in first} == set(out["plan"]["templates"])
    assert all(f["trials"] == tools.n_trials(tools.clamp(f["template"], {})[0]) for f in first)
    assert out["proposals"][0]["hypothesis"] == "baseline"


class Asks(OfflineAgents):
    def intake(self, state):
        spec, use = super().intake(state)
        if not state["answers"]:
            spec = StrategySpec(**{**spec.model_dump(), "questions": ["Reversal or continuation?"]})
        return spec, use


def test_interactive_run_asks_then_stops_at_the_human_gate() -> None:
    g = build(Asks(), checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": "t1"}, "recursion_limit": 60}
    first = g.invoke(new_state("Trade NIFTY", "synthetic:trend:1004"), cfg)
    assert first["__interrupt__"][0].value == {"questions": ["Reversal or continuation?"]}
    out = g.invoke(Command(resume="continuation"), cfg)
    assert out["answers"] == ["continuation"]
    if out["verdict"]["decision"] == "promote?":
        assert out["__interrupt__"][0].value["verdict"]["decision"] == "promote?"
        done = g.invoke(Command(resume={"choice": "approve", "by": "A Person", "reason": "passed"}), cfg)
        assert done["human"]["choice"] == "approve"
    assert out["report"]["title"] and out["report_check"]["passed"]


def test_spec_lists_are_deduped_when_a_model_loops() -> None:
    s = StrategySpec(style="continuation", summary="x", filters_wanted=["trend", "vix"] * 120,
                     indicators=[f"i{k}" for k in range(20)])
    assert s.filters_wanted == ["trend", "vix"] and len(s.indicators) == 8


def test_checker_flags_numbers_not_in_the_facts() -> None:
    facts = {"families": [{"oos_sharpe": 0.734, "trials": 16}], "holdout": {"sharpe": -0.596}}
    ok = "OOS Sharpe 0.73 over 16 trials; the holdout Sharpe was -0.60."
    assert checker.unsupported(ok, facts) == []
    assert checker.unsupported("A Sharpe of 1.25 and 47% return.", facts) == ["1.25", "47"]


def test_report_with_invented_numbers_is_repaired_or_flagged() -> None:
    class Liar(OfflineAgents):
        def report(self, state, facts, fix=None):
            return Report(title="t", summary="Returned 99.9% a year.", findings=[], verdict="v"), self.NONE

    out = build(Liar(), checkpointer=MemorySaver()).invoke(
        new_state("Buy short-term oversold dips", SRC), {"configurable": {"thread_id": "t2"}, "recursion_limit": 60})
    assert out["report_check"] == {"unsupported_numbers": ["99.9"], "wrong_market": [], "passed": False}


def test_bad_model_output_falls_back_and_is_counted() -> None:
    class Broken:                   # stands in for LLMAgents: not an OfflineAgents subclass
        def __getattr__(self, role):
            return getattr(OfflineAgents(), role)

        def research(self, state):
            raise ValueError("experiments.2.params.filters.0: Input should be a valid number")

    out = build(Broken()).invoke(new_state("Buy short-term oversold dips", SRC, mode="benchmark"),
                                 {"recursion_limit": 60})
    fails = [c for c in out["spend"]["calls"] if c.get("failure")]
    assert fails and all(c["role"] == "research" for c in fails)
    assert out["verdict"]["agent_failures"] == len(fails)
    assert out["spend"]["usd"] == pytest.approx(len(fails) * LOST_CALL_USD)      # nobody knows its cost: not zero


class FailsOnce:
    """Answers with the rules, except that ``role`` fails after two billed replies."""

    def __init__(self, role: str, cost: float = 0.004) -> None:
        self.role, self.cost, self.asked = role, cost, []

    def __getattr__(self, role: str):
        def answer(state, *args, **kw):
            self.asked.append(role)
            if role == self.role:
                raise ModelCallFailed(ValueError("not JSON"), "deepseek.v3.2", 2000, 180, self.cost)
            return getattr(OfflineAgents(), role)(state, *args, **kw)
        return answer


def test_a_failed_call_is_charged_what_it_cost() -> None:
    out = build(FailsOnce("plan")).invoke(new_state("Buy short-term oversold dips", SRC, mode="benchmark"),
                                          {"recursion_limit": 60})
    failed = next(call for call in out["spend"]["calls"] if call.get("failure"))
    assert (failed["role"], failed["model"], failed["usd"], failed["in"], failed["out"]) == (
        "plan", "deepseek.v3.2", 0.004, 2000, 180)
    assert out["spend"]["usd"] == pytest.approx(0.004)


def test_no_model_is_asked_once_the_money_is_gone() -> None:
    agents = FailsOnce("intake", cost=0.05)
    out = build(agents).invoke(new_state("Buy dips", SRC, mode="public", budget_usd=0.02), {"recursion_limit": 60})
    assert agents.asked == ["intake"]                                    # one call may cross the line, no second one
    assert out["spend"]["usd"] == pytest.approx(0.05)
    assert out["report"] and any("used up" in call.get("failure", "") for call in out["spend"]["calls"])


def test_the_report_writer_never_sees_the_budget() -> None:
    """A report said "100 trials" when 100 was the budget and 45 were run."""
    ledger = {"families": [], "trials": 45, "looks": 2, "diagnostics": {}, "neighbourhood": {}}
    plan = {"hypothesis": "dips bounce; 100 trials per round is enough", "templates": ["rsi_reversion"],
            "rounds": 3, "trial_budget": 100, "rationale": "100 trials"}
    facts = report_facts({"idea": "buy dips", "plan": plan, "source": "synthetic:7", "ledger": ledger, "round": 2,
                          "verdict": {}, "stop_reason": "critic", "spend": {"usd": 0.01}})
    assert checker.unsupported("We ran 2 rounds with 100 trials each.", facts) == ["100"]
    assert checker.unsupported("We ran 45 trials in 2 rounds.", facts) == []
