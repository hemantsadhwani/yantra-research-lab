// The run board's six nodes, worked out from the events alone. Where the stream does not say, the
// board says less.
import type { BoardNode } from "@agentic/console-kit/run-node";
import type { StudyView } from "@/api/types";
import type { RunState } from "./run";

export type NodeName = "understand" | "plan" | "data" | "test" | "verdict" | "report";

const STEPS: Record<NodeName, string[]> = {
  understand: ["intake"],
  plan: ["plan", "review_plan"],
  data: ["data"],
  test: ["research", "run", "critique", "decide"],
  verdict: ["finalize"],
  report: ["report"],
};
const ORDER: NodeName[] = ["understand", "plan", "data", "test", "verdict", "report"];
const IDLE_TEXT: Record<NodeName, string> = {
  understand: "Turns your words into something testable",
  plan: "Picks strategies; a critic reviews the plan",
  data: "Checks the prices; is this market still open?",
  test: "Models propose, code runs every test",
  verdict: "Compares with the bar, opens the locked data",
  report: "Writes it up; code checks every number",
};
const NOW_TEXT: Record<string, string> = {
  intake: "Reading your idea",
  plan: "Choosing strategies to test",
  review_plan: "The critic reads the plan",
  data: "Checking the prices",
  research: "Reading the results, choosing the next test",
  run: "Running backtests",
  critique: "The critic doubts the result",
  decide: "Go on, or stop?",
  finalize: "Comparing with the bar",
  report: "Writing the report",
};
const DECISION = { survived: "Survived", rejected: "Rejected", stopped: "Stopped early" } as const;

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

function doneText(name: NodeName, view: StudyView): string {
  switch (name) {
    case "understand":
      return view.reading ? `Read as: ${view.reading.style}` : "Done";
    case "plan":
      return view.plan ? `${plural(view.plan.strategies.length, "strategy").replace("strategys", "strategies")}, up to ${plural(view.plan.rounds, "round")}` : "Done";
    case "data":
      return view.verdict?.decision === "stopped" ? "This market is closed" : "The prices passed their checks";
    case "test":
      return `${plural(view.rounds.length, "round")}, ${view.trials} settings tried`;
    case "verdict":
      return view.verdict ? DECISION[view.verdict.decision] : "Done";
    case "report":
      return view.report?.problem ? "Not used: failed a check" : "Every number checked";
  }
}

export function board(run: RunState): Record<NodeName, BoardNode> {
  const active = ORDER.find((name) => run.step !== null && STEPS[name].includes(run.step));
  const stopped = run.view?.verdict?.decision === "stopped";
  const node = (name: NodeName): BoardNode => {
    if (name === active) return { state: "active", text: NOW_TEXT[run.step ?? ""] ?? "Working" };
    const ran = STEPS[name].some((step) => run.finished.includes(step));
    if (!ran) return { state: run.status === "done" ? "unused" : "idle", text: run.status === "done" ? "Not needed" : IDLE_TEXT[name] };
    const waiting = active === undefined && run.status === "running" && ORDER.findLastIndex((n) => STEPS[n].some((s) => run.finished.includes(s))) === ORDER.indexOf(name);
    if (waiting) return { state: "active", text: "Working" };
    const text = run.view ? doneText(name, run.view) : "Done";
    return { state: name === "verdict" && stopped ? "stopped" : "done", text };
  };
  return Object.fromEntries(ORDER.map((name) => [name, node(name)])) as Record<NodeName, BoardNode>;
}

/** One line for screen readers when the study moves on. */
export const stageLine = (run: RunState): string =>
  run.status === "running" ? (NOW_TEXT[run.step ?? ""] ?? "The study is running") : run.status === "done" ? "The study is done" : "";
