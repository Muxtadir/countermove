// No model calls. Validate the public web app, browser traffic and a rejected input.
import { chromium, expect } from "@playwright/test";
const origin = "https://countermove-muxtadir.onrender.com";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
  });
  const exposed = /gsk_[a-zA-Z0-9_-]{20,}|GROQ_API_KEY|Bearer\s+[a-zA-Z0-9_.-]{16,}/i;
  const check = (text) => {
    if (exposed.test(text)) leaked = true;
  };
  let leaked = false,
    external = false,
    errors = 0;
  const scans = [];
  page.on("console", (m) => check(m.text()));
  page.on("pageerror", () => errors++);
  page.on("request", (r) => {
    if (new URL(r.url()).origin !== origin) external = true;
    check(r.url() + JSON.stringify(r.headers()) + (r.postData() || ""));
  });
  page.on("response", (r) => {
    check(JSON.stringify(r.headers()));
    if (/javascript|text|json/.test(r.headers()["content-type"] || ""))
      scans.push(r.text().then(check));
  });
  const press = (name) => page.getByRole("button", { name, exact: true }).click();
  await page.goto(origin, { timeout: 120000 });
  await press("Synthetic demo");
  await press("View offline Groq example");
  await expect(page.getByLabel("Groq analysis")).toContainText("Offline example");
  await expect(page.locator(".draft")).toContainText("45 days");
  await press("Reset");
  await expect(page.getByRole("button", { name: "Try Groq AI" })).toBeVisible();
  await page.screenshot({ path: "test-results/public-mobile.png", fullPage: true });
  await press("New analysis");
  await page.getByLabel("Message 1").fill("Just saying hello.");
  await page.getByLabel("Use Groq for this analysis").check();
  const failed = page.waitForResponse((r) => r.url().endsWith("/api/analyze"));
  await press("Approve & analyze with Groq");
  expect((await failed).status()).toBe(502);
  await expect(page.getByRole("alert")).toContainText("synthetic brand negotiation");
  await press("Analyze offline instead");
  await expect(page.getByRole("button", { name: "Local rules", exact: true })).toBeVisible();
  await Promise.all(scans);
  if (leaked || external || errors) throw Error("Browser safety check failed");
  console.log(
    scans.length,
    "public responses checked. Console, headers and requests clean. No cross-origin traffic. Recorded replay and offline recovery passed.",
  );
} finally {
  await browser.close();
}
