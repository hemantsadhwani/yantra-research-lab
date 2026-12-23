import { useState } from "react";
import type { MarketCard } from "@/api/types";
import type { RunState } from "./run";

/** Which market is picked, which one was studied, and which are closed. A market closes when its true
 *  answer is on the page (or the service says it is used), and the pick moves on to an open one. */
export function useMarkets(dealt: MarketCard[], run: RunState, saved: boolean) {
  const [choice, setChoice] = useState<string | null>(null);
  const [studied, setStudied] = useState<string | null>(null);
  const [before, setBefore] = useState<string[]>([]);
  const justClosed = !saved && (run.view?.truth != null || run.refused === "market_used");
  const closed = justClosed && studied ? [...before, studied] : before;
  const open = dealt.filter((market) => !closed.includes(market.id));
  const picked = open.find((market) => market.id === choice)?.id ?? open[0]?.id ?? null;
  /** Call before the study on the page is replaced or cleared, so a closed market stays closed. */
  const leave = () => setBefore(closed);
  return {
    picked,
    studied,
    closed,
    leave,
    pick: (id: string) => (leave(), setChoice(id)),
    begin: () => (leave(), setStudied(picked)),
  };
}
