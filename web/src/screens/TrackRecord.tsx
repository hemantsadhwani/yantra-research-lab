// "Track record": the daily backtest of three strategies, in percent only. A job rewrites the file
// every weekday evening. The words that limit the claim come from the file and are always shown.
import { DataTable } from "@agentic/console-kit/data-table";
import { useSaved } from "@/api/client";
import { Failed, Loading, PageHead } from "@/components/states";
import { DailyChart, RunningSumChart, SERIES } from "@/track/charts";
import { dayName, monthRows, percent, readTrack, robustnessRows, type Strategy, type TrackFile } from "@/track/record";

const Swatch = ({ color }: { color: string }) => <span aria-hidden className="inline-block size-3 rounded-sm" style={{ background: color }} />;

function StrategyCard({ strategy, color }: { strategy: Strategy; color: string }) {
  const s = strategy.summary;
  const rows: [string, string][] = [
    ["Days traded", String(s.days_traded)],
    ["Trades", String(s.trades)],
    ["Winning days", `${s.win_days} of ${s.days_traded} (${s.win_day_pct.toFixed(0)}%)`],
    ["Average day", percent(s.avg_day_pct, 2)],
    ["Best / worst day", `${percent(s.best_day_pct)} / ${percent(s.worst_day_pct)}`],
    ["Largest drawdown", percent(-s.max_drawdown_pct)],
  ];
  return (
    <article className="rounded-xl border bg-card p-5">
      <h3 className="flex items-center gap-2 font-semibold">
        <Swatch color={color} />
        {strategy.name}
      </h3>
      <p className="mt-2 text-3xl font-bold tracking-tight tabular-nums">{percent(s.total_pnl_pct)}</p>
      <p className="text-sm text-muted-foreground">simple sum since {dayName(s.first_day)}</p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        {rows.map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="text-muted-foreground">{name}</dt>
            <dd className="text-right tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </article>
  );
}

function Panel({ title, note, children }: { title: string; note: string; children: React.ReactNode }) {
  return (
    <section className="space-y-4 rounded-xl border bg-card p-5">
      <div>
        <h2 className="text-xl font-semibold">{title}</h2>
        <p className="text-sm text-muted-foreground">{note}</p>
      </div>
      {children}
    </section>
  );
}

function notes(file: TrackFile): string {
  const other = file.other.map((o) => {
    const s = o.summary;
    return `${o.name}: ${s.trades} trades on ${s.days_traded} days, ${dayName(s.first_day)} to ${dayName(s.last_day)}, ${percent(s.total_pnl_pct)}. Not part of the three strategies; shown so every trade is counted.`;
  });
  const paper = file.left_out?.paper_or_not_executed;
  return [...other, ...(paper ? [`${paper} paper trades are left out.`] : [])].join(" ");
}

function Record({ file }: { file: TrackFile }) {
  const { strategies } = file;
  const names = strategies.map((s) => s.name);
  return (
    <>
      <p className="text-center text-sm text-muted-foreground">
        {file.since_label} {dayName(file.first_day)}. Last trade {dayName(file.as_of)}.{file.generated_at ? ` Updated ${dayName(file.generated_at.slice(0, 10))}.` : ""} Refreshed every weekday evening.
      </p>
      <section className="rounded-xl border border-warning/30 bg-wash-warn p-5">
        <h2 className="font-semibold">What the % means</h2>
        <p className="mt-1 text-sm">{file.definition}</p>
      </section>
      <section aria-label="Summary by strategy" className="grid gap-4 md:grid-cols-3">
        {strategies.map((s, i) => (
          <StrategyCard key={s.id} strategy={s} color={SERIES[i]!} />
        ))}
      </section>
      <Panel title="Running total" note="The sum of daily %, per strategy. A flat stretch is days it did not trade.">
        <ul className="flex flex-wrap gap-4 text-sm">
          {strategies.map((s, i) => (
            <li key={s.id} className="flex items-center gap-2">
              <Swatch color={SERIES[i]!} />
              {s.name}
            </li>
          ))}
        </ul>
        <div role="img" aria-label={`Running total per strategy. ${strategies.map((s) => `${s.name}: ${percent(s.summary.total_pnl_pct)}`).join(". ")}. The table by month below has the values.`}>
          <RunningSumChart strategies={strategies} />
        </div>
      </Panel>
      <Panel title="Every trading day" note="One bar per day the strategy traded. Losing days are shown as they happened.">
        {strategies.map((s, i) => (
          <figure key={s.id}>
            <figcaption className="mb-1 flex items-center gap-2 text-sm font-medium">
              <Swatch color={SERIES[i]!} />
              {s.name}: {s.summary.win_days} of {s.summary.days_traded} days up
            </figcaption>
            <div role="img" aria-label={`Daily result of ${s.name}. Best ${percent(s.summary.best_day_pct)}, worst ${percent(s.summary.worst_day_pct)}.`}>
              <DailyChart strategy={s} color={SERIES[i]!} />
            </div>
          </figure>
        ))}
      </Panel>
      <Panel title="By month" note="The sum of daily % in each month, with the days traded.">
        <DataTable caption="Result by month" columns={["Month", ...names]} rows={monthRows(strategies)} />
        {notes(file) ? <p className="text-sm text-muted-foreground">{notes(file)}</p> : null}
      </Panel>
      {strategies.some((s) => s.robustness) ? (
        <Panel
          title="How robust is it"
          note="A simulated year redraws a year of the strategy's own days, at random, 10,000 times. Only 5% of those years are worse than a 1-in-20 figure."
        >
          <DataTable caption="Robustness by strategy" columns={["Question", ...names]} rows={robustnessRows(strategies)} />
          <p className="text-sm text-muted-foreground">
            Deflated Sharpe: the chance that the daily result is better than the luckiest of that many rule variants with no real edge. All of this is
            in-sample, like the record itself.
          </p>
        </Panel>
      ) : null}
      <p className="text-sm text-muted-foreground">
        {file.disclaimer} The trading system exports totals for each day, and they must match its own books or nothing is published. A scheduled AWS Lambda
        reads only that feed. No prices, symbols, times or position sizes leave the trading system.
      </p>
    </>
  );
}

export function TrackRecord() {
  const saved = useSaved("track_record", readTrack);
  return (
    <>
      <PageHead note="Backtest, not live trading. Not advice." title="Three strategies," accent="every day, good or bad.">
        {saved.data?.lede ?? "The daily backtest of three index-options strategies, in percent only."}
      </PageHead>
      <div className="mx-auto max-w-6xl space-y-6 px-6 pb-14">
        {saved.isPending ? <Loading what="the track record" /> : null}
        {saved.isError ? <Failed>{saved.error.message}</Failed> : null}
        {saved.data ? <Record file={saved.data} /> : null}
      </div>
    </>
  );
}
