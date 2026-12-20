// Opt-in live smoke. Uses only fictional data on the local server.
import { chromium, expect } from "@playwright/test";
if (process.argv[2] !== "--approve") throw Error("Approve the synthetic Groq check explicitly.");
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const press = (name) => page.getByRole("button", { name, exact: true }).click();
  await page.goto("http://127.0.0.1:8765/");
  await press("New analysis");
  await page.getByLabel("Brand", { exact: true }).fill("Plum Harbor");
  await page.getByLabel("Creator", { exact: true }).fill("Cleo Tate");
  await press("Paste email or thread");
  await page
    .getByLabel("Paste conversation")
    .fill(
      "Brand: We can offer $7,350 for one Reel on May 1, 2027. We need 60 calendar days of skincare exclusivity starting on the day it posts.\nBrand: We prefer the full 60 days but can consider any term of at least 20 days. Same fee and launch date.",
    );
  await press("Use conversation");
  await page.getByLabel("Signed brand", { exact: true }).fill("Cedar Rain");
  await page.getByLabel("Post date").fill("2027-06-04");
  for (const legal of [false, true]) {
    if (legal) {
      await press("Edit thread");
      await press("Add message");
      await page
        .getByLabel("Message 3")
        .fill(
          "Update from legal. All 60 days are mandatory, and we can't allow exceptions or move the launch.",
        );
    }
    await page.getByLabel("Use Groq for this analysis").check();
    const pending = page.waitForResponse((r) => r.url().endsWith("/api/analyze"), {
      timeout: 125000,
    });
    await press("Approve & analyze with Groq");
    const response = await pending;
    const data = await response.json();
    console.log(
      legal ? "amendment" : "offer",
      response.status(),
      data.backend,
      data.inference?.model,
      data.inference?.http_status,
      data.inference?.elapsed_ms,
      data.feasibility?.best?.exclusivity_days,
      data.draft?.status,
    );
    if (
      !response.ok() ||
      !data.is_live ||
      data.inference.http_status !== 200 ||
      data.rejected_quotes
    )
      throw Error("No verified live analysis");
    if (legal) {
      if (data.feasibility.best || data.draft.brand_facing_text) throw Error("Did not withdraw");
      await expect(page.getByRole("heading", { name: "Draft withdrawn" })).toBeVisible();
    } else {
      if (!data.inference.ai_wording || data.feasibility.best?.exclusivity_days !== 34)
        throw Error("No verified AI wording or incorrect duration");
      await expect(page.locator(".draft")).toContainText("$7,350");
      await expect(page.locator(".draft")).not.toContainText("Cedar Rain");
      await page.screenshot({ path: ".countermove/review/live.png" });
    }
  }
} finally {
  await browser.close();
}
