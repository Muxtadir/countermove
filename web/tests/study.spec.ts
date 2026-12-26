import { test, expect } from "@playwright/test";
test("anonymous study counterbalances and exports six decisions", async ({ page }) => {
  await page.goto("/?study");
  await page.getByRole("button", { name: /consent/ }).click();
  for (let i = 0; i <= 6; i++) {
    if (i) await page.getByRole("button", { name: /Begin timed/ }).click();
    await expect(
      page.getByRole("heading", { name: i > 3 ? /AI-assisted/ : /Manual/ }),
    ).toBeVisible();
    await page.locator("[name=conflict]").selectOption("yes");
    await page.locator("[name=days]").fill("0");
    for (const k of ["confidence", "ease"])
      await page.locator("[name=" + k + "]").selectOption("3");
    await page.getByRole("button", { name: "Record decision" }).click();
  }
  const href = await page.getByText("Export CSV").getAttribute("href");
  expect(decodeURIComponent(href!).split("\n")).toHaveLength(7);
});
