import { useQuery } from "@tanstack/react-query";
import { noteRefusal, signedHeaders } from "@/auth/token";
import type { Deal, Health, KeptStudies, KeptStudy, OpenAttempt, Problem } from "./types";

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
    response = await fetch(path, path.startsWith("/api/") ? { ...init, headers: signedHeaders() } : init);
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!response.ok) {
    const message = (await problemOf(response))?.message ?? UNREACHABLE;
    noteRefusal(response.status, message);
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const useHealth = () => useQuery({ queryKey: ["health"], queryFn: () => call<Health>("/api/health"), staleTime: 30_000 });

export const useDeal = () =>
  useQuery({ queryKey: ["deal"], queryFn: () => call<Deal>("/api/markets", { method: "POST" }), staleTime: Infinity });

export const tryToOpen = (market: string) => call<OpenAttempt>(`/api/markets/${encodeURIComponent(market)}/open-locked-data`, { method: "POST" });

/** What the signed-in person's team kept. The key's first word clears both at sign-out. */
export const KEPT = "kept";
export const useKeptStudies = () => useQuery({ queryKey: [KEPT, "all"], queryFn: () => call<KeptStudies>("/api/studies") });
export const useKeptStudy = (id: string) =>
  useQuery({ queryKey: [KEPT, id], queryFn: () => call<KeptStudy>(`/api/studies/${encodeURIComponent(id)}`), staleTime: Infinity });

/** Saved data: files that ship with the page (and the daily track record, which a job rewrites). */
export const useSaved = <T,>(name: string, read: (data: unknown) => T = (data) => data as T) =>
  useQuery({ queryKey: ["saved", name], queryFn: async () => read(await call<unknown>(`/data/${name}.json`, { cache: "no-cache" })), staleTime: Infinity });
