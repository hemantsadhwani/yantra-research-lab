import { readFileSync } from "node:fs";
import path from "node:path";
import type { Page } from "@playwright/test";

const data = (name: string) => JSON.parse(readFileSync(path.resolve(import.meta.dirname, `../../public/data/${name}.json`), "utf-8"));
export const saved = data("recorded_run") as { market: { id: string }; events: { event: Record<string, unknown> }[] };
export const card = { ...data("recorded_run").market };
const track = JSON.parse(readFileSync(path.resolve(import.meta.dirname, "track_record.json"), "utf-8"));

type Options = { refuse?: { status: number; error: string; message: string }; cut?: number; down?: boolean };

/** The service, played from a recording: the page is real, only the network is not. */
export async function mockService(page: Page, options: Options = {}) {
  await page.route("**/data/track_record.json", (route) => route.fulfill({ json: track }));
  if (options.down) return page.route("**/api/**", (route) => route.abort());
  await page.route("**/api/health", (route) =>
    route.fulfill({ json: { environment: "dev", models: "bedrock", daily_usd: 0.2, used_usd: 0.03, studies_left: 5 } }));
  await page.route("**/api/markets", (route) =>
    route.fulfill({ json: { markets: ["7F3A2C", "B81D04", "C9E55A"].map((id) => ({ ...card, id, name: `Market ${id}` })) } }));
  await page.route("**/api/markets/*/open-locked-data", (route) =>
    route.fulfill({ json: { opened: false, refused_by: "database", reason: "The locked data opens once per market. A study already used that opening.", first_opened_by: "abc" } }));
  await page.route("**/api/agui", (route) => {
    if (options.refuse) return route.fulfill({ status: options.refuse.status, json: options.refuse });
    const events = saved.events.slice(0, options.cut).map(({ event }) => `data: ${JSON.stringify(event)}\n\n`);
    return route.fulfill({ contentType: "text/event-stream", body: events.join("") });
  });
}
