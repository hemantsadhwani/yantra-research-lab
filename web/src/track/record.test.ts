import { describe, expect, it } from "vitest";
import file from "../../tests/e2e/track_record.json";
import { monthRows, percent, readTrack, robustnessRows, runningSums } from "./record";

const track = readTrack(file);

describe("the track record", () => {
  it("refuses a file it cannot draw", () => {
    expect(() => readTrack({ strategies: [] })).toThrow("cannot read");
    expect(() => readTrack(null)).toThrow("cannot read");
  });

  it("carries each running sum over days without a trade", () => {
    const rows = runningSums(track.strategies);
    expect(rows[0]).toMatchObject({ s0: track.strategies[0]!.days[0]!.cum_pct, s1: null });
    expect(rows.at(-1)!.s0).toBe(track.strategies[0]!.summary.total_pnl_pct);
  });

  it("ends the months with a total", () => {
    const rows = monthRows(track.strategies);
    expect(rows.at(-1)![0]).toBe("Total");
    expect(rows.every((row) => row.length === 4)).toBe(true);
  });

  it("writes signs and gaps in words a reader knows", () => {
    expect([percent(3.14), percent(-2), percent(0)]).toEqual(["+3.1%", "−2.0%", "0.0%"]);
    expect(robustnessRows([{ ...track.strategies[0]!, robustness: null }])[0]).toEqual(["Simulated year: typical", "–"]);
  });
});
