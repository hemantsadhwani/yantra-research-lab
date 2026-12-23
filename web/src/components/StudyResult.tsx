import { ChevronRight } from "lucide-react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@agentic/console-kit/collapsible";
import { DataTable } from "@agentic/console-kit/data-table";
import { formatUsd } from "@agentic/console-kit/format";
import type { StudyView } from "@/api/types";
import { Rounds } from "./Rounds";
import { LockedData, TruthCard, VerdictCard } from "./Verdict";

const ROLE: Record<string, string> = {
  intake: "Understands the idea",
  planner: "Plans the study",
  plan_critic: "Reviews the plan",
  researcher: "Proposes the next test",
  critic: "Doubts the result",
  reporter: "Writes the report",
};

function Plan({ view }: { view: StudyView }) {
  if (!view.plan) return null;
  return (
    <section aria-label="The plan" className="rounded-xl border bg-card p-4 text-sm">
      <h2 className="text-base font-semibold">The plan</h2>
      <p className="mt-1 text-ink2">{view.plan.hypothesis}</p>
      <p className="mt-2">
        <span className="text-muted-foreground">Strategies: </span>
        {view.plan.strategies.join("; ")}.
      </p>
      {view.plan.changes ? (
        <p className="mt-2">
          <span className="text-muted-foreground">The critic refused it: </span>
          {view.plan.changes}
        </p>
      ) : null}
    </section>
  );
}

function Report({ view }: { view: StudyView }) {
  const report = view.report;
  if (!report) return null;
  return (
    <section aria-label="The report" className="rounded-xl border bg-card p-4">
      <h2 className="font-semibold">The model's report</h2>
      {report.problem ? (
        <p className="mt-1 text-sm text-warning">Code did not use it: {report.problem}.</p>
      ) : (
        <>
          <p className="mt-1 text-sm">{report.summary}</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink2">
            {report.findings.map((finding) => (
              <li key={finding}>{finding}</li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted-foreground">Code checked that every number here is in the results.</p>
        </>
      )}
    </section>
  );
}

function ModelCalls({ view }: { view: StudyView }) {
  if (!view.calls.length) return null;
  const rows = view.calls.map((call) => [ROLE[call.role] ?? call.role, call.model, call.tokens_in, call.tokens_out, formatUsd(call.usd), call.failed ? "Failed, a rule took over" : "Used"]);
  return (
    <Collapsible className="rounded-xl border bg-card">
      <CollapsibleTrigger className="group flex min-h-11 w-full items-center gap-2 rounded-xl px-4 py-2 text-left text-sm font-semibold hover:bg-muted">
        <ChevronRight aria-hidden className="size-4 transition-transform group-data-[state=open]:rotate-90" />
        {view.calls.length} model calls, {formatUsd(view.usd)}
      </CollapsibleTrigger>
      <CollapsibleContent className="border-t p-3">
        <DataTable caption="Every model call of this study" columns={["Job", "Model", "Tokens in", "Tokens out", "Cost", "Answer"]} rows={rows} />
      </CollapsibleContent>
    </Collapsible>
  );
}

/** A study, as far as it has gone. `market` is set for a live one: only its lock can be tried. */
export function StudyResult({ view, market }: { view: StudyView; market: string | null }) {
  return (
    <div className="space-y-5">
      {view.verdict ? <VerdictCard view={view} /> : null}
      {view.truth ? (
        <div className="grid gap-5 md:grid-cols-2">
          <TruthCard view={view} />
          <LockedData view={view} market={market} />
        </div>
      ) : null}
      <Plan view={view} />
      <Rounds view={view} />
      <Report view={view} />
      <ModelCalls view={view} />
    </div>
  );
}
