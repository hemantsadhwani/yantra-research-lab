import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, XAxis, YAxis } from "recharts";
import { ChartContainer, ChartTooltip, type ChartConfig } from "@agentic/console-kit/chart";
import { dayName, monthName, percent, runningSums, type Day, type Strategy } from "./record";

export const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"];
const tick = (date: string) => monthName(date.slice(0, 7));

function Box({ title, lines }: { title: string; lines: [string, string][] }) {
  return (
    <div className="rounded-lg border bg-popover px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold">{title}</p>
      {lines.map(([name, value]) => (
        <p key={name} className="flex justify-between gap-4 tabular-nums">
          <span>{name}</span>
          <b>{value}</b>
        </p>
      ))}
    </div>
  );
}

export function RunningSumChart({ strategies }: { strategies: Strategy[] }) {
  const config: ChartConfig = Object.fromEntries(strategies.map((s, i) => [`s${i}`, { label: s.name, color: SERIES[i] }]));
  return (
    <ChartContainer config={config} className="aspect-auto h-80 w-full" initialDimension={{ width: 640, height: 320 }}>
      <LineChart data={runningSums(strategies)} margin={{ top: 8, right: 12, bottom: 4, left: 4 }} accessibilityLayer={false}>
        <CartesianGrid vertical={false} stroke="var(--grid)" />
        <XAxis dataKey="date" tickFormatter={tick} minTickGap={48} tickLine={false} axisLine={false} />
        <YAxis tickFormatter={(v: number) => `${v}%`} width={56} tickLine={false} axisLine={false} />
        <ReferenceLine y={0} stroke="var(--input)" />
        <ChartTooltip
          content={({ active, payload, label }) =>
            active && payload?.length ? (
              <Box title={dayName(String(label))} lines={strategies.map((s, i) => [s.name, typeof payload[0]?.payload[`s${i}`] === "number" ? percent(payload[0].payload[`s${i}`]) : "not started"])} />
            ) : null
          }
        />
        {strategies.map((s, i) => (
          <Line key={s.id} dataKey={`s${i}`} name={s.name} type="linear" stroke={SERIES[i]} strokeWidth={2} dot={false} isAnimationActive={false} />
        ))}
      </LineChart>
    </ChartContainer>
  );
}

export function DailyChart({ strategy, color }: { strategy: Strategy; color: string }) {
  return (
    <ChartContainer config={{ pnl_pct: { label: strategy.name, color } }} className="aspect-auto h-36 w-full" initialDimension={{ width: 640, height: 144 }}>
      <BarChart data={strategy.days} margin={{ top: 4, right: 12, bottom: 0, left: 4 }} accessibilityLayer={false}>
        <CartesianGrid vertical={false} stroke="var(--grid)" />
        <XAxis dataKey="date" tickFormatter={tick} minTickGap={48} tickLine={false} axisLine={false} />
        <YAxis tickFormatter={(v: number) => `${v}%`} width={56} tickLine={false} axisLine={false} tickCount={4} />
        <ReferenceLine y={0} stroke="var(--input)" />
        <ChartTooltip
          cursor={{ fill: "var(--muted)" }}
          content={({ active, payload }) => {
            const day = payload?.[0]?.payload as Day | undefined;
            return active && day ? (
              <Box title={dayName(day.date)} lines={[["Day", percent(day.pnl_pct, 2)], ["Trades (winning)", `${day.trades} (${day.wins})`], ["Running sum", percent(day.cum_pct)]]} />
            ) : null;
          }}
        />
        <Bar dataKey="pnl_pct" fill={color} isAnimationActive={false} />
      </BarChart>
    </ChartContainer>
  );
}
