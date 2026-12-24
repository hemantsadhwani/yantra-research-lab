// Two people in two teams, on a real deployment with real sign-in. Each runs one study (about two US cents
// together). An admin makes the two accounts first and removes them after; see docs/runbooks/people-and-teams.md.
//   BASE_URL=https://<console> PEOPLE='{"<name in team north>":"<password>","<name in team south>":"<password>"}'
import { expect, test, type Browser } from "@playwright/test";

const people = Object.entries(JSON.parse(process.env.PEOPLE ?? "{}") as Record<string, string>);
test.skip(people.length !== 2, "PEOPLE is not set");
test.setTimeout(170_000);

type Visit = Awaited<ReturnType<typeof studyOf>>;

/** Sign in on Cognito's own page, run one study, and open what was kept. */
async function studyOf(browser: Browser, name: string, password: string) {
  const page = await (await browser.newContext()).newPage();
  const problems: string[] = [];
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  await page.goto("/");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL(/amazoncognito\.com/);
  await page.locator('input[name="username"]:visible').fill(name);
  await page.locator('input[name="password"]:visible').fill(password);
  await page.locator('input[name="signInSubmitButton"]:visible').click();
  await expect(page.getByRole("button", { name: `Sign out ${name}` })).toBeVisible({ timeout: 30_000 });
  const asked = page.waitForRequest("**/api/agui");
  await page.getByRole("button", { name: "Buy oversold dips and sell the bounce" }).click();
  const token = (await asked).headers().authorization!;
  await page.getByRole("link", { name: "Open it in My studies" }).click({ timeout: 140_000 });
  await expect(page.getByRole("region", { name: "The true answer" })).toBeVisible();
  const id = decodeURIComponent(page.url().split("/").at(-1)!);
  expect(problems).toEqual([]);
  return { page, token, id };
}

test("two teams keep their studies apart", async ({ browser, request }) => {
  const [north, south] = (await Promise.all(people.map(([name, password]) => studyOf(browser, name, password)))) as [Visit, Visit];
  const list = async (token: string) => (await (await request.get("/api/studies", { headers: { authorization: token } })).json()) as { space: string; studies: { id: string }[] };
  const [ofNorth, ofSouth] = [await list(north.token), await list(south.token)];
  expect([ofNorth.space, ofSouth.space]).toEqual(["north", "south"]);
  expect(ofNorth.studies.map((s) => s.id)).toContain(north.id);
  expect(ofNorth.studies.map((s) => s.id)).not.toContain(south.id);
  expect(ofSouth.studies.map((s) => s.id)).not.toContain(north.id);
  for (const [id, token, status] of [[north.id, north.token, 200], [north.id, south.token, 404], [south.id, north.token, 404]] as const)
    expect((await request.get(`/api/studies/${id}`, { headers: { authorization: token } })).status()).toBe(status);
  const last = north.token.at(-10) === "A" ? "B" : "A";
  const changed = `${north.token.slice(0, -10)}${last}${north.token.slice(-9)}`;
  for (const headers of [{}, { authorization: changed }] as Record<string, string>[])
    expect((await request.get("/api/studies", { headers })).status()).toBe(401);
  await north.page.goto(`/my-studies/${south.id}`); // the other team's address, typed by hand
  await expect(north.page.getByRole("alert")).toContainText("no such study");
  await north.page.getByRole("button", { name: /^Sign out/ }).click();
  await expect(north.page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible({ timeout: 30_000 });
});
