// Browser tests: two real servers (French and English) on loopback, Chromium only.
// Run with `npm run e2e` from ui/ (Python 3.9+ and `npx playwright install chromium` needed).
import { defineConfig } from "@playwright/test";

const server = (lang, port) => ({
  command: "python3 -m relais",
  cwd: "..",
  url: `http://localhost:${port}/static/style.css`,
  env: { RELAIS_LANG: lang, RELAIS_PORT: String(port), RELAIS_DIR: `.e2e-data/${lang}`, RELAIS_HOST: "127.0.0.1" },
  reuseExistingServer: false,
  timeout: 20_000,
});

export default defineConfig({
  testDir: "e2e",
  // One shared space per server: tests run one after the other.
  workers: 1,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: { browserName: "chromium", viewport: { width: 1280, height: 900 }, trace: "retain-on-failure" },
  projects: [
    { name: "fr", testIgnore: /english/, use: { baseURL: "http://localhost:8790" } },
    { name: "en", testMatch: /english/, use: { baseURL: "http://localhost:8791" } },
  ],
  webServer: [server("fr", 8790), server("en", 8791)],
});
