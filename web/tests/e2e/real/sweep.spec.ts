import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
for (const colorScheme of ["light", "dark"] as const)
  for (const width of [1280, 375])
    for (const path of ["/", "/research", "/scorecard", "/track-record/", "/research-lab/"])
      test(`${colorScheme} ${width} ${path}`, async ({ browser, baseURL }) => {
        const page = await (await browser.newContext({ baseURL, colorScheme, viewport: { width, height: 900 }, reducedMotion: "reduce" })).newPage();
        const problems: string[] = [];
        page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
        page.on("pageerror", (e) => problems.push(e.message));
        page.on("requestfailed", (r) => problems.push(`failed: ${r.url()}`));
        await page.goto(path);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        await expect(page.getByRole("status")).toHaveCount(0);
        const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
        expect(axe.violations.map((v) => v.id)).toEqual([]);
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
        expect(problems).toEqual([]);
        await page.screenshot({ path: `test-results/live/${colorScheme}_${width}_${path.replaceAll("/", "")}.png` });
      });
