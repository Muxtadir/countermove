import { chromium, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
const dir = new URL("../../.countermove/review/", import.meta.url).pathname;
await mkdir(dir, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 920 },
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(7000);
  const problems = [];
  page.on("pageerror", (err) => problems.push(err.message));
  page.on("request", (r) => {
    if (!r.url().startsWith("http://127.0.0.1:8765/") || r.url().endsWith("/live"))
      problems.push("unexpected request");
  });
  const press = (name) => page.getByRole("button", { name, exact: true }).click();
  const shot = async (name) => {
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: dir + name + ".png" });
    console.log(
      name,
      await page.evaluate(() => [
        innerWidth,
        document.documentElement.scrollWidth,
        document.documentElement.scrollHeight,
      ]),
    );
  };
  await page.goto("http://127.0.0.1:8765/");
  await page.waitForSelector(".draft");
  await shot("inbox");
  await press("Deal X-ray");
  await shot("analysis");
  await press("Conflict map");
  await shot("map");
  await press("Close");
  await press("Compare alternatives");
  await shot("alternatives");
  await press("Close");
  await press("Review draft");
  await press("Warm");
  await shot("composer");
  await press("Close");
  await press("Overview");
  await shot("overview");
  await press("Negotiation Lab");
  await page.waitForSelector(".lab-result>strong");
  await shot("lab");
  await press("Deal Inbox");
  await press("Start Guided Demo");
  for (let i = 1; i <= 7; i++) {
    await page.waitForSelector(".phase-" + i);
    await shot("guide-" + i);
    await page.locator(".guide .primary").click();
  }
  await page.waitForSelector(".draft");
  for (const width of [1280, 1024, 820, 390, 320]) {
    await page.setViewportSize({ width, height: width < 500 ? 844 : 800 });
    await shot(width === 390 ? "mobile" : "size-" + width);
  }
  expect(problems).toEqual([]);
} finally {
  await browser.close();
}
