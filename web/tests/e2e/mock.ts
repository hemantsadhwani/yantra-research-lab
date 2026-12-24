import { readFileSync } from "node:fs";
import path from "node:path";
import type { Page } from "@playwright/test";

const data = (name: string) => JSON.parse(readFileSync(path.resolve(import.meta.dirname, `../../public/data/${name}.json`), "utf-8"));
export const saved = data("recorded_run") as { market: { id: string }; events: { event: Record<string, unknown> }[] };
export const card = { ...data("recorded_run").market };
const track = JSON.parse(readFileSync(path.resolve(import.meta.dirname, "track_record.json"), "utf-8"));

type Options = { refuse?: { status: number; error: string; message: string }; cut?: number; down?: boolean; signIn?: boolean; unwell?: boolean };

// The mocked sign-in page sits on the same address, so the page's strict policy stays as it is.
const HERE = "http://localhost:4174";
const part = (value: object) => Buffer.from(JSON.stringify(value)).toString("base64url");
const idToken = `${part({ alg: "RS256" })}.${part({ sub: "1", iss: `${HERE}/cognito`, aud: "app", exp: 4e9, iat: 1, "cognito:username": "asha" })}.x`;
export const lastView = saved.events.findLast(({ event }) => event.type === "STATE_SNAPSHOT")!.event.snapshot as { idea: string; market: string };
export const KEPT = { id: "20261224T100000-abc", at: "2026-12-24T10:00:00+00:00", by: "asha" };

/** Cognito's page and the team's studies. The service answers only a call with the token. */
async function mockSignIn(page: Page) {
  await page.route("**/cognito/oauth2/authorize?*", (route) => {
    const asked = new URL(route.request().url()).searchParams;
    return route.fulfill({ status: 302, headers: { location: `${asked.get("redirect_uri")}?code=one-time&state=${asked.get("state")}` } });
  });
  await page.route("**/cognito/oauth2/token", (route) =>
    route.fulfill({ json: { access_token: "access", id_token: idToken, token_type: "Bearer", expires_in: 3600 } }));
  await page.route("**/cognito/logout?*", (route) => route.fulfill({ status: 302, headers: { location: `${HERE}/` } }));
  await page.route("**/api/studies**", (route) => {
    if (route.request().headers().authorization !== "Bearer access")
      return route.fulfill({ status: 401, json: { error: "signed_out", message: "You are not signed in. Sign in again." } });
    if (route.request().url().endsWith("/studies"))
      return route.fulfill({ json: { space: "north", studies: [{ ...KEPT, idea: lastView.idea, market: lastView.market, decision: "survived" }] } });
    return route.fulfill({ json: { at: KEPT.at, by: KEPT.by, study: lastView } });
  });
}

/** The service, played from a recording: the page is real, only the network is not. */
export async function mockService(page: Page, options: Options = {}) {
  await page.route("**/data/track_record.json", (route) => route.fulfill({ json: track }));
  if (options.signIn) await mockSignIn(page);
  if (options.down) return page.route("**/api/**", (route) => route.abort());
  await page.route("**/api/health", (route) =>
    options.unwell ? route.fulfill({ status: 500 }) : route.fulfill({ json: { environment: "dev", models: "bedrock", daily_usd: 0.2, used_usd: 0.03, studies_left: 5, sign_in: options.signIn ? { page: `${HERE}/cognito`, client: "app" } : null } }));
  await page.route("**/api/markets", (route) =>
    route.fulfill({ json: { markets: ["7F3A2C", "B81D04", "C9E55A"].map((id) => ({ ...card, id, name: `Market ${id}` })) } }));
  await page.route("**/api/markets/*/open-locked-data", (route) =>
    route.fulfill({ json: { opened: false, refused_by: "database", reason: "The locked data opens once per market. A study already used that opening.", first_opened_by: "abc" } }));
  await page.route("**/api/agui", (route) => {
    if (options.refuse) return route.fulfill({ status: options.refuse.status, json: options.refuse });
    const events = saved.events.slice(0, options.cut).map(({ event }) => `data: ${JSON.stringify(event)}\n\n`);
    if (route.request().headers().authorization) events.splice(-1, 0, `data: ${JSON.stringify({ type: "CUSTOM", name: "kept", value: { id: KEPT.id } })}\n\n`);
    return route.fulfill({ contentType: "text/event-stream", body: events.join("") });
  });
}
