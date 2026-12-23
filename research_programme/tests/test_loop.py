"""The loop: it finishes alone, survives being killed, and no chooser can pass a limit."""

from __future__ import annotations

import pytest

from research_bench import tools
from research_bench.engine import LocalEngine
from research_bench.luck import LuckLedger
from research_programme import blocks
from research_programme.choosers import BestRule, Choice, FixedOrder
from research_programme.loop import Programme, decide, extend, start
from research_programme.schemas import Extension, Goal, Idea, Lesson, Proposal, Study
from research_programme.store import History, Store

MARKETS = {"market 1": "synthetic:meanrev:1006", "market 2": "synthetic:noise:1011"}
SIGNED = {"choice": "approve", "by": "A Person", "reason": "passed both tests"}


def goal(**limits) -> Goal:
    return Goal(text="find patterns", signed_by="A Person", markets=MARKETS, **{"max_studies": 4, **limits})


def programme(store: Store, chooser=None, engine=None, clock=lambda: 0.0, **limits) -> Programme:
    start(store, "night", goal(**limits), now=0.0)
    return Programme(store, "night", chooser or BestRule(), engine or LocalEngine(), clock)


class Dips:
    """Goes straight for the pattern that market 1 hides."""

    name = "dips"
    failure_usd = 0.0

    def choose(self, context) -> Choice:
        wanted = [p for p in context.allowed if p.entry == "rsi_reversion"]
        return Choice((wanted or context.allowed)[0])


def test_it_runs_from_goal_to_stop_with_nobody_present() -> None:
    history = programme(Store()).run()
    assert history.stop.reason == "study limit reached"
    assert len(history.ideas) == len(history.studies) == len(history.lessons) == 4


@pytest.mark.parametrize("steps", range(1, 7))
def test_killed_after_any_step_it_ends_with_the_same_records(tmp_path, steps: int) -> None:
    def parts(name: str) -> tuple[Store, LocalEngine]:
        return Store(tmp_path / f"{name}.sqlite"), LocalEngine(LuckLedger(tmp_path / f"{name}_luck.sqlite"))

    whole_store, whole_engine = parts("whole")
    whole = programme(whole_store, engine=whole_engine, max_studies=2).run()
    store, engine = parts("killed")
    first = programme(store, engine=engine, max_studies=2)
    for _ in range(steps):
        first.advance()
    store, engine = parts("killed")                      # a new process: only the files are left
    second = Programme(store, "night", BestRule(), engine, lambda: 0.0).run()
    assert (second.ideas, second.studies, second.lessons) == (whole.ideas, whole.studies, whole.lessons)


def test_killed_right_after_the_locked_data_was_opened_it_still_finishes(tmp_path) -> None:
    luck = tmp_path / "luck.sqlite"
    store = Store(tmp_path / "records.sqlite")
    run = programme(store, Dips(), LocalEngine(LuckLedger(luck)))
    run.advance()
    lost = run.study(History(store, "night"), History(store, "night").ideas[0])      # result never saved
    assert lost.approved, "pick a market whose pattern reaches the holdout"
    again = Programme(store, "night", Dips(), LocalEngine(LuckLedger(luck)), lambda: 0.0)
    again.advance()
    assert History(store, "night").studies == [lost]


class Rogue:
    """Asks for whatever it was told to ask for, allowed or not, and says it cost money."""

    name = "rogue"
    failure_usd = 0.005

    def __init__(self, proposal: Proposal | None, usd: float = 0.0) -> None:
        self.proposal, self.usd = proposal, usd

    def choose(self, context) -> Choice:
        if self.proposal is None:
            raise RuntimeError("provider is down")
        return Choice(self.proposal, self.usd)


@pytest.mark.parametrize(("proposal", "problem"), [
    (Proposal(market="market 9", entry="ema_cross"), "not an open market"),
    (Proposal(market="market 1", entry="ema_cross", because=[7]), "lessons that do not exist"),
    (None, "provider is down"),
])
def test_a_bad_proposal_is_refused_and_code_picks_instead(proposal, problem: str) -> None:
    history = programme(Store(), Rogue(proposal), max_studies=1).run()
    assert history.ideas[0].chosen_by == "fallback" and problem in history.ideas[0].refused[0]


def test_a_repeated_idea_is_refused() -> None:
    history = programme(Store(), Rogue(Proposal(market="market 2", entry="ema_cross")), max_studies=2).run()
    assert history.ideas[0].chosen_by == "rogue"
    assert history.ideas[1].chosen_by == "fallback" and "tried already" in history.ideas[1].refused[0]


def test_no_chooser_can_pass_the_trial_or_money_limit() -> None:
    history = programme(Store(), max_studies=50, max_trials=60, patience=50).run()
    assert history.trials <= 60 and history.stop.reason == "no study left that fits the trial limit"
    costly = Rogue(Proposal(market="market 2", entry="ema_cross"), usd=0.004)
    history = programme(Store(), costly, max_studies=50, max_usd=0.05, patience=50).run()
    assert history.usd <= 0.05 and history.stop.reason == "money limit reached"


def test_time_and_patience_stop_the_run() -> None:
    late = programme(Store(), clock=lambda: 61 * 60.0).run()
    assert late.stop.reason == "time limit reached" and not late.studies
    bored = programme(Store(), Rogue(None), max_studies=50, patience=2).run()
    assert bored.stop.reason == "nothing new in 2 studies"


def test_only_a_signed_extension_continues_a_stopped_run() -> None:
    store = Store()
    run = programme(store, max_studies=1)
    assert len(run.run().studies) == 1 and run.advance() == "stopped"
    more = Extension(number=1, by="A Person", reason="worth another look", more_studies=1)
    assert extend(store, "night", more) and not extend(store, "night", more)      # one answer per stop
    assert len(run.run().studies) == 2
    for bad in ({"by": "", "more_studies": 1}, {"by": "A Person"}):                # unsigned; adds nothing
        with pytest.raises(ValueError):
            Extension(number=2, reason="go on", **bad)


def test_days_of_waiting_for_a_person_do_not_use_up_the_time_limit() -> None:
    store, now = Store(), [0.0]
    run = programme(store, clock=lambda: now[0], max_studies=1)
    run.run()
    now[0] = 3 * 24 * 3600.0                                               # three days later
    extend(store, "night", Extension(number=1, by="A Person", reason="go on", more_studies=1), now=now[0])
    assert run.run().stop.reason == "study limit reached" and len(run.run().studies) == 2


def test_a_failed_model_call_is_charged() -> None:
    history = programme(Store(), Rogue(None), max_studies=50, max_usd=0.05, patience=50).run()
    assert history.stop.reason == "money limit reached" and 0.03 <= history.usd <= 0.05


def test_a_survivor_waits_for_a_person_while_the_run_goes_on() -> None:
    store = Store()
    history = programme(store, Dips(), max_studies=3).run()
    assert [study.number for study in history.waiting] == [1] and len(history.studies) == 3
    with pytest.raises(ValueError):
        decide(store, "night", 1, {"choice": "approve", "by": "", "reason": ""})
    assert decide(store, "night", 1, SIGNED) and not decide(store, "night", 1, SIGNED)
    after = History(store, "night")
    assert not after.waiting and after.decisions[0].by == "A Person" and after.decisions[0].at


def test_a_programme_never_judges_by_the_low_first_look_bar() -> None:
    history = Programme(_started(Store()), "night", FixedOrder()).run()
    assert history.studies[0].bar == tools.required_oos_sharpe(3) > tools.required_oos_sharpe(1)


def _started(store: Store) -> Store:
    start(store, "night", goal(max_studies=1))
    return store


def test_a_goal_cannot_be_replaced() -> None:
    store = Store()
    programme(store, max_studies=1)
    assert not start(store, "night", goal(max_studies=500))
    assert History(store, "night").goal.max_studies == 1


def test_records_are_written_once() -> None:
    store, idea = Store(), Idea(number=1, proposal=Proposal(market="market 1", entry="ema_cross"), chosen_by="a")
    assert store.add("night", idea, 1) and not store.add("night", idea.model_copy(update={"chosen_by": "b"}), 1)
    assert store.all("night", Idea) == [idea] and store.all("night", Study) == [] and store.all("night", Lesson) == []


def test_every_market_has_seventy_five_ideas_and_all_are_different() -> None:
    keys = [blocks.key(p) for p in blocks.all_proposals(("market 1",))]
    assert len(keys) == len(set(keys)) == 75
