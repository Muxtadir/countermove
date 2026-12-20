import { defineConfig } from "@playwright/test";

// Run against the same-origin production build, with the local API already started.
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  reporter: "list",
  use: {
    baseURL: process.env.COUNTERMOVE_BASE_URL ?? "http://127.0.0.1:8765",
    channel: "chrome",
    viewport: { width: 1366, height: 900 },
    timezoneId: "America/Los_Angeles",
    reducedMotion: "reduce",
    screenshot: "only-on-failure",
  },
});
