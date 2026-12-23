import { Database, FileText, FlaskConical, Gavel, ListTree, MessageCircle, type LucideIcon } from "lucide-react";
import { RailNode } from "@agentic/console-kit/run-node";
import { board, stageLine, type NodeName } from "@/study/board";
import type { RunState } from "@/study/run";

const NODES: [NodeName, string, string, LucideIcon][] = [
  ["understand", "Understand", "model", MessageCircle],
  ["plan", "Plan", "two models", ListTree],
  ["data", "Data", "code", Database],
  ["test", "Test", "model proposes, code tests", FlaskConical],
  ["verdict", "Verdict", "code", Gavel],
  ["report", "Report", "model, checked by code", FileText],
];

/** Six steps, live. Each says who does it: a model, or code. */
export function RunBoard({ run }: { run: RunState }) {
  const nodes = board(run);
  const rail = (part: typeof NODES, label: string) => (
    <ol aria-label={label} className="grid gap-3 sm:grid-cols-3 sm:gap-6">
      {part.map(([name, title, tag, icon], i) => (
        <RailNode key={name} first={i === 0} icon={icon} name={title} tag={tag} node={nodes[name]} />
      ))}
    </ol>
  );
  return (
    <section aria-label="The study, step by step" className="space-y-3 sm:space-y-5">
      {rail(NODES.slice(0, 3), "Before the tests")}
      {rail(NODES.slice(3), "Tests and verdict")}
      <p aria-live="polite" className="sr-only">
        {stageLine(run)}
      </p>
    </section>
  );
}
