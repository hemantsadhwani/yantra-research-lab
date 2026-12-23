import { ShieldBan } from "lucide-react";
import { cn } from "@agentic/console-kit/cn";
import { formatNumber } from "@agentic/console-kit/format";
import { Tag } from "@agentic/console-kit/run-node";
import { StatusPill } from "@agentic/console-kit/status-pill";
import type { RoundView, StudyView, TestView } from "@/api/types";

const SCALE = 1.5; // the bar chart ends here; a higher score fills it
const CRITIC: Record<string, string> = { continue: "go on", robustness_check: "check it is stable first", stop: "stop, more tests would only fit noise" };

const part = (score: number) => `${Math.round((100 * Math.min(Math.max(score, 0), SCALE)) / SCALE)}%`;

/** The score against the bar, as a bar with a mark. The numbers are written beside it. */
function ScoreBar({ score, bar }: { score: number; bar: number }) {
  const over = score >= bar;
  return (
    <span aria-hidden className="relative block h-2.5 w-full rounded-full bg-muted">
      <span className={cn("absolute inset-y-0 left-0 rounded-full", over ? "bg-good" : "bg-series-1")} style={{ width: part(score) }} />
      <span className="absolute -inset-y-1 w-0.5 bg-foreground" style={{ left: part(bar) }} />
    </span>
  );
}

/** Five periods the settings had not seen: up or down in each. */
function Periods({ test }: { test: TestView }) {
  return (
    <ul aria-label="Five test periods" className="flex gap-1">
      {test.blocks.map((block) => {
        const up = block.sharpe > 0;
        return (
          <li
            key={block.start}
            title={`${block.start} to ${block.end}: Sharpe ${block.sharpe}`}
            className={cn("grid size-6 place-items-center rounded text-xs font-bold", up ? "bg-wash-good text-good" : "bg-wash-bad text-bad")}
          >
            <span aria-hidden>{up ? "+" : "−"}</span>
            <span className="sr-only">{up ? "up" : "down"}</span>
          </li>
        );
      })}
    </ul>
  );
}

function TestRow({ test, bar }: { test: TestView; bar: number }) {
  const passed = test.passed_blocks && test.score >= bar;
  return (
    <li className="grid items-center gap-x-4 gap-y-2 border-t border-grid py-3 first:border-t-0 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_auto_auto]">
      <span className="text-sm">
        <b className="mr-1.5 font-semibold">{test.id}</b>
        {test.strategy}
        <span className="block text-xs text-muted-foreground">{formatNumber(test.trials)} settings tried</span>
      </span>
      <span className="space-y-1.5">
        <span className="flex justify-between text-xs tabular-nums">
          <span>
            Score <b>{test.score}</b>
          </span>
          <span className="text-muted-foreground">bar {bar}</span>
        </span>
        <ScoreBar score={test.score} bar={bar} />
      </span>
      <Periods test={test} />
      <StatusPill tone={passed ? "good" : "neutral"} className="justify-self-start">
        {passed ? "Over the bar" : "Below"}
      </StatusPill>
    </li>
  );
}

function RoundCard({ round, bar }: { round: RoundView; bar: number }) {
  return (
    <li className="board-in rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-semibold">Round {round.round}</h3>
        <Tag>{round.by === "code" ? "code" : "model proposes"}</Tag>
      </div>
      <p className="mt-1 text-sm text-ink2">{round.thinking}</p>
      {round.tests.length ? (
        <ul className="mt-2">
          {round.tests.map((test) => (
            <TestRow key={test.id} test={test} bar={bar} />
          ))}
        </ul>
      ) : null}
      {round.refused.length ? (
        <p className="mt-2 flex items-start gap-2 rounded-lg bg-wash-warn px-3 py-2 text-sm text-warning">
          <ShieldBan aria-hidden className="mt-0.5 size-4 shrink-0" />
          <span>Code refused: {[...new Set(round.refused)].join("; ")}.</span>
        </p>
      ) : null}
      {round.critic ? (
        <p className="mt-2 text-sm">
          <span className="text-muted-foreground">The critic says: </span>
          {CRITIC[round.critic] ?? round.critic}.{round.concerns[0] ? <span className="text-ink2"> “{round.concerns[0]}”</span> : null}
        </p>
      ) : null}
    </li>
  );
}

export function Rounds({ view }: { view: StudyView }) {
  if (!view.rounds.length || view.bar === null || view.bar === undefined) return null;
  return (
    <section aria-label="Test rounds" className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xl font-semibold">What was tested</h2>
        <p className="text-sm text-muted-foreground">
          {view.looks} {view.looks === 1 ? "test" : "tests"} counted on this market, so the bar is <b className="text-foreground">{view.bar}</b>. One more
          makes it {view.next_bar}.
        </p>
      </div>
      <ol className="space-y-3">
        {view.rounds.map((round) => (
          <RoundCard key={round.round} round={round} bar={view.bar!} />
        ))}
      </ol>
      <p className="text-xs text-muted-foreground">
        Score: the Sharpe ratio, profit for each unit of risk, on five periods the settings had not seen. + is a period that made money, − one that lost.
      </p>
    </section>
  );
}
