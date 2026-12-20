// Capture the real local app at each decision. No mocked responses or outbound requests.
import { chromium, expect } from "@playwright/test";
import { readFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
process.chdir(fileURLToPath(new URL(".", import.meta.url)));
const chapters = JSON.parse(readFileSync("chapters.json", "utf8"));
mkdirSync("build", { recursive: true });
const font = readFileSync(
  "../node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const icon = readFileSync("../public/mark.svg").toString("base64");
const browser = await chromium.launch({ channel: "chrome", args: ["--disable-gpu"] });
try {
  const page = await browser.newPage({
    viewport: { width: 1400, height: 984 },
    reducedMotion: "reduce",
  });
  const stage = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const base = "http://127.0.0.1:8765";
  await page.route("**/*", (r) => {
    const req = r.request();
    if (new URL(req.url()).origin !== base) return r.abort();
    if (req.url().endsWith("/live")) return r.abort();
    return r.continue();
  });
  await page.goto(base);
  const btn = (name) => page.getByRole("button", { name, exact: typeof name === "string" });
  const click = async (name) => btn(name).click();
  const see = async (name) =>
    page.getByText(name, { exact: true }).first().waitFor({ timeout: 30000 });
  async function snap(n, step, element) {
    await page.locator("[aria-busy=true]").waitFor({ state: "detached" });
    await page.evaluate(() => document.fonts.ready);
    if (element)
      await element.evaluate((el) => {
        el.style.outline = "3px solid #8062ff";
        el.style.outlineOffset = "4px";
      });
    const image = (await page.screenshot()).toString("base64");
    if (element)
      await element.evaluate((el) => {
        el.style.outline = "";
        el.style.outlineOffset = "";
      });
    const [section, title] = chapters[n];
    await stage.setContent(
      `<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}body{background:radial-gradient(ellipse at left bottom,#332966,transparent 65%),#16152b;color:white;margin:0;font-family:Inter}main{position:absolute;top:48px;right:42px;overflow:hidden;border-radius:17px;box-shadow:0 18px 65px #11112460}main img{display:block}header{display:flex;align-items:center;gap:15px;font-weight:690;font-size:34px;letter-spacing:-1.6px}aside{width:363px;padding:62px 0 0 54px}article{position:absolute;top:345px}b{color:#bcaeff;font-size:20px;letter-spacing:2px;text-transform:uppercase}h1{max-width:362px;font-size:48px;font-weight:620;line-height:1.12;letter-spacing:-2.3px;text-wrap:balance}footer{position:absolute;bottom:73px;width:345px;font-size:19px;color:#dddaf9}i{display:block;margin:22px 0 0;height:5px;background:#ffffff24}i:before{content:"";display:block;background:#ae9dff;height:5px;width:${(100 * (n + 1)) / chapters.length}%}</style><aside><header><img src="data:image/svg+xml;base64,${icon}" width="51">Countermove</header><article><b>${section}</b><h1>${title}</h1></article><footer>Rescue the stalled deal<br><br>${n >= 11 ? "Synthetic data · Saved AI" : "Synthetic data · Demo"}<i></i></footer></aside><main><img src="data:image/png;base64,${image}"></main>`,
    );
    await stage.evaluate(() => document.fonts.ready);
    await stage.bringToFront();
    await stage.screenshot({ path: `build/${n}-${step}.png` });
    await page.bringToFront();
    console.log(n, step);
  }
  await see("Counter with 45 days");
  await snap(0, 0);
  await snap(0, 1, page.locator(".status"));
  await click("90 days");
  await snap(1, 0);
  await click("at least 30 days");
  await snap(1, 1);
  await click("Highlight evidence A3");
  await snap(2, 0);
  await click(/signed Fieldwork booking/);
  await snap(2, 1);
  await page.locator(".proof summary").click();
  await snap(3, 0, page.locator(".graph"));
  await snap(3, 1, page.locator(".proof"));
  await click("Review draft");
  await snap(4, 0);
  await page.getByRole("checkbox").check();
  await snap(4, 1);
  await page.keyboard.press("Escape");
  await page.locator(".proof summary").click();
  await click("Test scenario");
  await click("Feb 10");
  await see("Counter with 40 days");
  await snap(5, 0, btn("Feb 10"));
  await snap(5, 1, page.locator(".recommend"));
  await click("Jan 31");
  await see("Counter with 30 days");
  await snap(6, 0, btn("Jan 31"));
  await snap(6, 1, page.locator(".counter"));
  await click("Jan 30");
  await see("Draft withdrawn");
  await snap(7, 0, btn("Jan 30"));
  await snap(7, 1, page.locator(".blocked"));
  await click("Reset demo");
  await see("Counter with 45 days");
  await click("Replay");
  await snap(8, 0);
  await click(/Legal update/);
  await see("Draft withdrawn");
  await snap(8, 1, page.locator(".replaced"));
  await click(/Forma/);
  await see("Reply on hold");
  await snap(9, 0);
  await click("Dec 21");
  await snap(9, 1, page.locator(".deadline"));
  await click("Dec 22");
  await see("Reply overdue");
  await snap(10, 0);
  await click("Preview draft");
  await snap(10, 1);
  await page.keyboard.press("Escape");
  await click(/Northline/);
  await see("Counter with 45 days");
  await snap(11, 0, btn("Synthetic demo"));
  await click("Synthetic demo");
  await snap(11, 1);
  const response = page.waitForResponse((r) => r.url().includes("/saved?step=3"));
  await click("Load saved review");
  const data = await (await response).json();
  expect(data.provider).toBe("codex_cli");
  expect(data.is_live).toBe(false);
  expect(data.feasibility.best.exclusivity_days).toBe(45);
  await see("Saved review");
  await snap(12, 0, page.locator(".review-banner"));
  await page.locator(".review-checks").scrollIntoViewIfNeeded();
  await snap(12, 1, page.locator(".review-checks"));
  await click("at least 30 days");
  await snap(13, 0);
  await click("Review draft");
  await snap(13, 1);
} finally {
  await browser.close();
}
