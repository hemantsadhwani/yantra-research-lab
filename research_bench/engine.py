"""The engine seam: the bench drives any engine that serves these tools.

    catalogue() · dataset_card(source) · run_family(source, template, space, fid, round_no)
    diagnostics(source, family) · neighbourhood(source, family) · open_holdout(source, family, study)
    protocol(source, looks) -> {text, required_now, required_next}: the engine owns the success test

``LocalEngine`` runs the public quant_engine in-process. ``MCPEngine`` calls the same tool names
on an MCP server over stdio: ``research_bench.mcp_server`` (public) or a private server that
wraps real backtests and returns metrics only. The agents and the supervisor cannot tell which.

The luck budget belongs to the engine, not to the client (``research_bench.luck``): looks are
counted per market over all studies, the holdout opens once per market, and ``seal_log`` shows
who opened it. ``protocol`` also says whether the holdout is still available.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Protocol

from research_bench import tools
from research_bench.luck import HoldoutSealed, LuckLedger, strategy_key


class Engine(Protocol):
    def catalogue(self) -> dict: ...
    def dataset_card(self, source: str) -> dict: ...
    def run_family(self, source: str, template: str, space: dict, fid: str, round_no: int) -> dict: ...
    def diagnostics(self, source: str, family: dict) -> dict: ...
    def neighbourhood(self, source: str, family: dict) -> dict: ...
    def open_holdout(self, source: str, family: dict, study: str) -> dict: ...
    def protocol(self, source: str, looks: int) -> dict: ...   # {text, required_now, required_next, ...}


class Seal:
    """One opening per STUDY. The public engine no longer uses it (see LuckLedger); it stays for
    private engines that import it."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        self._db.execute("CREATE TABLE IF NOT EXISTS openings (source TEXT, study TEXT, family TEXT, "
                         "at REAL, PRIMARY KEY (source, study))")

    def claim(self, source: str, study: str, family: str) -> None:
        with self._lock, self._db:
            try:
                self._db.execute("INSERT INTO openings VALUES (?, ?, ?, ?)", (source, study, family, time.time()))
            except sqlite3.IntegrityError:
                raise HoldoutSealed(f"holdout of {source!r} already opened for study {study!r}") from None

    def log(self, source: str) -> dict:
        with self._lock:
            rows = self._db.execute("SELECT study, family, at FROM openings WHERE source = ? ORDER BY at",
                                    (source,)).fetchall()
        return {"source": source, "openings": len(rows),
                "studies": [{"study": s, "family": f, "at": round(a)} for s, f, a in rows]}


class LocalEngine:
    """The public engine, in-process. Without a ledger path the luck budget lasts for this object.

    ``least_looks``: judge every family as if the market had at least this many looks. The research
    programme needs it, because it searches over many markets with one-look studies."""

    def __init__(self, luck: LuckLedger | None = None, least_looks: int = 1) -> None:
        self.luck = luck or LuckLedger()
        self.least_looks = least_looks

    def catalogue(self) -> dict:
        return tools.catalogue()

    def dataset_card(self, source: str) -> dict:
        return tools.card(source)

    def run_family(self, source: str, template: str, space: dict, fid: str, round_no: int) -> dict:
        self.luck.record_look(source, template, space)
        return tools.run_family(source, template, space, fid, round_no)

    def diagnostics(self, source: str, family: dict) -> dict:
        return tools.diagnostics(source, family)

    def neighbourhood(self, source: str, family: dict) -> dict:
        return tools.neighbourhood(source, family)

    def open_holdout(self, source: str, family: dict, study: str) -> dict:
        self.luck.claim_holdout(source, study, strategy_key(family["template"], family["space"]))
        return tools.open_holdout(source, family)

    def seal_log(self, source: str) -> dict:
        return self.luck.log(source)

    def protocol(self, source: str, looks: int) -> dict:
        from research_bench.agents import SUCCESS_TEST
        all_looks = max(looks, self.luck.looks(source))
        return {"text": SUCCESS_TEST, "required_now": tools.required_oos_sharpe(max(all_looks, self.least_looks)),
                "required_next": tools.required_oos_sharpe(max(all_looks + 1, self.least_looks)),
                "holdout_available": self.luck.holdout_available(source)}


class MCPEngine:
    """The same tools over MCP stdio. ``argv`` launches the server; default: the public one."""

    def __init__(self, argv: list[str] | None = None, cwd: str | None = None, timeout: float = 600.0) -> None:
        from research_lab.mcp_client import BacktestMCPClient
        self._c = BacktestMCPClient(timeout=timeout, module="research_bench.mcp_server", argv=argv, cwd=cwd)
        self._cat: dict | None = None

    def _call(self, name: str, **args: Any) -> Any:
        return self._c.call_tool(name, args)

    def catalogue(self) -> dict:
        if self._cat is None:
            self._cat = self._call("catalogue")
        return self._cat

    def dataset_card(self, source: str) -> dict:
        return self._call("dataset_card", source=source)

    def run_family(self, source: str, template: str, space: dict, fid: str, round_no: int) -> dict:
        return self._call("run_family", source=source, template=template, space=space, fid=fid, round_no=round_no)

    def diagnostics(self, source: str, family: dict) -> dict:
        return self._call("diagnostics", source=source, family=family)

    def neighbourhood(self, source: str, family: dict) -> dict:
        return self._call("neighbourhood", source=source, family=family)

    def open_holdout(self, source: str, family: dict, study: str) -> dict:
        from research_lab.mcp_client import MCPToolError
        try:
            return self._call("open_holdout", source=source, family=family, study=study)
        except MCPToolError as error:
            if "already opened" in str(error):          # HoldoutSealed, as text: MCP carries no exception types
                raise HoldoutSealed(str(error)) from error
            raise

    def seal_log(self, source: str) -> dict:
        return self._call("seal_log", source=source)

    def protocol(self, source: str, looks: int) -> dict:
        return self._call("protocol", source=source, looks=looks)

    def close(self) -> None:
        self._c.close()
