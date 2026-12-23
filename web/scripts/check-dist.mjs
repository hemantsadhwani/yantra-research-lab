// The built page may hold no inline script, no inline style and nothing from another site: the
// policy in csp.json would block it. Part of `npm run build`.
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../dist/index.html", import.meta.url), "utf-8").replace(/<!--[\s\S]*?-->/g, "");
const rules = [
  [/<script\b[^>]*>\s*\S[\s\S]*?<\/script>/i, "inline script"],
  [/<style\b/i, "inline style element"],
  [/<[a-z][^>]*\sstyle\s*=/i, "style attribute"],
  [/<[a-z][^>]*\son[a-z]+\s*=/i, "inline event handler"],
  [/<(script|link|img)\b[^>]*(src|href)\s*=\s*["'](https?:)?\/\//i, "file from another site"],
];
const problems = rules.filter(([pattern]) => pattern.test(html)).map(([, name]) => name);
if (problems.length) {
  console.error(`dist/index.html breaks the policy: ${problems.join(", ")}`);
  process.exit(1);
}
console.log("dist/index.html keeps the policy");
