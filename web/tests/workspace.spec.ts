import { expect, test, type Page } from "@playwright/test";

const button = (page: Page, name: string | RegExp) =>
  page.getByRole("button", { name, exact: typeof name === "string" });

async function openWorkspace(page: Page) {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Northline" })).toBeVisible();
  await expect(page.getByText("Counter with 45 days", { exact: true })).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  // Fail closed even if the developer has a real model credential configured.
  await page.route("**/api/deal/*/live", (route) => route.abort());
});

test("timeline and term citations highlight the exact supporting words", async ({ page }) => {
  await openWorkspace(page);
  await expect(button(page, "Synthetic demo")).toBeVisible();
  await expect(button(page, "45 days")).toHaveAttribute("title", "Jan 1 – Feb 14");
  await button(page, "90 days").click();
  const evidence = page.locator("mark");
  await expect(evidence).toHaveText("We need 90 calendar days of footwear exclusivity");
  await button(page, "at least 30 days").click();
  await expect(evidence).toHaveText("can consider any term of at least 30 days");
  await button(page, /signed Fieldwork booking/).click();
  await expect(evidence).toContainText("Fieldwork on February 15, 2027");
  await button(page, "Clear evidence B1").click();
  await expect(evidence).toHaveCount(0);
  await button(page, "Deal terms").click();
  await button(page, /We can do \$12,000 for one Reel/).click();
  await expect(evidence).toHaveText("We can do $12,000 for one Reel");
});

test("approval gates copying, excludes private facts and expires on a change", async ({ page }) => {
  // Use an isolated in-page clipboard so a test cannot overwrite the user's clipboard.
  await page.addInitScript(() => {
    let clipboard = "";
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: async (text: string) => {
          clipboard = text;
        },
        readText: async () => clipboard,
      },
    });
  });
  await openWorkspace(page);
  await button(page, "Review draft").click();
  const review = page.getByRole("dialog", { name: "Review reply" });
  await expect(button(page, "Copy reply")).toBeDisabled();
  await review.getByRole("checkbox").check();
  await button(page, "Copy reply").click();
  await expect(button(page, "Copied")).toBeVisible();
  const text = await page.evaluate(() => navigator.clipboard.readText());
  expect(text).toContain("$12,000");
  expect(text).toContain("45 days");
  expect(text).toContain("February 14");
  expect(text).not.toMatch(/Fieldwork|18,000|February 15|other shoe|Internal reasoning/i);
  await page.keyboard.press("Escape");
  await expect(page.getByText("Approved locally")).toBeVisible();
  await button(page, "Adjust").click();
  await page.getByRole("combobox", { name: /Counteroffer/ }).selectOption("37");
  await expect(page.getByText("Counter with 37 days")).toBeVisible();
  await button(page, "Review draft").click();
  await expect(review.getByRole("checkbox")).not.toBeChecked();
  await expect(button(page, "Copy reply")).toBeDisabled();
  await expect(review).toContainText("February 6");
});

test("a legal update withdraws the old offer, replay and reset restore the correct turn", async ({
  page,
}) => {
  await openWorkspace(page);
  await button(page, "Replay").click();
  await button(page, /Initial offer/).click();
  await expect(page.getByRole("heading", { name: "Draft withdrawn" })).toBeVisible();
  await expect(button(page, /Thread 1/)).toBeVisible();
  await button(page, /Flexible terms/).click();
  await expect(button(page, "Preview draft")).toBeVisible();
  await button(page, "Preview draft").click();
  await expect(page.getByRole("dialog", { name: "Preview only" })).toBeVisible();
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await expect(button(page, "Copy reply")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await button(page, /Legal update/).click();
  await expect(page.getByText("Replaced by the legal update")).toBeVisible();
  await expect(page.getByText("No safe window")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Draft withdrawn" })).toBeVisible();
  await expect(button(page, /Review draft|Preview draft/)).toHaveCount(0);
  await button(page, "Reset").click();
  await expect(button(page, "Review draft")).toBeVisible();
  await expect(page.getByText("Replaced by the legal update")).toHaveCount(0);
  await expect(button(page, /Thread 3/)).toBeVisible();
});

test("an earlier booking changes the offer, the 30-day minimum blocks a 29-day window", async ({
  page,
}) => {
  await openWorkspace(page);
  await button(page, "Test scenario").click();
  await button(page, "Feb 10").click();
  await expect(page.getByText("Counter with 40 days")).toBeVisible();
  await expect(button(page, "Preview draft")).toBeVisible();
  await button(page, "Jan 31").click();
  await expect(page.getByText("Counter with 30 days")).toBeVisible();
  await expect(page.getByRole("combobox", { name: /Counteroffer/ })).toBeDisabled();
  await button(page, "Jan 30").click();
  await expect(page.getByText("Reopen terms or decline")).toBeVisible();
  await expect(button(page, "Preview draft")).toHaveCount(0);
  await button(page, "Apr 1").click();
  await expect(page.getByText("Keep the requested terms")).toBeVisible();
  await expect(page.getByRole("heading", { name: "No booking conflict" })).toBeVisible();
  await page.getByLabel("Fieldwork booking", { exact: true }).fill("2027-02-20");
  await expect(page.getByText("Counter with 50 days")).toBeVisible();
  await button(page, /Apply legal update/).click();
  await expect(page.getByText("No safe window")).toBeVisible();
  await button(page, "Reset demo").click();
  await expect(page.getByText("Counter with 45 days")).toBeVisible();
  await expect(button(page, "Review draft")).toBeVisible();
});

test("inbox filters by owner and creator and opens ordinary stalls", async ({ page }) => {
  await openWorkspace(page);
  const inbox = page.getByRole("complementary", { name: "Deal inbox" });
  const deals = inbox.locator("button[aria-pressed]");
  const owner = page.getByRole("combobox", { name: "Filter by next owner" });
  await owner.selectOption("manager");
  await expect(deals).toHaveCount(2);
  await button(page, /Ember/).click();
  await expect(page.getByText("Check usage rights with Noah")).toBeVisible();
  await owner.selectOption("brand");
  await expect(deals).toHaveCount(3);
  await button(page, /Forma/).click();
  await expect(page.getByText("Wait until December 22 to follow up")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Reply on hold" })).toBeVisible();
  await page.keyboard.press("/");
  const search = page.getByRole("searchbox");
  await expect(search).toBeFocused();
  await search.fill("Maya");
  await expect(deals).toHaveCount(1);
  await button(page, /Atlas/).click();
  await expect(page.getByText("Ask for the brief before quoting")).toBeVisible();
  await search.fill("No matches");
  await button(page, "Clear filters").click();
  await expect(deals).toHaveCount(5);
  await button(page, /Lumen/).click();
  await expect(page.getByText("Request a decision date from legal")).toBeVisible();
});

test("provider disclosure shows external messages only and never calls without approval", async ({
  page,
}) => {
  const calls: unknown[] = [];
  await page.route("**/api/health", (route) => route.fulfill({ json: { provider: "openai" } }));
  await page.route("**/api/deal/*/live", (route) => {
    calls.push(route.request().postDataJSON());
    return route.fulfill({ status: 502, json: { detail: "Test provider unavailable" } });
  });
  await openWorkspace(page);
  await button(page, "Synthetic demo").click();
  const dialog = page.getByRole("dialog", { name: "Analysis settings" });
  const edits = dialog.getByRole("textbox");
  await expect(edits).toHaveCount(2);
  const first = await edits.first().inputValue();
  await edits.last().fill("");
  const approve = button(page, "Approve & analyze with OpenAI");
  await expect(approve).toBeDisabled();
  await edits.last().fill("We can consider a shorter term.");
  expect(calls).toEqual([]);
  await approve.click();
  await expect(page.getByRole("alert")).toContainText("Test provider unavailable");
  expect(calls).toEqual([
    {
      step: 3,
      provider: "openai",
      approved: true,
      messages: { A1: first, A2: "We can consider a shorter term." },
    },
  ]);
  await expect(button(page, "Synthetic demo")).toBeVisible();
});

test.describe("mobile", () => {
  test.use({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });

  test("open the drawer, switch deals and inspect a draft without horizontal scrolling", async ({
    page,
  }) => {
    await openWorkspace(page);
    const fits = () =>
      page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
    await expect.poll(fits).toBe(true);
    await button(page, "Toggle inbox").tap();
    await button(page, /Atlas/).tap();
    await expect(page.getByRole("heading", { name: "Atlas" })).toBeVisible();
    await expect(button(page, "Close inbox")).toHaveCount(0);
    await button(page, "Review draft").tap();
    await expect(page.getByRole("dialog")).toBeInViewport();
    await expect(button(page, "Copy reply")).toBeDisabled();
    await expect.poll(fits).toBe(true);
  });
});

test("a fresh typed thread runs local rules and supports a corrected offer", async ({ page }) => {
  await openWorkspace(page);
  await button(page, "New analysis").click();
  await button(page, "Analyze locally").click();
  await expect(page.getByText("Counter with 38 days")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Oriel" })).toBeVisible();
  await expect(button(page, "Local rules")).toBeVisible();
  await expect(page.locator(".draft")).toContainText("$8,500");
  await expect(page.locator(".draft")).not.toContainText("Petal");
  await button(page, "Edit thread").click();
  await page.getByLabel("Post date").fill("2027-03-17");
  await button(page, "Analyze locally").click();
  await expect(page.getByRole("heading", { name: "Draft withdrawn" })).toBeVisible();
  await button(page, "Edit thread").click();
  await page.getByLabel("Message 1").fill("The brief isn't ready yet.");
  await button(page, "Analyze locally").click();
  await expect(page.getByRole("heading", { name: "Missing brief" })).toBeVisible();
  await expect(page.locator(".draft")).toContainText("campaign brief");
  await expect(page.locator(".draft")).not.toContainText("$8,500");
});

test("a late response cannot restore an older, approved counter", async ({ page }) => {
  await openWorkspace(page);
  let unblock!: () => void;
  const pending = new Promise<void>((resolve) => {
    unblock = resolve;
  });
  await page.route("**/api/deal/*/solve", async (route) => {
    if (route.request().postDataJSON().signed_launch === "2027-02-10") await pending;
    await route.continue();
  });
  await button(page, "Review draft").click();
  await page.getByRole("checkbox").check();
  await page.keyboard.press("Escape");
  await button(page, "Test scenario").click();
  await button(page, "Feb 10").click();
  await expect(button(page, /Review draft|View approval/)).toHaveCount(0);
  await button(page, "Jan 30").click();
  await expect(page.getByText("No safe window")).toBeVisible();
  unblock();
  await expect(page.getByRole("heading", { name: "Draft withdrawn" })).toBeVisible();
  await expect(page.locator(".draft")).toHaveCount(0);
});

test("a promised answer stays on hold through the deadline and the next day is preview only", async ({
  page,
}) => {
  await openWorkspace(page);
  await button(page, /Forma/).click();
  await button(page, "Dec 21").click();
  await expect(button(page, "Dec 21")).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("heading", { name: "Reply on hold" })).toBeVisible();
  await button(page, "Dec 22").click();
  await expect(page.getByRole("heading", { name: "Reply overdue" })).toBeVisible();
  await button(page, "Preview draft").click();
  await expect(button(page, "Copy reply")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await button(page, "Reset").click();
  await expect(page.getByRole("heading", { name: "Reply on hold" })).toBeVisible();
});

test("manual Codex reviews load read-only and reset cleanly", async ({ page }) => {
  await openWorkspace(page);
  const available = await button(page, "Saved Codex").isVisible();
  await button(page, "Synthetic demo").click();
  await expect(page.getByText(/codex_cli maya --approve/)).toBeVisible();
  const response = page.waitForResponse((r) => r.url().includes("/saved?step=3"));
  await button(page, "Load saved review").click();
  const r = await response;
  expect(r.request().method()).toBe("GET");
  if (!available) {
    expect(r.status()).toBe(404);
    await expect(page.getByRole("alert")).toContainText("No matching review");
    await expect(button(page, "Synthetic demo")).toBeVisible();
    return;
  }
  const body = await r.json();
  expect(body.is_live).toBe(false);
  const banner = page.getByLabel("Saved analysis");
  await expect(banner).toContainText(body.review.model);
  await expect(banner).toContainText((body.review.elapsed_ms / 1000).toFixed(3));
  await expect(page.locator(".draft")).toContainText("Hi Northline team");
  await expect(page.locator(".draft")).not.toContainText(/Fieldwork|18,000|February 15/);
  await expect(page.getByText("Counter with 45 days")).toBeVisible();
  await expect(page.getByText("Other options")).toBeVisible();
  await page.screenshot({ path: "test-results/codex-review.png", fullPage: true });
  await button(page, "Review draft").click();
  await expect(button(page, "Copy reply")).toBeDisabled();
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await button(page, "Reset").click();
  await expect(button(page, "Synthetic demo")).toBeVisible();
  await expect(banner).toHaveCount(0);
  await button(page, "Test scenario").click();
  await button(page, "Feb 10").click();
  await expect(page.getByText("Counter with 40 days")).toBeVisible();
  await expect(button(page, "Saved Codex")).toHaveCount(0);
});

test("a Groq quota response surfaces the recorded example without claiming live success", async ({
  page,
}) => {
  await page.route("**/api/health", (route) => route.fulfill({ json: { provider: "groq" } }));
  let calls = 0;
  await page.route("**/api/deal/*/live", (route) => {
    calls++;
    return route.fulfill({ status: 429, json: { detail: "Quota test. Continue offline." } });
  });
  await openWorkspace(page);
  await button(page, "Try Groq AI").click();
  expect(calls).toBe(0);
  await button(page, "Approve & analyze with Groq").click();
  await expect(page.getByRole("alert")).toContainText("Quota test.");
  await expect(page.getByLabel("Groq analysis")).toContainText("Offline example");
  await expect(button(page, "Groq · Offline")).toBeVisible();
  await expect(page.locator(".draft")).toContainText("45 days");
  await button(page, "Use offline demo").click();
  await expect(button(page, "Synthetic demo")).toBeVisible();
  expect(calls).toBe(1);
});
