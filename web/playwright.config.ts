import { defineConfig, devices } from "@playwright/test";

// Default: the built app with the strict policy, and /api mocked in the browser. The "real" project
// runs only when BASE_URL is set, for example against the dev copy.
const real = process.env.BASE_URL;

export default defineConfig({
  testDir: "tests/e2e",
  outputDir: "test-results",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: { trace: "retain-on-failure" },
  ...(real ? {} : { webServer: { command: "npm run build && npm run preview", url: "http://localhost:4174", reuseExistingServer: false, timeout: 180_000 } }),
  projects: [
    { name: "mocked", testIgnore: /real\//, use: { ...devices["Desktop Chrome"], baseURL: "http://localhost:4174" } },
    ...(real ? [{ name: "real", testMatch: /real\/.*\.spec\.ts/, use: { ...devices["Desktop Chrome"], baseURL: real } }] : []),
  ],
});
