import { expect, test, type Page } from "@playwright/test";
import { serious, watch } from "./checks";
import { lastView, mockService } from "./mock";

const IDEA = "Buy oversold dips and sell the bounce";

/** Make the sign-in this tab holds an old one. */
const endIt = (page: Page) =>
  page.evaluate(() => {
    const key = Object.keys(sessionStorage).find((name) => name.startsWith("oidc.user:"))!;
    sessionStorage.setItem(key, JSON.stringify({ ...JSON.parse(sessionStorage.getItem(key)!), expires_at: 1 }));
  });

async function signIn(page: Page, from = "/") {
  await mockService(page, { signIn: true });
  await page.goto(from);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Sign out asha" })).toBeVisible();
}

test("signing in brings the person back to the page they left", async ({ page }) => {
  await signIn(page, "/scorecard");
  await expect(page).toHaveURL(/\/scorecard$/); // and the one-time code is gone from the address
});

test("a study run while signed in is kept, and opens again", async ({ page }) => {
  await signIn(page);
  const sent = page.waitForRequest("**/api/agui");
  await page.getByRole("button", { name: IDEA }).click();
  expect((await sent).headers().authorization).toBe("Bearer access");
  await page.getByRole("link", { name: "Open it in My studies" }).click();
  await expect(page.getByRole("heading", { level: 2, name: lastView.idea })).toBeVisible();
  await expect(page.getByRole("region", { name: "The true answer" })).toBeVisible();
  await page.getByRole("link", { name: "All studies" }).click();
  await expect(page.getByText("Only people in this team can see these.")).toBeVisible();
  await page.getByRole("link", { name: lastView.idea }).click();
  await expect(page.getByRole("region", { name: "Verdict" })).toBeVisible();
});

test("a visitor sends no token, and nothing is kept", async ({ page }) => {
  await mockService(page, { signIn: true });
  await page.goto("/");
  const sent = page.waitForRequest("**/api/agui");
  await page.getByRole("button", { name: IDEA }).click();
  expect((await sent).headers().authorization).toBeUndefined();
  await expect(page.getByRole("region", { name: "The true answer" })).toBeVisible();
  await expect(page.getByText("This study is kept")).toHaveCount(0);
  await page.goto("/my-studies");
  await expect(page.getByRole("button", { name: "Sign in to see them" })).toBeVisible();
});

test("signing out forgets the token", async ({ page }) => {
  await signIn(page);
  await page.getByRole("button", { name: "Sign out asha" }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
  expect(await page.evaluate(() => Object.keys(sessionStorage).filter((key) => key.includes("user")))).toEqual([]);
});

// Mocked calls switch the browser's back/forward cache off, so the event it sends is made here.
test("the Back button does not bring private studies back after sign-out", async ({ page }) => {
  await signIn(page, "/my-studies");
  await expect(page.getByRole("link", { name: lastView.idea })).toBeVisible();
  await page.route("**/cognito/logout?*", (route) => route.fulfill({ status: 204 })); // the page stays, as the cache would keep it
  await page.getByRole("button", { name: "Sign out asha" }).click();
  await expect(page.getByRole("button", { name: "Sign in to see them" })).toBeVisible();
  await expect(page.getByRole("link", { name: lastView.idea })).toHaveCount(0);
  const again = page.waitForEvent("load");
  await page.evaluate(() => void dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true })));
  await again; // it starts afresh
});

test("when the sign-in has ended, the page says so", async ({ page }) => {
  await signIn(page);
  await page.route("**/api/studies**", (route) => route.fulfill({ status: 401, json: { error: "signed_out", message: "Your sign-in has ended. Sign in again." } }));
  await page.getByRole("link", { name: "My studies" }).click();
  await expect(page.getByRole("alert")).toContainText("Your sign-in has ended");
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
});

test("an ended sign-in never turns a person into a visitor unseen", async ({ page }) => {
  await signIn(page);
  await endIt(page);
  await page.getByRole("link", { name: "Scorecard" }).click();
  await page.getByRole("link", { name: "Try it" }).click();
  const sent = page.waitForRequest("**/api/agui");
  await page.getByRole("button", { name: IDEA }).click();
  expect((await sent).headers().authorization).toBe("Bearer access"); // the service then says that it has ended
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Your sign-in has ended");
});

test("when the service cannot say, a signed-in person waits and no study is lost", async ({ page }) => {
  await signIn(page);
  await page.route("**/api/health", (route) => route.fulfill({ status: 500 }));
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("could not be checked");
  await expect(page.getByRole("button", { name: IDEA })).toBeDisabled();
});

test("a visitor can still run a study when the health check fails", async ({ page }) => {
  await mockService(page, { unwell: true });
  await page.goto("/");
  await page.getByRole("button", { name: IDEA }).click();
  await expect(page.getByRole("region", { name: "The true answer" })).toBeVisible();
});

test("signing out reaches the other tabs", async ({ page, context }) => {
  await signIn(page);
  const other = await context.newPage();
  await signIn(other, "/my-studies");
  await expect(other.getByRole("link", { name: lastView.idea })).toBeVisible();
  await page.getByRole("button", { name: "Sign out asha" }).click();
  await expect(other.getByRole("alert")).toContainText("another tab");
  await expect(other.getByRole("link", { name: lastView.idea })).toHaveCount(0);
});

test("a sign-in that failed is said, not hidden", async ({ page }) => {
  await mockService(page, { signIn: true });
  await page.goto("/?error=access_denied&state=made-up");
  await expect(page.getByRole("alert")).toContainText("did not finish");
});

test("a console without sign-in shows no button for it", async ({ page }) => {
  await mockService(page);
  await page.goto("/my-studies");
  await expect(page.getByText("Sign-in is not available here.")).toBeVisible();
  await expect(page.getByRole("button", { name: /Sign in/ })).toHaveCount(0);
});

for (const colorScheme of ["light", "dark"] as const)
  for (const width of [1280, 375])
    test.describe(`${colorScheme}, ${width} px`, () => {
      test.use({ colorScheme, viewport: { width, height: 900 }, contextOptions: { reducedMotion: "reduce" } });
      test("the kept studies are clean and accessible", async ({ page }, info) => {
        const problems = watch(page);
        await signIn(page, "/my-studies");
        await expect(page.getByRole("link", { name: lastView.idea })).toBeVisible();
        expect(await serious(page)).toEqual([]);
        await page.screenshot({ path: info.outputPath("list.png") });
        await page.getByRole("link", { name: lastView.idea }).click();
        await expect(page.getByRole("region", { name: "Verdict" })).toBeVisible();
        expect(await serious(page)).toEqual([]);
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
        expect(problems).toEqual([]);
      });
    });
