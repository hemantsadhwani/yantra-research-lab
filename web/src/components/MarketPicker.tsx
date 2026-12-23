import { Lock } from "lucide-react";
import { cn } from "@agentic/console-kit/cn";
import type { MarketCard } from "@/api/types";

const WIDTH = 240;
const HEIGHT = 72;

/** The open part of the prices as a line, then a hatched box where the locked years are. */
function PriceLine({ market }: { market: MarketCard }) {
  const low = Math.min(...market.line);
  const span = Math.max(...market.line) - low || 1;
  const open = WIDTH * (market.years / (market.years + market.locked_years));
  const points = market.line.map((price, i) => {
    const x = (i / (market.line.length - 1)) * (open - 4);
    const y = 4 + (1 - (price - low) / span) * (HEIGHT - 8);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} aria-hidden="true" className="h-auto w-full">
      <polyline points={points.join(" ")} fill="none" strokeWidth="1.5" strokeLinejoin="round" className="stroke-series-1" />
      <rect x={open} y="0" width={WIDTH - open} height={HEIGHT} rx="4" className="fill-muted stroke-input" strokeDasharray="3 3" />
      <g transform={`translate(${open + (WIDTH - open) / 2 - 7} ${HEIGHT / 2 - 7})`}>
        <Lock width={14} height={14} className="stroke-muted-foreground" />
      </g>
    </svg>
  );
}

export function MarketPicker({ markets, picked, onPick, disabled }: { markets: MarketCard[]; picked: string | null; onPick: (id: string) => void; disabled: boolean }) {
  return (
    <fieldset disabled={disabled}>
      <legend className="mb-2 text-sm font-semibold">1. Pick a hidden market</legend>
      <div className="grid gap-3 sm:grid-cols-3">
        {markets.map((market) => (
          <label
            key={market.id}
            className={cn(
              "cursor-pointer space-y-2 rounded-xl border bg-card p-3 focus-within:ring-2 focus-within:ring-ring hover:border-ring",
              picked === market.id && "border-primary bg-wash-info",
              disabled && "cursor-default opacity-70",
            )}
          >
            <span className="flex items-center gap-2 text-sm font-medium">
              <input type="radio" name="market" value={market.id} checked={picked === market.id} onChange={() => onPick(market.id)} className="size-4 accent-primary" />
              {market.name}
            </span>
            <PriceLine market={market} />
            <span className="block text-xs text-muted-foreground">
              {market.years} years to study, {market.locked_years} locked
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
