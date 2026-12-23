"""Ask one agent role, and never lose a failure or its cost.

Two cases end with the deterministic policy instead of the model, and both are recorded as a failure,
so a degraded run never looks like a clean one:

* the call failed. What it cost is charged to the study, although it gave nothing;
* the study's money is gone. Then no model is asked at all.
"""

from __future__ import annotations

from typing import Any

from llm_gateway.base import failure_cost
from research_bench.agents import OfflineAgents

# The rounds stop at the budget itself. The report comes after them, so it may use half as much again;
# past that, no role may ask a model. One call can still cross the line, because it is priced afterwards.
LAST_WORD = 1.5


class Roles:
    def __init__(self, agents: Any) -> None:
        self._agents = agents
        self._rules = OfflineAgents()

    def ask(self, role: str, state: dict, *args: Any, **kw: Any) -> tuple[Any, dict]:
        """The role's answer, and the record of what it cost."""
        if isinstance(self._agents, OfflineAgents):
            return getattr(self._agents, role)(state, *args, **kw)
        if state["spend"]["usd"] >= state["budget_usd"] * LAST_WORD:
            return self._by_rule(role, state, args, kw, {"failure": "not asked: the study's money is used up"})
        try:
            return getattr(self._agents, role)(state, *args, **kw)
        except Exception as error:  # noqa: BLE001 - any model or provider failure takes the same path
            cost = failure_cost(error)
            return self._by_rule(role, state, args, kw, {
                "model": cost.model, "usd": cost.cost_usd, "in": cost.input_tokens, "out": cost.output_tokens,
                "mode": "failed", "failure": str(cost)[:200]})

    def _by_rule(self, role: str, state: dict, args: tuple, kw: dict, record: dict) -> tuple[Any, dict]:
        answer, use = getattr(self._rules, role)(state, *args, **kw)
        return answer, {**use, "role": role, **record}
