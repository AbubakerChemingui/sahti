// Browser tests of the web client (e2e/README.md): Chromium against a live server on a throwaway database.
// @ts-check
const path = require("path");
const { defineConfig, devices } = require("@playwright/test");

const PORT = process.env.SAHTI_E2E_PORT || "8090";
// The Python that runs the app, with requirements.txt installed: an active virtual environment's `python` by default.
const PYTHON = process.env.SAHTI_E2E_PYTHON || "python";
const DB = path.join(__dirname, ".tmp", "e2e.db");
// Read by the tests' database helper (tests/helpers.js), in every worker.
process.env.SAHTI_E2E_DB = DB;
process.env.SAHTI_E2E_PYTHON = PYTHON;

module.exports = defineConfig({
  testDir: "./tests",
  workers: 1,               // one server and one database for every test
  forbidOnly: !!process.env.CI,
  retries: 0,               // a flaky test is fixed, not retried
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: `http://127.0.0.1:${PORT}`,
    reducedMotion: "reduce",
    trace: process.env.CI ? "retain-on-failure" : "off",
  },
  webServer: {
    command: `"${PYTHON}" serve.py`,   // quoted: a path such as C:\Program Files\… has spaces
    cwd: __dirname,
    url: `http://127.0.0.1:${PORT}/api/v1/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      SAHTI_E2E_DB: DB,
      SAHTI_E2E_PORT: PORT,
      SAHTI_PUBLIC_DEPLOYMENT: "false",
      SAHTI_SCRYPT_N: "1024",                  // quick password hashing: the accounts are throwaway
      SAHTI_AUTH_REQUESTS_PER_MINUTE: "1000",  // every test signs up from the same address
      SAHTI_USER_REQUESTS_PER_MINUTE: "10000",
      SAHTI_CONSULTATIONS_PER_HOUR: "1000",
    },
  },
});
