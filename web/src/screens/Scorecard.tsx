// "Scorecard": the tests the rules had to pass, with the ones they missed.
import { cn } from "@agentic/console-kit/cn";
import { DataTable } from "@agentic/console-kit/data-table";
import { formatUsd } from "@agentic/console-kit/format";
import { StatusPill } from "@agentic/console-kit/status-pill";
import { useSaved } from "@/api/client";
import type { ScorecardData, Share } from "@/api/types";
import { Failed, Loading, PageHead } from "@/components/states";

const RESULTS = "https://github.com/hemantsadhwani/yantra-research-lab/blob/main/results/README.md";

/** One share as a bar on 0 to `full` percent, with its 95% range as a thin line. */
function ShareBar({ share, full, now }: { share: Share; full: number; now: boolean }) {
  const at = (percent: number) => `${(100 * Math.min(percent, full)) / full}%`;
  return (
    <span aria-hidden className="relative block h-5 w-full rounded bg-muted">
      <span className={cn("absolute inset-y-0 left-0 rounded", now ? "bg-series-1" : "bg-input")} style={{ width: at(share.percent) }} />
      <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-foreground" style={{ left: at(share.low ?? 0), right: `calc(100% - ${at(share.high ?? 0)})` }} />
    </span>
  );
}

function Compare({ title, target, rows, full }: { title: string; target: string; rows: { rule: string; share: Share }[]; full: number }) {
  return (
    <figure className="rounded-xl border bg-card p-5">
      <figcaption>
        <h3 className="font-semibold">{title}</h3>
        <p className="text-sm text-muted-foreground">{target}</p>
      </figcaption>
      <dl className="mt-4 space-y-4">
        {rows.map(({ rule, share }, i) => (
          <div key={rule}>
            <dt className="text-sm text-ink2">{rule}</dt>
            <dd className="mt-1 space-y-1">
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <b className="text-2xl tabular-nums">{share.percent}%</b>
                <span className="text-sm text-muted-foreground tabular-nums">
                  {share.count} of {share.of} · 95% range {share.low} to {share.high}%
                </span>
              </span>
              <ShareBar share={share} full={full} now={i === rows.length - 1} />
            </dd>
          </div>
        ))}
      </dl>
    </figure>
  );
}

function Section({ title, pill, children }: { title: string; pill?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-2xl font-bold">{title}</h2>
        {pill}
      </div>
      {children}
    </section>
  );
}

function Tables({ data }: { data: ScorecardData }) {
  const model = data.choosers.at(-1)!;
  const mark = `${data.chooser_mark} times`;
  return (
    <>
      <Section title="500 new markets, one run" pill={<StatusPill tone="good">Passed</StatusPill>}>
        <p className="max-w-3xl text-ink2">
          300 markets with nothing in them, 200 with a real pattern. Each got four ideas. The pass marks were written down first. This test used rules in
          place of the models.
        </p>
        <div className="grid gap-4 md:grid-cols-2">
          <Compare title="Empty markets approved by mistake" target="Lower is better. The pass mark: at most 2%." full={10} rows={data.rules.map((r) => ({ rule: r.rule, share: r.noise_approved }))} />
          <Compare title="Real patterns found" target="Higher is better. The pass mark: at least 70%." full={100} rows={data.rules.map((r) => ({ rule: r.rule, share: r.patterns_found }))} />
        </div>
        <p className="text-sm text-muted-foreground">Fewer mistakes has a price: the stricter rule also misses more real patterns.</p>
      </Section>

      <Section title="20 markets, with the models">
        <p className="max-w-3xl text-ink2">Ten with a pattern, ten without. Picking the best-looking result approves four empty markets. Yantra approves none.</p>
        <DataTable
          caption="Twenty markets with a known answer"
          columns={["Who", "Real patterns found", "Empty markets approved", "Settings tried", "Model cost"]}
          rows={data.benchmark.map((row) => [row.who, row.found, row.noise, row.trials, formatUsd(row.usd)])}
        />
      </Section>

      <Section title="Who should pick the next study?" pill={<StatusPill tone="warn">Missed by a little</StatusPill>}>
        <p className="max-w-3xl text-ink2">
          Three ways to choose, on {model.goals} new goals. The mark, written down first, was {mark} the best simple rule. The small decision model reached{" "}
          {model.times_the_rule} times, so it missed. The simple rule stays the default.
        </p>
        <DataTable
          caption="Three ways to choose the next study"
          columns={["Who picks", "Real patterns per 1,000 settings", "Against the rule", "95% range", "Empty markets approved"]}
          rows={data.choosers.map((row) => [row.who, row.per_1000_trials, `${row.times_the_rule} times`, `${row.low} to ${row.high}`, `${row.noise_percent}%`])}
        />
        <p className="max-w-3xl text-sm text-ink2">
          Its chances are honest. On average it said {data.said_percent}%, and {data.happened_percent}% survived.
        </p>
      </Section>
    </>
  );
}

export function Scorecard() {
  const saved = useSaved<ScorecardData>("scorecard");
  return (
    <>
      <PageHead note="Measured on markets with a known answer" title="How often is it wrong?" accent="We planted the answers, so we can count.">
        On real prices nobody can say which verdict was right. On made-up markets we can. Every test here is in the repo, with the command that runs it again.
      </PageHead>
      <div className="mx-auto max-w-6xl space-y-12 px-6 pb-14">
        {saved.isPending ? <Loading what="the scorecard" /> : null}
        {saved.isError ? <Failed>{saved.error.message}</Failed> : null}
        {saved.data ? <Tables data={saved.data} /> : null}
        <p className="text-sm">
          <a href={RESULTS} className="text-primary underline underline-offset-2">
            All results, their limits and how to repeat them
          </a>
        </p>
      </div>
    </>
  );
}
