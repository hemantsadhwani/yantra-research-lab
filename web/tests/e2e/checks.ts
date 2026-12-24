// What every page is checked for.
import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

export async function serious(page: Page) {
  await page.evaluate(() => scrollTo(0, 0)); // a control half under the sticky header would count as too small
  const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  return found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`);
}

/** Everything a first visit must not do: log an error, break the policy, or load from another site. */
export function watch(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("request", (r) => new URL(r.url()).hostname !== "localhost" && problems.push(`left the site: ${r.url()}`));
  return problems;
}
