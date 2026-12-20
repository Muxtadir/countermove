// Explicit real-network smoke test. No route interception, saved success or synthetic latency.
import { chromium, expect } from "@playwright/test";
const url = new URL(process.argv[2]);
if (
  process.argv[3] !== "--approve" ||
  !(
    url.origin === "http://127.0.0.1:8765" ||
    (url.protocol === "https:" && url.hostname.endsWith(".onrender.com"))
  )
)
  throw Error("Pass the Countermove origin and --approve");
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({ viewport: { width: 1366, height: 920 } });
  await page.goto(url.href, { timeout: 120000 });
  const click = (name) => page.getByRole("button", { name, exact: true }).click();
  const banner = page.getByLabel("Groq analysis");
  for (const attempt of [1, 2]) {
    await click("Try Groq AI");
    const pending = page.waitForResponse((r) => r.url().endsWith("/live"), { timeout: 120000 });
    await click("Approve & analyze with Groq");
    const res = await pending;
    if (!res.ok()) throw Error("Groq API path failed with status " + res.status());
    const body = await res.json();
    const info = body.inference;
    if (
      body.provider !== "groq" ||
      !info ||
      info.http_status !== 200 ||
      !info.ai_wording ||
      body.feasibility.best.exclusivity_days !== 45 ||
      body.rejected_quotes !== 0 ||
      body.is_live === info.cached ||
      (attempt === 2 && !info.cached)
    )
      throw Error("Unverified Groq response");
    console.log(
      attempt,
      body.backend,
      info.model,
      info.http_status,
      info.elapsed_ms,
      info.cached ? "cache hit" : "live request",
    );
    await expect(banner).toContainText(info.model);
    await expect(banner).toContainText((info.elapsed_ms / 1000).toFixed(3));
    await expect(banner).toContainText(info.cached ? "Cached" : "Live");
    await expect(page.locator(".draft")).toContainText("$12,000");
    await expect(page.locator(".draft")).not.toContainText(/Fieldwork|18,000|February 15/);
    if (attempt === 1) {
      await page.screenshot({ path: "test-results/groq.png", fullPage: true });
      await click("Reset");
    }
  }
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.reload();
  await expect(page.getByRole("button", { name: "Try Groq AI" })).toBeVisible();
} finally {
  await browser.close();
}
