// The track-record file, as the daily job writes it (track_record/build.py in this repo). That job
// is plain Python without a schema, so this reader checks the parts the page needs.
export type Day = { date: string; trades: number; wins: number; pnl_pct: number; cum_pct: number };
export type Month = { month: string; pnl_pct: number; days: number };
export type Summary = {
  first_day: string; last_day: string; days_traded: number; trades: number; win_days: number; win_day_pct: number;
  total_pnl_pct: number; avg_day_pct: number; best_day_pct: number; worst_day_pct: number; max_drawdown_pct: number;
};
export type Robustness = {
  monte_carlo?: { year_median?: number; year_p5?: number; drawdown_p95?: number };
  drawdown?: { largest?: number; current?: number };
  deflated_sharpe?: { probability?: number; trials?: number };
  halves?: { first?: number; second?: number };
};
export type Strategy = { id: string; name: string; summary: Summary; days: Day[]; months: Month[]; robustness?: Robustness | null };
export type TrackFile = {
  kind: string; title: string; lede: string; since_label: string; definition: string; disclaimer: string; generated_at?: string;
  first_day: string; as_of: string; strategies: Strategy[]; other: Omit<Strategy, "days">[];
  left_out?: { paper_or_not_executed?: number };
};

/** The file, or an error when it does not have the shape this page draws. */
export function readTrack(data: unknown): TrackFile {
  const file = data as TrackFile;
  const whole = Array.isArray(file?.strategies) && file.strategies.length > 0 && file.strategies.every((s) => s.summary && Array.isArray(s.days) && Array.isArray(s.months));
  if (!whole) throw new Error("The track record arrived in a shape this page cannot read.");
  return { ...file, other: file.other ?? [] };
}

export const percent = (value: number, digits = 1) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)}%`;

const format = (iso: string, options: Intl.DateTimeFormatOptions) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { ...options, timeZone: "UTC" });
export const dayName = (iso: string) => format(iso, { day: "numeric", month: "short", year: "numeric" });
export const monthName = (month: string) => format(`${month}-01`, { month: "short", year: "numeric" });

export type Point = { date: string } & Record<string, number | string | null>;

/** One row per trading day of any strategy, with each strategy's running sum so far. */
export function runningSums(strategies: Strategy[]): Point[] {
  const dates = [...new Set(strategies.flatMap((s) => s.days.map((d) => d.date)))].sort();
  const sums = strategies.map((s) => new Map(s.days.map((d) => [d.date, d.cum_pct])));
  const last: (number | null)[] = strategies.map(() => null);
  return dates.map((date) => {
    const row: Point = { date };
    sums.forEach((sum, i) => {
      last[i] = sum.get(date) ?? last[i]!;
      row[`s${i}`] = last[i]!;
    });
    return row;
  });
}

const whole = (value: number | undefined) => (value === undefined || value === null ? "–" : percent(value, 0));

/** The robustness table: one row per question, one column per strategy. */
export function robustnessRows(strategies: Strategy[]): string[][] {
  const row = (name: string, read: (r: Robustness) => string) => [name, ...strategies.map((s) => (s.robustness ? read(s.robustness) : "–"))];
  return [
    row("Simulated year: typical", (r) => whole(r.monte_carlo?.year_median)),
    row("Simulated year: 1-in-20 bad", (r) => whole(r.monte_carlo?.year_p5)),
    row("Drawdown: largest so far", (r) => whole(r.drawdown?.largest)),
    row("Drawdown: now", (r) => whole(r.drawdown?.current)),
    row("Drawdown: 1-in-20 year", (r) => whole(r.monte_carlo?.drawdown_p95)),
    row("Deflated Sharpe", (r) => (r.deflated_sharpe?.probability === undefined ? "–" : `${Math.round(100 * r.deflated_sharpe.probability)}% (vs ${r.deflated_sharpe.trials} variants)`)),
    row("First half / second half", (r) => (r.halves?.first === undefined ? "–" : `${whole(r.halves.first)} / ${whole(r.halves.second)}`)),
  ];
}

/** Sum of daily % per month, one column per strategy, and the totals. */
export function monthRows(strategies: Strategy[]): string[][] {
  const months = [...new Set(strategies.flatMap((s) => s.months.map((m) => m.month)))].sort();
  const cell = (s: Strategy, month: string) => {
    const found = s.months.find((m) => m.month === month);
    return found ? `${percent(found.pnl_pct)} (${found.days} d)` : "–";
  };
  return [
    ...months.map((month) => [monthName(month), ...strategies.map((s) => cell(s, month))]),
    ["Total", ...strategies.map((s) => `${percent(s.summary.total_pnl_pct)} (${s.summary.days_traded} d)`)],
  ];
}
