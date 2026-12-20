import { test, expect, type Page } from "@playwright/test";

function button(p: Page, name: string | RegExp) {
  return p.getByRole("button", { name, exact: typeof name === "string" });
}
test.beforeEach(async ({ page }) => {
  await page.route("**/api/deal/*/live", (route) => route.abort());
  await page.route("**/api/analyze", (route) => {
    if (route.request().postDataJSON().consent) return route.abort();
    return route.continue();
  });
  await page.goto("/");
  await expect(page.locator(".draft")).toContainText("45 days");
});

test("dashboard separates proposals, invoices, budgets and signed bookings", async ({ page }) => {
  await button(page, "Overview").click();
  await expect(page.locator(".totals")).toContainText("$24,200");
  await expect(page.locator(".totals")).toContainText("$18,000");
  await expect(page.locator(".campaign-row")).toHaveCount(4);
  await page.locator(".priority button").click();
  await expect(page.locator("h1")).toHaveText("Northline");
  await button(page, "Campaigns").click();
  await expect(page.locator(".campaign-row")).toHaveCount(9);
  await page.getByLabel("Campaign sector").selectOption("Food");
  await expect(page.locator(".campaign-row")).toHaveCount(1);
  await page.locator(".campaign-row").click();
  await expect(page.locator("h1")).toHaveText("Brio");
  await expect(page.locator(".decision")).toContainText("payment date");
  await button(page, "Creators").click();
  await button(page, /Maya Ortiz/).click();
  await expect(page.locator(".talent")).toHaveCount(2);
  await button(page, /Atlas/).click();
  await expect(page.locator("h1")).toHaveText("Atlas");
  await button(page, "Activity History").click();
  await expect(page.locator(".activity").first()).toContainText("Atlas");
  await button(page, "Clear history").click();
  await expect(page.locator(".activity")).toHaveCount(0);
});
test("map and X-ray navigate to the exact source, alternatives only select verified terms", async ({
  page,
}) => {
  await button(page, "Deal X-ray").click();
  await expect(page.locator("mark")).toHaveText(
    "We need 90 calendar days of footwear exclusivity, starting on the day it posts.",
  );
  await button(page, "Conflict map").click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: /Northline/ }).click();
  await expect(dialog.locator(".citation")).toContainText("90 calendar days");
  await dialog.getByRole("button", { name: /Fieldwork/ }).click();
  await dialog.locator(".citation").click();
  await expect(page.locator("mark")).toContainText("February 15");
  await button(page, "Compare alternatives").click();
  await expect(dialog.locator(".option")).toHaveCount(2);
  await expect(dialog).toContainText("16 feasible durations");
  await button(page, "Use this duration").click();
  await expect(page.locator(".draft")).toContainText("30 days");
  await expect(page.locator(".draft")).toContainText("January 30");
  await button(page, "Reset").click();
  await expect(page.locator(".draft")).toContainText("45 days");
});
test("Lab recalculates assumptions, handles invalid values and leaves the original deal unchanged", async ({
  page,
}) => {
  const calls: string[] = [];
  page.on("request", (r) => {
    if (/live$|analyze$|solve$/.test(r.url())) calls.push(r.url());
  });
  await button(page, "Negotiation Lab").click();
  const result = page.locator(".lab-result");
  await expect(result).toContainText("45 days");
  await page.getByLabel("Campaign launch").fill("2027-01-02");
  await expect(result).toContainText("44 days");
  await page.getByLabel("Compensation").fill("15000");
  await page.getByRole("combobox", { name: "Deliverable" }).selectOption("Video");
  await page.getByLabel("Quantity").fill("3");
  await expect(result).toContainText("3 × Video · $15,000 total · $5,000 each");
  await page.getByLabel("Minimum days").fill("91");
  await expect(result).toContainText("Check the dates");
  await page.getByLabel("Full duration mandatory").check();
  await expect(result).toContainText("No safe window");
  await page.getByLabel("Include Fieldwork").uncheck();
  await expect(result).toContainText("90 days");
  await button(page, "Reset inputs").click();
  await expect(result).toContainText("45 days");
  await button(page, "Return to deal").click();
  await expect(page.locator(".draft")).toContainText("$12,000");
  expect(calls).toEqual([]);
});
test("personal edits revoke approval, preserve the locked proposal and reject private text", async ({
  page,
}) => {
  await button(page, "Review draft").click();
  const approve = page.getByRole("checkbox");
  await approve.check();
  await button(page, "Warm").click();
  await expect(approve).not.toBeChecked();
  await expect(page.getByLabel("Edit greeting")).toHaveValue("Hi team,");
  await page.getByLabel("Edit closing").fill("Fieldwork $18,000");
  await expect(approve).toBeDisabled();
  await expect(button(page, "Copy reply")).toBeDisabled();
  await page.getByLabel("Edit closing").fill("Many thanks!");
  await approve.check();
  await expect(button(page, "Copy reply")).toBeEnabled();
  await page.keyboard.press("Escape");
  await expect(page.locator(".draft")).toContainText("Many thanks!");
  await expect(page.locator(".draft")).toContainText("45 days");
  await button(page, "Activity History").click();
  await expect(page.locator(".activity").first()).toContainText("Reply approved locally");
});
test("guided tour is provider-free, demonstrates revocation, supports back, reset and skip", async ({
  page,
}) => {
  let live = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/live")) live++;
  });
  await button(page, "Start Guided Demo").click();
  for (let step = 1; step <= 7; step++) {
    await expect(page.locator(".phase-" + step)).toBeVisible();
    if (step === 2) await expect(page.locator("mark")).toContainText("$18,000");
    if (step === 3) await expect(page.getByLabel("Groq analysis")).toContainText("Offline example");
    if (step === 4) await expect(page.locator(".recommend")).toContainText("45 days");
    if (step === 5) await expect(page.locator(".draft")).toContainText("45 days");
    if (step >= 6) {
      await expect(page.locator(".draft")).toHaveCount(0);
      await expect(page.locator(".reply")).toContainText("Draft withdrawn");
      await expect(page.locator("mark")).toContainText("All 90 days are mandatory");
    }
    await expect(button(page, "Copy reply")).toHaveCount(0);
    await page.locator(".guide .primary").click();
  }
  await expect(button(page, "Review draft")).toBeVisible();
  await button(page, "Start Guided Demo").click();
  await button(page, "Check commitments").click();
  await button(page, "Back").click();
  await expect(page.locator(".phase-1")).toBeVisible();
  await button(page, "Skip").click();
  await expect(page.locator(".guide")).toHaveCount(0);
  await expect(page.locator(".draft")).toContainText("45 days");
  expect(live).toBe(0);
});
test("full portfolio, keyboard search and manager privacy", async ({ page }) => {
  await button(page, /All deals · 9/).click();
  await expect(page.locator(".queue-item")).toHaveCount(9);
  await button(page, "Priority").click();
  await page.keyboard.press("/");
  await page.getByRole("searchbox").fill("Rove");
  await button(page, /Rove/).click();
  await expect(page.locator(".msg").nth(1)).toContainText("Manager");
  await expect(page.locator(".msg").nth(1)).toContainText("Private");
  await button(page, "Toggle intelligence").click();
  await expect(page.locator(".decision")).toBeHidden();
  await button(page, "Toggle intelligence").click();
  await expect(page.locator(".decision")).toContainText("capacity");
  await button(page, "Toggle inbox").click();
  await expect(page.locator(".queue")).toBeHidden();
});
test("paste a thread, check speakers and add a follow-up without inference", async ({ page }) => {
  await button(page, "New analysis").click();
  await button(page, "Paste email or thread").click();
  await page
    .getByLabel("Paste conversation")
    .fill("Manager: Could we confirm scope?\nBrand: The brief isn't ready yet.");
  await button(page, "Use conversation").click();
  await expect(page.getByLabel("Sender 1")).toHaveValue("manager");
  await expect(page.getByLabel("Sender 2")).toHaveValue("brand");
  await button(page, "Analyze locally").click();
  await expect(page.locator(".diagnosis")).toContainText("Missing brief");
  await button(page, "Edit thread").click();
  await button(page, "Add message").click();
  await page.getByLabel("Message 3").fill("We're waiting for legal approval.");
  await button(page, "Analyze locally").click();
  await expect(page.locator(".thread .msg")).toHaveCount(3);
  await expect(page.locator(".thread")).toContainText("legal approval");
});
test("mobile portfolio, guided review and map stay inside the viewport", async ({ page }) => {
  for (const width of [375, 820, 1024]) {
    await page.setViewportSize({ width, height: 844 });
    for (const label of [
      "Overview",
      "Campaigns",
      "Creators",
      "Activity History",
      "Negotiation Lab",
      "Deal Inbox",
    ]) {
      await button(page, label).click();
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
        .toBeLessThanOrEqual(width);
    }
  }
  await page.setViewportSize({ width: 375, height: 844 });
  await button(page, "Conflict map").click();
  await expect(page.getByRole("dialog")).toBeInViewport();
  await button(page, "Verify signed record").click();
  await expect(page.locator("mark")).toBeInViewport();
  await button(page, "Start Guided Demo").click();
  await button(page, "Check commitments").click();
  await expect(page.locator("mark")).toBeInViewport();
  await button(page, "Skip").click();
});

test("a failed legal update cannot resurrect the previous offer", async ({ page }) => {
  await page.route("**/api/deal/*/solve", (r) => r.abort(), { times: 1 });
  await button(page, "Replay").click();
  await button(page, /Legal update/).click();
  await expect(page.getByRole("heading", { name: "Recheck required" })).toBeVisible();
  await button(page, "Dismiss").click();
  await expect(page.locator(".draft")).toHaveCount(0);
  await button(page, "Reset to original deal").click();
  await expect(page.locator(".draft")).toContainText("45 days");
});
test("failed custom update stays locked and preserves edited inputs for review", async ({
  page,
}) => {
  await button(page, "New analysis").click();
  await button(page, "Analyze locally").click();
  await button(page, "Edit thread").click();
  await page.getByLabel("Post date").fill("2027-03-10");
  await page.route("**/api/analyze", (r) => r.abort(), { times: 1 });
  await button(page, "Analyze locally").click();
  await expect(page.getByRole("alert")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator(".draft")).toHaveCount(0);
  await button(page, "Edit thread").click();
  await expect(page.getByLabel("Post date")).toHaveValue("2027-03-10");
  await button(page, "Analyze locally").click();
  await expect(page.getByRole("heading", { name: "Draft withdrawn" })).toBeVisible();
});
