import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { mockService } from "./mock";

const IDEA = "Buy oversold dips and sell the bounce";
const PAGES = [["/", "Can an AI find a pattern"], ["/research", "What did it try"], ["/scorecard", "How often is it wrong"], ["/track-record/", "Three strategies"]] as const;

async function runStudy(page: Page) {
  await page.getByRole("button", { name: IDEA }).click();
  await expect(page.getByRole("region", { name: "The true answer" })).toBeVisible();
}

async function serious(page: Page) {
  await page.evaluate(() => scrollTo(0, 0)); // a control half under the sticky header would count as too small
  const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  return found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`);
}

/** Everything a first visit must not do: log an error, break the policy, or load from another site. */
function watch(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("request", (r) => new URL(r.url()).hostname !== "localhost" && problems.push(`left the site: ${r.url()}`));
  return problems;
}

for (const colorScheme of ["light", "dark"] as const)
  for (const width of [1280, 375])
    test.describe(`${colorScheme}, ${width} px`, () => {
      test.use({ colorScheme, viewport: { width, height: 900 }, contextOptions: { reducedMotion: "reduce" } }); // read the settled page, not a fade-in
      for (const [path, heading] of PAGES)
        test(`${path} is clean and accessible`, async ({ page }) => {
          const problems = watch(page);
          await mockService(page);
          await page.goto(path);
          await expect(page.getByRole("heading", { level: 1 })).toContainText(heading);
          await expect(page.getByRole("status")).toHaveCount(0); // nothing is still loading
          if (path === "/") await runStudy(page);
          expect(await serious(page)).toEqual([]);
          expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
          expect(problems).toEqual([]);
        });
    });

test("a study: steps, verdict, truth, and the lock that will not open twice", async ({ page }) => {
  await mockService(page);
  await page.goto("/");
  await page.getByRole("radio", { name: "Market B81D04" }).check();
  await runStudy(page);
  await expect(page.locator('[data-node="Verdict"]')).toHaveAttribute("data-state", "done");
  await expect(page.getByRole("region", { name: "Verdict" })).toContainText("Survived");
  await page.getByRole("button", { name: "Try to open it again" }).click();
  await expect(page.getByText("Refused by the database.")).toBeVisible();
  await page.getByRole("button", { name: /model calls/ }).click();
  await expect(page.getByRole("cell", { name: "Doubts the result" }).first()).toBeVisible();
});

test("a market closes when its answer is shown, and the pick moves on", async ({ page }) => {
  await mockService(page);
  await page.goto("/");
  await runStudy(page);
  await expect(page.getByRole("radio", { name: "Market 7F3A2C" })).toBeDisabled();
  await expect(page.getByText("Closed: you have seen its answer")).toHaveCount(1);
  await expect(page.getByRole("radio", { name: "Market B81D04" })).toBeChecked();
  const next = page.waitForRequest("**/api/agui");
  await runStudy(page);
  expect((await next).postDataJSON().forwardedProps).toEqual({ market: "B81D04" });
  await expect(page.getByRole("radio", { name: "Market C9E55A" })).toBeChecked();
  await runStudy(page);
  await expect(page.getByText("You have seen the answer to all three markets")).toBeVisible();
  await expect(page.getByRole("button", { name: IDEA })).toBeDisabled();
  await page.getByRole("button", { name: "Deal three new markets" }).click();
  await expect(page.getByRole("region", { name: "The true answer" })).toHaveCount(0);
});

test("a market the service calls used is closed on the page too", async ({ page }) => {
  await mockService(page, { refuse: { status: 409, error: "market_used", message: "This market already had its study." } });
  await page.goto("/");
  await page.getByRole("button", { name: IDEA }).click();
  await expect(page.getByRole("alert")).toContainText("already had its study");
  await expect(page.getByRole("radio", { name: "Market 7F3A2C" })).toBeDisabled();
  await expect(page.getByRole("radio", { name: "Market B81D04" })).toBeChecked();
});

test("the request carries the idea and the market, nothing else", async ({ page }) => {
  await mockService(page);
  await page.goto("/");
  await page.getByLabel("2. Type a trading idea").fill("Buy new highs");
  const sent = page.waitForRequest("**/api/agui");
  await page.getByRole("button", { name: "Run the study" }).click();
  const body = (await sent).postDataJSON();
  expect(body.messages[0].content).toBe("Buy new highs");
  expect(body.forwardedProps).toEqual({ market: "7F3A2C" });
});

test("when the day's budget is spent, a saved study plays and says so", async ({ page }) => {
  await mockService(page, { refuse: { status: 429, error: "daily_cap", message: "Today's budget for live studies is used up." } });
  await page.goto("/");
  await page.getByRole("button", { name: IDEA }).click();
  await expect(page.getByRole("alert")).toContainText("budget");
  await page.getByRole("button", { name: "Play a saved study instead" }).click();
  await expect(page.getByText("It is not running now.")).toBeVisible();
  await page.getByRole("button", { name: "Go to the end" }).click();
  await expect(page.getByRole("region", { name: "The true answer" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Try to open/ })).toHaveCount(0);
});

test("a dropped connection is said, not hidden", async ({ page }) => {
  await mockService(page, { cut: 20 });
  await page.goto("/");
  await page.getByRole("button", { name: IDEA }).click();
  await expect(page.getByRole("alert")).toContainText("connection dropped");
});

test("without the service, the saved pages still work", async ({ page }) => {
  await mockService(page, { down: true });
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("could not be reached");
  await page.getByRole("link", { name: "Research" }).click();
  await page.getByRole("button", { name: /^Run 2/ }).click();
  await expect(page.getByText("this market holds a real pattern").first()).toBeVisible();
});

test("the old address leads to the new page", async ({ page }) => {
  await mockService(page);
  await page.goto("/research-lab/");
  await expect(page).toHaveURL(/\/research$/);
});
