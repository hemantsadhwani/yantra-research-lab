import { useQuery } from "@tanstack/react-query";
import type { Deal, Health, OpenAttempt, Problem } from "./types";

const UNREACHABLE = "The service could not be reached. Try again in a moment.";

/** The service's own words for a refusal, or a plain sentence when it sent none. */
export async function problemOf(response: Response): Promise<Problem | null> {
  try {
    const body = (await response.json()) as Partial<Problem>;
    return typeof body.message === "string" && body.error ? (body as Problem) : null;
  } catch {
    return null;
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!response.ok) throw new Error((await problemOf(response))?.message ?? UNREACHABLE);
  return (await response.json()) as T;
}

export const useHealth = () => useQuery({ queryKey: ["health"], queryFn: () => call<Health>("/api/health"), staleTime: 30_000 });

export const useDeal = () =>
  useQuery({ queryKey: ["deal"], queryFn: () => call<Deal>("/api/markets", { method: "POST" }), staleTime: Infinity });

export const tryToOpen = (market: string) => call<OpenAttempt>(`/api/markets/${encodeURIComponent(market)}/open-locked-data`, { method: "POST" });

/** Saved data: files that ship with the page (and the daily track record, which a job rewrites). */
export const useSaved = <T,>(name: string, read: (data: unknown) => T = (data) => data as T) =>
  useQuery({ queryKey: ["saved", name], queryFn: async () => read(await call<unknown>(`/data/${name}.json`, { cache: "no-cache" })), staleTime: Infinity });
