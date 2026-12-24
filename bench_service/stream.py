"""Run one study and tell the page about every step, as AG-UI events.

The study runs on its own thread and puts events in a queue, so a quiet minute still sends a
keep-alive. In a server that keeps running, a visitor who leaves does not stop the study, and its cost
is settled. On Lambda the function may be frozen when the response ends; that case is not tested. The
money held for the study then stays held until the next day.
"""

from __future__ import annotations

import logging
import queue
import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ag_ui.core import (
    BaseEvent,
    CustomEvent,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    StateSnapshotEvent,
    StepFinishedEvent,
    StepStartedEvent,
)
from ag_ui.encoder import EventEncoder

from bench_service.identity import Person
from bench_service.luck import TableLuck
from bench_service.markets import Market
from bench_service.settings import Settings
from bench_service.spend import DailySpend
from bench_service.studies import keep
from bench_service.table import Table
from bench_service.view import StudyView, study_view
from research_bench.agents import LLMAgents, OfflineAgents
from research_bench.engine import LocalEngine
from research_bench.graph import build, new_state

log = logging.getLogger(__name__)
KEEP_ALIVE_SECONDS = 10
STEP_LIMIT = 80
QUIET_STEPS = {"gate"}          # a public study has no approval step to show


@dataclass(frozen=True)
class Order:
    """One study a visitor asked for. Its money is already held, on ``day``."""

    market: Market
    idea: str
    day: str
    thread_id: str
    run_id: str
    person: Person | None = None    # None: a visitor of the public demo, for whom nothing is kept


def _snapshot(view: StudyView) -> StateSnapshotEvent:
    return StateSnapshotEvent(snapshot=view.model_dump())


def _kept(table: Table, person: Person, view: StudyView) -> CustomEvent:
    """Keep the study for its team, and tell the page under which id. A failure does not spoil the study."""
    try:
        kept = keep(table, person, view)
    except Exception:
        log.exception("study %s was not kept", view.study)
        kept = None
    return CustomEvent(name="kept", value={"id": kept})


def study_events(order: Order, table: Table, settings: Settings, agents: Any = None) -> Iterator[BaseEvent]:
    """The events of one study, in order. The held money is settled whatever happens."""
    agents = agents or (LLMAgents() if settings.models == "bedrock" else OfflineAgents())
    engine = LocalEngine(TableLuck(table))
    study = uuid.uuid4().hex[:12]
    state: dict = dict(new_state(order.idea, order.market.source, mode="public", budget_usd=settings.study_usd))
    yield RunStartedEvent(thread_id=order.thread_id, run_id=order.run_id)
    try:
        graph = build(agents, engine=engine, study=study)
        for mode, part in graph.stream(state, {"recursion_limit": STEP_LIMIT}, stream_mode=["tasks", "values"]):
            if mode == "values":
                state = {**part, "looks_on_market": engine.luck.looks(order.market.source)}
                yield _snapshot(study_view(state, order.market))
            elif part["name"] not in QUIET_STEPS:
                event = StepFinishedEvent if "result" in part else StepStartedEvent
                yield event(step_name=part["name"])
        engine.luck.reveal(order.market.source, study)          # first close the market, then show its answer
        last = study_view(state, order.market, done=True)
        yield _snapshot(last)
        if order.person:
            yield _kept(table, order.person, last)
        yield RunFinishedEvent(thread_id=order.thread_id, run_id=order.run_id)
    except Exception:
        log.exception("study %s failed", study)
        yield RunErrorEvent(message="The study stopped because of an error on our side. Nothing was approved.",
                            code="study_failed")
    finally:
        DailySpend(table, settings).settle(order.day, state["spend"]["usd"])


def server_sent(events: Iterator[BaseEvent]) -> Iterator[str]:
    """The events as text for the page, with a keep-alive comment in every quiet stretch."""
    waiting: queue.Queue[BaseEvent | None] = queue.Queue()

    def work() -> None:
        try:
            for event in events:
                waiting.put(event)
        finally:
            waiting.put(None)

    threading.Thread(target=work, daemon=True).start()
    encoder = EventEncoder()
    while True:
        try:
            event = waiting.get(timeout=KEEP_ALIVE_SECONDS)
        except queue.Empty:
            yield ": still working\n\n"
            continue
        if event is None:
            return
        yield encoder.encode(event)
