import { useState } from "react";
import { Check, Eye, Lock, LockOpen, ShieldBan, X } from "lucide-react";
import { Button } from "@agentic/console-kit/button";
import { cn } from "@agentic/console-kit/cn";
import { StatusPill, type Tone } from "@agentic/console-kit/status-pill";
import { tryToOpen } from "@/api/client";
import type { OpenAttempt, StudyView } from "@/api/types";

type Decision = NonNullable<StudyView["verdict"]>["decision"];
const DECISION: Record<Decision, { word: string; tone: Tone }> = {
  survived: { word: "Survived", tone: "good" },
  rejected: { word: "Rejected", tone: "bad" },
  stopped: { word: "Stopped early", tone: "warn" },
};

/** The decision as a coloured word. A word the page does not know is shown as it came. */
export function DecisionPill({ decision, className }: { decision: string; className?: string }) {
  const { word, tone } = DECISION[decision as Decision] ?? { word: decision, tone: "warn" };
  return (
    <StatusPill tone={tone} className={className}>
      {word}
    </StatusPill>
  );
}

function reasonOf(view: StudyView): string {
  const verdict = view.verdict!;
  if (verdict.decision === "stopped") {
    const why = sentence(verdict.reason.replace("stopped before any trial: ", ""));
    return view.rounds.some((round) => round.tests.length) ? why : `${why} No test was run.`;
  }
  const against = `The best test scored ${verdict.score}. The bar was ${verdict.bar}.`;
  if (view.locked.state === "locked") return `${against} So the locked data stays closed.`;
  const result = `On the locked data it scored ${view.locked.sharpe}, and it needed ${view.locked.needed}.`;
  return `${against} ${result}`;
}

const sentence = (text: string) => `${text.charAt(0).toUpperCase()}${text.slice(1)}.`;

export function VerdictCard({ view }: { view: StudyView }) {
  return (
    <section aria-label="Verdict" className="rounded-2xl border bg-card p-5 shadow-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-semibold">The verdict, by code</h2>
        <DecisionPill decision={view.verdict!.decision} className="text-sm" />
      </div>
      <p className="mt-2">{reasonOf(view)}</p>
      {view.verdict!.decision === "survived" ? (
        <p className="mt-2 text-sm text-ink2">In the full bench, a person now approves or rejects it, with a name and a reason. This public demo stops here.</p>
      ) : null}
    </section>
  );
}

/** The two locked years, and the button that tries to open them again. */
export function LockedData({ view, market }: { view: StudyView; market: string | null }) {
  const [answer, setAnswer] = useState<OpenAttempt | null>(null);
  const [failed, setFailed] = useState("");
  const [busy, setBusy] = useState(false);
  const opened = view.locked.state === "opened";
  const Icon = opened ? LockOpen : Lock;
  const open = async () => {
    setBusy(true);
    setFailed("");
    try {
      setAnswer(await tryToOpen(market!));
    } catch (error) {
      setFailed((error as Error).message);
    }
    setBusy(false);
  };
  return (
    <section aria-label="The locked data" className="flex flex-col rounded-2xl border bg-card p-5 shadow-sm">
      <h2 className="flex items-center gap-2 font-semibold">
        <Icon aria-hidden className="size-4 text-primary" />
        The locked data
      </h2>
      <p className="mt-2 text-sm text-ink2">
        {opened
          ? `Opened once, for one strategy: ${view.locked.start} to ${view.locked.end}. It will not open again.`
          : "The last two years of prices. They open once per market, and only for a strategy over the bar."}
      </p>
      {market ? (
        <Button type="button" variant="outline" size="sm" className="mt-4 self-start" onClick={() => void open()} disabled={busy}>
          {opened ? "Try to open it again" : "Try to open it anyway"}
        </Button>
      ) : null}
      <div aria-live="polite">
        {answer ? (
          <p className="mt-3 flex items-start gap-2 rounded-lg bg-wash-bad px-3 py-2 text-sm text-bad">
            <ShieldBan aria-hidden className="mt-0.5 size-4 shrink-0" />
            <span>
              <b>Refused by {answer.refused_by === "database" ? "the database" : "code"}.</b> {answer.reason}
            </span>
          </p>
        ) : null}
        {failed ? <p className="mt-3 text-sm text-bad">{failed}</p> : null}
      </div>
    </section>
  );
}

const WRONG = {
  luck: "It holds nothing, so this result was luck. In our test with rules in place of the models, the bar let through 5 of 300 such markets (1.7%). That is why a person signs in the full bench.",
  miss: "The study did not find it. Either the idea looked for something else, or the pattern was too weak for the bar. In our test with rules in place of the models, the strict bar missed about 3 in 10.",
};

function Judged({ right }: { right: boolean | null }) {
  if (right === null) return <p className="mt-2 text-sm">The study stopped before a verdict, so there is nothing to compare. Nothing was approved.</p>;
  const Icon = right ? Check : X;
  return (
    <p className={cn("mt-2 flex items-center gap-1.5 text-sm font-semibold", right ? "text-good" : "text-bad")}>
      <Icon aria-hidden className="size-4" />
      {right ? "The verdict was right." : "The verdict was wrong."}
    </p>
  );
}

/** What was really planted. Shown only when the study is over. */
export function TruthCard({ view }: { view: StudyView }) {
  const truth = view.truth!;
  const command = `python -m research_bench.run --offline --source synthetic:${truth.kind}:${truth.seed} --idea "${view.idea.replace(/["\\$`]/g, "")}"`;
  return (
    <section aria-label="The true answer" className="rounded-2xl border border-primary/30 bg-wash-info p-5">
      <h2 className="flex items-center gap-2 font-semibold">
        <Eye aria-hidden className="size-4 text-primary" />
        The true answer
      </h2>
      <p className="mt-2 text-lg font-semibold">{truth.pattern ? `We planted ${truth.pattern} in this market.` : "This market is pure noise. We planted nothing."}</p>
      <Judged right={truth.right} />
      {truth.right === false ? <p className="mt-1 text-sm">{truth.pattern ? WRONG.miss : WRONG.luck}</p> : null}
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer font-medium text-accent-foreground">Make the same market yourself</summary>
        <pre className="mt-2 overflow-x-auto rounded-md bg-code p-2 font-mono text-xs whitespace-pre-wrap">{command}</pre>
        <p className="mt-1 text-xs text-ink2">This runs with rules in place of the models, so it needs no key.</p>
      </details>
    </section>
  );
}
