"""The supervisor: a LangGraph StateGraph that routes the agents, enforces the stop rules, opens
the holdout once and stops for a human before anything is promoted.

    intake ─(questions?)→ ask ─→ intake
      └→ plan → review_plan ─(revise once)→ plan
                  ├→ data → research → run → critique → decide ─→ research   (next round)
                  │   │                                      └→ finalize → report → gate → END
                  └───┴─(blocked: plan refused twice, bad data, holdout already used)→ finalize

A focused study (``focused_state``) starts at data: the research programme already chose the exact
template and parameters, so intake and planning have nothing left to decide.

Round 1 is the baseline (each planned template's full grid, by code); the researcher refines from
round 2, so a plan always has at least 2 rounds and a budget of baseline + 40 trials or more.

Agents decide (what to ask, plan, test, believe); code verifies (clamping, trials, walk-forward,
the sealed holdout, numbers in the report). State is plain JSON. The SQLite and in-memory
checkpointers are the two in use; no other one has been tried.
"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from research_bench import checker, tools
from research_bench.decision import decision_record
from research_bench.luck import REVEALED, HoldoutSealed

MAX_ROUNDS = 6
NO_GAIN_ROUNDS = 2
MIN_GAIN = 0.05


class State(TypedDict, total=False):
    idea: str
    mode: str                 # "interactive" | "public" (a report, but no questions and no approval) | "benchmark"
    source: str
    answers: list[str]
    intake_turns: int
    spec: dict
    plan: dict
    plan_review: dict
    plan_revisions: int
    card: dict
    ledger: dict
    round: int
    proposals: list[dict]
    reviews: list[dict]
    best_history: list[float]
    stop_reason: str
    blocked: str              # why the study stopped before any trial
    holdout: dict
    verdict: dict
    report: dict
    report_check: dict
    human: dict               # {choice, by, reason, at}
    spend: dict
    budget_usd: float
    log: list[str]
    catalogue: dict
    study: str
    protocol_text: str
    bar: dict
    focus: dict               # {template, params}: the exact family a focused study tests


def new_state(idea: str, source: str, mode: str = "interactive", budget_usd: float = 0.05) -> State:
    return State(idea=idea, source=source, mode=mode, answers=[], intake_turns=0, plan_revisions=0,
                 ledger={"families": [], "trials": 0, "looks": 0, "diagnostics": {}, "neighbourhood": {},
                         "dropped": []},
                 round=1, blocked="", stop_reason="", proposals=[], reviews=[],
                 best_history=[], spend={"usd": 0.0, "calls": []},
                 budget_usd=budget_usd, log=[])


def focused_state(idea: str, source: str, focus: dict, catalogue: dict, protocol_text: str, study: str,
                  budget_usd: float = 0.0) -> State:
    """A study of exactly one family, already chosen: {template, params}. One round, no questions."""
    trials = tools.n_trials(tools.clamp(focus["template"], focus["params"], catalogue)[0])
    plan = {"hypothesis": idea, "templates": [focus["template"]], "rounds": 1, "trial_budget": trials,
            "rationale": "chosen by the research programme"}
    state = new_state(idea, source, mode="benchmark", budget_usd=budget_usd)
    return State(**{**state, "plan": plan, "focus": focus, "catalogue": catalogue,
                    "protocol_text": protocol_text, "study": study})


def baseline(s: State) -> list[dict]:
    """Round 1: the focused family, or each planned template's full grid with the filters off."""
    if s.get("focus"):
        return [{**s["focus"], "rationale": "chosen by the research programme"}]
    return [{"template": t, "params": {}, "rationale": "baseline: full template grid, filters off"}
            for t in s["plan"]["templates"]]


def _spent(s: State, use: dict) -> dict:
    sp = s["spend"]
    return {"usd": round(sp["usd"] + use["usd"], 6), "calls": [*sp["calls"], use]}


def _over_budget(s: State) -> bool:
    return s["spend"]["usd"] >= s["budget_usd"]


def blocked_by_data(card: dict, engine: Any, source: str, study: str) -> str:
    """Why this market cannot be studied, or "" when it can. A private engine may not report
    ``holdout_available``; its own seal then decides at the opening. A study that opened the holdout
    itself and then crashed may finish."""
    if not card["passed"]:
        return "data checks failed"
    available = engine.protocol(source, 0).get("holdout_available", True)
    openings = [] if available else engine.seal_log(source)["studies"]
    if available or any(opening["study"] == study for opening in openings):
        return ""
    if any(opening.get("test") == REVEALED for opening in openings):
        return "the true answer of this market was already shown, so nothing can be approved on it"
    return "this market's holdout was already opened, so nothing new can be approved on it"


def blocked_verdict(s: State, bar: float) -> dict:
    """The verdict of a study that stopped before any trial."""
    failures = sum(1 for c in s["spend"]["calls"] if c.get("failure"))
    return {"decision": "reject", "family": None, "required_oos_sharpe": bar, "agent_failures": failures,
            "reason": f"stopped before any trial: {s['blocked']}"}


def lost_opening(best: dict, bar: float, failures: int) -> dict:
    """The end of a study whose strategy passed the bar, after another study took the one opening."""
    blocked = (f"{best['id']} passed the bar, but another study used this market's one opening first, "
               f"so nothing can be approved")
    return {"blocked": blocked, "verdict": {"decision": "reject", "family": best["id"], "reason": blocked,
                                            "required_oos_sharpe": bar, "agent_failures": failures}}


def reason_to_stop(s: State) -> str:
    """The first stop rule that fires after a round, or "" to go on."""
    proposal = s["proposals"][-1] if s["proposals"] else {}
    review = s["reviews"][-1] if s["reviews"] else {}
    best = s["best_history"]
    if proposal.get("stop"):
        return f"researcher: {proposal.get('stop_reason') or 'nothing left to try'}"
    if review.get("round") == s["round"] and review.get("verdict") == "stop":
        return "critic: further rounds would fit noise"
    if s["round"] >= s["plan"]["rounds"]:
        return "planned rounds done"
    if s["ledger"]["trials"] >= s["plan"]["trial_budget"]:
        return "trial budget used"
    if len(best) > NO_GAIN_ROUNDS and best[-1] - best[-1 - NO_GAIN_ROUNDS] < MIN_GAIN:
        return f"no gain in {NO_GAIN_ROUNDS} rounds"
    return "budget" if _over_budget(s) else ""


def report_facts(s: State) -> dict:
    """Everything the reporter may write about: what was run, never what was planned or allowed, so a
    budget cannot be reported as a count. The market keeps its printable name only."""
    ledger = s["ledger"]
    return {"idea": s["idea"], "templates": s["plan"].get("templates", []), "market": tools.market_name(s["source"]),
            "dataset": {k: v for k, v in s.get("card", {}).items() if k != "source"},
            "families": sorted(ledger["families"], key=tools.score, reverse=True)[:5],
            "rounds_run": s["round"], "trials_in_total": ledger["trials"], "walk_forward_looks": ledger["looks"],
            "diagnostics": ledger["diagnostics"], "neighbourhood": ledger["neighbourhood"],
            "holdout": s.get("holdout"), "verdict": s["verdict"], "stop_reason": s["stop_reason"],
            "cost_usd": s["spend"]["usd"]}


def report_problems(rep: Any, facts: dict, source: str) -> dict:
    """Numbers that are not in the facts, and index names that were not the market tested."""
    text = " ".join([rep.summary, *rep.findings, rep.verdict])      # code writes the final title
    return {"unsupported_numbers": checker.unsupported(text, facts),
            "wrong_market": checker.wrong_market(text, source)}


def signed_decision(question: dict) -> dict:
    """Wait for a signed decision. An unsigned one pauses the study again and says what is wrong."""
    answer = interrupt(question)
    while True:
        try:
            return decision_record(answer)
        except ValueError as error:
            answer = interrupt({**question, "refused": str(error)})


def build(agents: Any, checkpointer: Any = None, engine: Any = None, study: str | None = None):
    """``engine``: LocalEngine by default, or MCPEngine for a (private) MCP server. ``study`` names
    the run for the engine's holdout seal (a fresh id when not given)."""
    import uuid

    from research_bench.engine import LocalEngine
    eng = engine or LocalEngine()
    study_id = study or uuid.uuid4().hex[:12]

    from research_bench.roles import Roles
    call = Roles(agents).ask

    def intake(s: State) -> dict:
        cat = s.get("catalogue") or eng.catalogue()
        spec, use = call("intake", {**s, "catalogue": cat})
        proto = s.get("protocol_text") or eng.protocol(s["source"], 0)["text"]
        return {"spec": spec.model_dump(), "spend": _spent(s, use), "intake_turns": s["intake_turns"] + 1,
                "catalogue": cat, "study": s.get("study") or study_id, "protocol_text": proto}

    def ask(s: State) -> dict:
        answers = interrupt({"questions": s["spec"]["questions"]})
        return {"answers": [*s["answers"], *([answers] if isinstance(answers, str) else answers)]}

    def after_intake(s: State) -> str:
        wants = s["spec"]["questions"] and s["mode"] == "interactive" and s["intake_turns"] < 2
        return "ask" if wants else "plan"

    def plan(s: State) -> dict:
        p, use = call("plan", s)
        cat = s["catalogue"]
        templates = [t for t in p.templates if t in cat] or [next(iter(cat))]
        baseline = sum(tools.n_trials(tools.clamp(t, {}, cat)[0]) for t in templates)
        return {"plan": {**p.model_dump(), "templates": templates, "rounds": min(max(p.rounds, 2), MAX_ROUNDS),
                         "trial_budget": max(p.trial_budget, baseline + 40)}, "spend": _spent(s, use)}

    def review_plan(s: State) -> dict:
        r, use = call("review_plan", s)
        revisions = s["plan_revisions"] + (0 if r.approve else 1)
        blocked = "plan refused twice" if revisions > 1 and not r.approve else ""
        return {"plan_review": r.model_dump(), "spend": _spent(s, use), "plan_revisions": revisions,
                "blocked": blocked, "stop_reason": blocked}

    def after_review(s: State) -> str:
        if s["blocked"]:
            return "finalize"
        return "data" if s["plan_review"]["approve"] else "plan"

    def data(s: State) -> dict:
        c = eng.dataset_card(s["source"])
        line = (f"data {s['source']}: {c['rows']} rows, checks "
                f"{'passed' if c['passed'] else 'FAILED'}, sha {c['sha256']}")
        blocked = blocked_by_data(c, eng, s["source"], s["study"])
        return {"card": c, "log": [*s["log"], line], "blocked": blocked, "stop_reason": blocked}

    def after_data(s: State) -> str:
        return "finalize" if s["blocked"] else "research"

    def research(s: State) -> dict:
        if _over_budget(s) and not s.get("focus"):
            return {"stop_reason": "budget"}
        if s["round"] == 1:
            # Coverage before refinement: the first look is each planned template's full grid,
            # filters off, run by code. Models open with textbook values (RSI 14) and miss the
            # rest of the space; the agents refine from a baseline instead of guessing one.
            exps = baseline(s)
            return {"proposals": [*s["proposals"], {"round": 1, "diagnosis": "no results yet",
                                                     "hypothesis": "baseline", "experiments": exps,
                                                     "diagnose": [], "stop": False, "stop_reason": ""}]}
        p, use = call("research", s)
        return {"proposals": [*s["proposals"], {"round": s["round"], **p.model_dump()}],
                "spend": _spent(s, use)}

    def run(s: State) -> dict:
        if s.get("stop_reason"):
            return {}
        prop = s["proposals"][-1]
        led = {**s["ledger"], "families": list(s["ledger"]["families"]),
               "diagnostics": dict(s["ledger"]["diagnostics"]), "dropped": list(s["ledger"]["dropped"])}
        budget = s["plan"]["trial_budget"]
        round_left = tools.ROUND_TRIAL_CAP
        seen = {(f["template"], str(f["space"])) for f in led["families"]}
        for e in prop["experiments"]:
            if e["template"] not in s["plan"]["templates"]:
                led["dropped"].append(f"round {s['round']}: {e['template']} not in plan")
                continue
            sub, dropped = tools.clamp(e["template"], e["params"], s["catalogue"])
            led["dropped"] += [f"round {s['round']}: {d}" for d in dropped]
            n = tools.n_trials(sub)
            if (e["template"], str(sub)) in seen:
                led["dropped"].append(f"round {s['round']}: repeat of an earlier family")
                continue
            if n > round_left or led["trials"] + n > budget:
                led["dropped"].append(f"round {s['round']}: {e['template']} needs {n} trials, over budget")
                continue
            fid = f"F{len(led['families']) + 1}"
            led["families"].append(eng.run_family(s["source"], e["template"], sub, fid, s["round"]))
            led["trials"] += n
            led["looks"] += 1
            round_left -= n
            seen.add((e["template"], str(sub)))
        by_id = {f["id"]: f for f in led["families"]}
        for fid in prop.get("diagnose", []):
            if fid in by_id and fid not in led["diagnostics"]:
                led["diagnostics"][fid] = eng.diagnostics(s["source"], by_id[fid])
        best = max((tools.score(f) for f in led["families"]), default=float("-inf"))
        bar = eng.protocol(s["source"], led["looks"])
        return {"ledger": led, "best_history": [*s["best_history"], best],
                "bar": {"required_now": bar["required_now"], "required_next": bar["required_next"]}}

    def critique(s: State) -> dict:
        if s.get("stop_reason") or not s["ledger"]["families"] or _over_budget(s) or s.get("focus"):
            return {}
        r, use = call("critique", s)
        led = {**s["ledger"], "neighbourhood": dict(s["ledger"]["neighbourhood"])}
        by_id = {f["id"]: f for f in led["families"]}
        for fid in r.check:
            if fid in by_id and fid not in led["neighbourhood"]:
                led["neighbourhood"][fid] = eng.neighbourhood(s["source"], by_id[fid])
        return {"reviews": [*s["reviews"], {"round": s["round"], **r.model_dump()}],
                "ledger": led, "spend": _spent(s, use)}

    def decide(s: State) -> dict:
        if s.get("stop_reason"):
            return {}
        reason = reason_to_stop(s)
        return {"stop_reason": reason} if reason else {"round": s["round"] + 1}

    def after_decide(s: State) -> str:
        return "finalize" if s.get("stop_reason") else "research"

    def finalize(s: State) -> dict:
        bar = eng.protocol(s["source"], s["ledger"]["looks"])["required_now"]
        if s["blocked"]:
            return {"verdict": blocked_verdict(s, bar)}
        fails = sum(1 for c in s["spend"]["calls"] if c.get("failure"))
        metric = "OOS score" if any("score" in f for f in s["ledger"]["families"]) else "OOS Sharpe"
        passed = [f for f in s["ledger"]["families"] if f["passed_walk_forward"] and tools.score(f) >= bar]
        if not passed:
            return {"verdict": {"decision": "reject", "family": None, "required_oos_sharpe": bar,
                                "agent_failures": fails,
                                "reason": f"no family cleared walk-forward at the bar for "
                                          f"all looks on this market ({metric} >= {bar}); holdout left sealed"}}
        best = max(passed, key=tools.score)
        try:
            ho = eng.open_holdout(s["source"], best, s["study"])    # the only read; the engine seals it
        except HoldoutSealed:
            return lost_opening(best, bar, fails)
        decision = "promote?" if ho["passed"] else "reject"
        reason = (f"{best['id']} passed walk-forward ({metric} {tools.score(best)}) and the holdout "
                  f"(Sharpe {ho['sharpe']})" if ho["passed"] else
                  f"{best['id']} passed walk-forward ({metric} {tools.score(best)}) but failed the holdout "
                  f"(Sharpe {ho['sharpe']})")
        return {"holdout": ho, "verdict": {"decision": decision, "reason": reason, "family": best["id"],
                                           "required_oos_sharpe": bar, "agent_failures": fails}}

    def report(s: State) -> dict:
        if s["mode"] == "benchmark":
            return {}
        facts = report_facts(s)
        rep, use = call("report", s, facts)
        spend = _spent(s, use)
        problems = report_problems(rep, facts, s["source"])
        if any(problems.values()):
            rep, use = call("report", {**s, "spend": spend}, facts, fix=[*problems["unsupported_numbers"], *problems["wrong_market"]])
            spend = {"usd": round(spend["usd"] + use["usd"], 6), "calls": [*spend["calls"], use]}
            problems = report_problems(rep, facts, s["source"])
        titled = {**rep.model_dump(), "title": f"{s['idea']}: tested on {facts['market']}"}
        return {"report": titled, "report_check": {**problems, "passed": not any(problems.values())},
                "spend": spend}

    def gate(s: State) -> dict:
        if s["mode"] != "interactive" or s["verdict"]["decision"] != "promote?":
            return {}
        return {"human": signed_decision({"verdict": s["verdict"], "holdout": s.get("holdout")})}

    g = StateGraph(State)
    for name, fn in [("intake", intake), ("ask", ask), ("plan", plan), ("review_plan", review_plan),
                     ("data", data), ("research", research), ("run", run), ("critique", critique),
                     ("decide", decide), ("finalize", finalize), ("report", report), ("gate", gate)]:
        g.add_node(name, fn)
    g.add_conditional_edges(START, lambda s: "data" if s.get("focus") else "intake", {"intake": "intake", "data": "data"})
    g.add_conditional_edges("intake", after_intake, {"ask": "ask", "plan": "plan"})
    g.add_edge("ask", "intake")
    g.add_edge("plan", "review_plan")
    g.add_conditional_edges("review_plan", after_review, {"plan": "plan", "data": "data", "finalize": "finalize"})
    g.add_conditional_edges("data", after_data, {"research": "research", "finalize": "finalize"})
    g.add_edge("research", "run")
    g.add_edge("run", "critique")
    g.add_edge("critique", "decide")
    g.add_conditional_edges("decide", after_decide, {"research": "research", "finalize": "finalize"})
    g.add_edge("finalize", "report")
    g.add_edge("report", "gate")
    g.add_edge("gate", END)
    return g.compile(checkpointer=checkpointer)
