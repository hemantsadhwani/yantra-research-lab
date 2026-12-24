// One study on the page. The service sends AG-UI events; this file folds them into one picture.
// A live run and a saved run go through the same fold, so a recording cannot look better than life.
import { EventType } from "@ag-ui/core";
import { readSse } from "@agentic/console-kit/sse";
import { problemOf } from "@/api/client";
import { noteRefusal, signedHeaders } from "@/auth/token";
import type { Problem, RecordedRun, StudyView } from "@/api/types";

export type StepName = "intake" | "plan" | "review_plan" | "data" | "research" | "run" | "critique" | "decide" | "finalize" | "report";
export type RunState = {
  status: "idle" | "running" | "done" | "error";
  /** the step at work now, and every step that finished, in order */
  step: string | null;
  finished: string[];
  view: StudyView | null;
  error: string | null;
  /** why the service refused to start, when it did */
  refused: Problem["error"] | null;
  /** the id it was kept under for a signed-in person; null when keeping it failed; undefined for a visitor */
  kept?: string | null;
};

export const IDLE: RunState = { status: "idle", step: null, finished: [], view: null, error: null, refused: null };
export const DROPPED = "The connection dropped before the study ended. Nothing was approved.";
const UNREACHABLE = "The service could not be reached. Try again in a moment.";

type Event = Record<string, unknown>;

/** The next picture after one event. Unknown events change nothing. */
export function fold(state: RunState, event: Event): RunState {
  switch (event.type) {
    case EventType.STEP_STARTED:
      return { ...state, step: String(event.stepName) };
    case EventType.STEP_FINISHED:
      return { ...state, step: null, finished: [...state.finished, String(event.stepName)] };
    case EventType.STATE_SNAPSHOT:
      return { ...state, view: event.snapshot as StudyView };
    case EventType.CUSTOM:
      return event.name === "kept" ? { ...state, kept: (event.value as { id: string | null }).id } : state;
    case EventType.RUN_FINISHED:
      return { ...state, status: "done", step: null };
    case EventType.RUN_ERROR:
      return { ...state, status: "error", step: null, error: String(event.message) };
    default:
      return state;
  }
}

function runInput(idea: string, market: string) {
  const id = () => crypto.randomUUID();
  return {
    threadId: id(), runId: id(), state: {}, tools: [], context: [],
    messages: [{ id: id(), role: "user", content: idea }],
    forwardedProps: { market },
  };
}

export async function runLive(idea: string, market: string, emit: (state: RunState) => void, signal: AbortSignal) {
  let state: RunState = { ...IDLE, status: "running" };
  const set = (next: RunState) => {
    state = next;
    if (!signal.aborted) emit(state);
  };
  set(state);
  try {
    const response = await fetch("/api/agui", {
      method: "POST", signal, body: JSON.stringify(runInput(idea, market)),
      headers: { "content-type": "application/json", accept: "text/event-stream", ...signedHeaders() },
    });
    if (!response.ok || !response.body) {
      const problem = await problemOf(response);
      noteRefusal(response.status, problem?.message ?? UNREACHABLE);
      return set({ ...state, status: "error", error: problem?.message ?? UNREACHABLE, refused: problem?.error ?? null });
    }
    for await (const message of readSse(response.body)) set(fold(state, JSON.parse(message.data) as Event));
    if (state.status === "running") set({ ...state, status: "error", step: null, error: DROPPED });
  } catch {
    if (!signal.aborted) set({ ...state, status: "error", step: null, error: state.view ? DROPPED : UNREACHABLE });
  }
}

const wait = (ms: number, signal: AbortSignal) =>
  new Promise<void>((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => (clearTimeout(timer), resolve()), { once: true });
  });

/** Play a saved study at the speed it had, or go straight to its end. */
export async function playSaved(saved: RecordedRun, emit: (state: RunState) => void, signal: AbortSignal, skip: AbortSignal) {
  let state: RunState = { ...IDLE, status: "running" };
  emit(state);
  let before = 0;
  for (const { at_ms, event } of saved.events) {
    if (!skip.aborted && at_ms > before) await wait(at_ms - before, skip);
    if (signal.aborted) return;
    before = at_ms;
    state = fold(state, event);
    if (!skip.aborted || state.status !== "running") emit(state);
  }
}
