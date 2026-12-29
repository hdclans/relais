// Browser tests: real servers on loopback, Chromium only. Two in the open mode (French and English), one
// behind a password, one behind a password in the language of the browser, two behind a fake OpenID Connect provider (the second accepts another account only).
// Run with `npm run e2e` from ui/ (Python 3.9+ and `npx playwright install chromium` needed).
import { defineConfig } from "@playwright/test";
import { ACCOUNT, PASSWORD } from "./e2e/helpers.js";

const server = (lang, port, name = lang, env = {}) => ({
  command: "python3 -m teampaste",
  cwd: "..",
  url: `http://localhost:${port}/static/style.css`,
  env: { TEAMPASTE_LANG: lang, TEAMPASTE_PORT: String(port), TEAMPASTE_DIR: `.e2e-data/${name}`, TEAMPASTE_HOST: "127.0.0.1", ...env },
  reuseExistingServer: false,
  timeout: 20_000,
});

const ISSUER_PORT = 8795;
const CLIENT_SECRET = "e2e-client-secret";
const oidc = (port, allow) => ({
  TEAMPASTE_AUTH: "oidc", TEAMPASTE_URL: `http://localhost:${port}`, TEAMPASTE_OIDC_ISSUER: `http://localhost:${ISSUER_PORT}`,
  TEAMPASTE_OIDC_CLIENT_ID: "teampaste", TEAMPASTE_OIDC_CLIENT_SECRET: CLIENT_SECRET, TEAMPASTE_OIDC_ALLOW: allow,
});
const provider = {
  command: `python3 tests/fake_idp.py --port ${ISSUER_PORT} --client-id teampaste --client-secret ${CLIENT_SECRET} --user ${ACCOUNT}`,
  cwd: "..",
  url: `http://localhost:${ISSUER_PORT}/.well-known/openid-configuration`,
  reuseExistingServer: false,
  timeout: 20_000,
};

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
    { name: "fr", testIgnore: /english|auth|language/, use: { baseURL: "http://localhost:8790" } },
    { name: "en", testMatch: /english/, use: { baseURL: "http://localhost:8791" } },
    { name: "auto", testMatch: /language/, use: { baseURL: "http://localhost:8796" } },
    { name: "password", testMatch: /auth/, grep: /password mode/, use: { baseURL: "http://localhost:8792" } },
    { name: "oidc", testMatch: /auth/, grep: /oidc mode/, use: { baseURL: "http://localhost:8793" } },
  ],
  webServer: [
    server("fr", 8790),
    server("en", 8791),
    server("fr", 8792, "password", { TEAMPASTE_AUTH: "password", TEAMPASTE_PASSWORD: PASSWORD }),
    server("en", 8793, "oidc", oidc(8793, "@corp.fr")),
    server("fr", 8794, "oidc-refused", oidc(8794, "bob@corp.fr")),
    server("auto", 8796, "auto", { TEAMPASTE_AUTH: "password", TEAMPASTE_PASSWORD: PASSWORD }),
    provider,
  ],
});
