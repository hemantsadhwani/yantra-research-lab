import { describe, expect, it } from "vitest";
import recorded from "../../public/data/recorded_run.json";
import type { RecordedRun, StudyView } from "@/api/types";
import { board } from "./board";
import { fold, IDLE, playSaved, type RunState } from "./run";

const run = recorded as unknown as RecordedRun;
const after = (events: Record<string, unknown>[]) => events.reduce(fold, { ...IDLE, status: "running" } as RunState);
const upTo = (step: string, type: string) => {
  const events = run.events.map((e) => e.event);
  return after(events.slice(0, events.findIndex((e) => e.type === type && e.stepName === step) + 1));
};

describe("the board", () => {
  it("starts empty", () => {
    expect(Object.values(board(IDLE)).every((node) => node.state === "idle")).toBe(true);
  });

  it("shows the step at work, and the ones before it as done", () => {
    const nodes = board(upTo("plan", "STEP_STARTED"));
    expect([nodes.understand.state, nodes.plan.state, nodes.data.state]).toEqual(["done", "active", "idle"]);
  });

  it("keeps the test node at work between two of its steps", () => {
    expect(board(upTo("run", "STEP_FINISHED")).test.state).toBe("active");
  });

  it("ends with every node done", () => {
    const done = after(run.events.map((e) => e.event));
    expect(done.status).toBe("done");
    expect(Object.values(board(done)).every((node) => node.state === "done")).toBe(true);
  });

  it("says which steps an early stop did not need", () => {
    const view = { verdict: { decision: "stopped" }, rounds: [], trials: 0, plan: null, reading: null, report: null } as unknown as StudyView;
    const nodes = board({ ...IDLE, status: "done", finished: ["intake", "plan", "review_plan", "finalize"], view });
    expect([nodes.data.state, nodes.test.state, nodes.verdict.state]).toEqual(["unused", "unused", "stopped"]);
  });
});

describe("a saved study", () => {
  it("goes straight to its end when asked", async () => {
    const seen: RunState[] = [];
    const skip = new AbortController();
    skip.abort();
    await playSaved(run, (state) => seen.push(state), new AbortController().signal, skip.signal);
    expect(seen.at(-1)?.status).toBe("done");
    expect(seen.at(-1)?.view?.truth).toBeTruthy();
  });
});
