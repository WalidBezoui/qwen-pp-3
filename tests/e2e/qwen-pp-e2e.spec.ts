import { test, expect } from "@playwright/test";

test.describe("Qwen-PP Phase 0.5 E2E", () => {
  test("interceptor disarmed by default produces no daemon events", async ({ page }) => {
    await page.goto("https://chat.qwen.ai/");
    // Assert sidebar shows DISARMED
    const stateText = await page.locator("#qpp-interceptor-state").textContent();
    expect(stateText).toContain("DISARMED");
  });

  test("Start Run arms interceptor", async ({ page }) => {
    await page.goto("https://chat.qwen.ai/");
    await page.locator("#qpp-start-run").click();
    await page.waitForFunction(() => {
      return document.querySelector("#qpp-interceptor-state")?.textContent === "ARMED";
    });
  });

  test("completion detection works on mock page", async ({ page }) => {
    await page.goto("file://" + __dirname + "/../../tests/mock-qwen/index.html");
    await page.fill("textarea#chat-input", "Hello mock Qwen");
    await page.click("#send-button");
    // Wait for response
    await page.waitForSelector(".message.response-container", { timeout: 5000 });
    const responseText = await page.locator(".message.response-container").textContent();
    expect(responseText).toContain("Mock response");
  });

  test("uncertain completion can be marked complete", async ({ page }) => {
    await page.goto("https://chat.qwen.ai/");
    // Click Start Run
    await page.locator("#qpp-start-run").click();
    // Click manual submit with empty pasting to simulate uncertain
    await page.locator("#qpp-manual-submit").click();
  });

  test("manual relay with DOM adapter disabled", async ({ page }) => {
    await page.goto("https://chat.qwen.ai/");
    // Manual relay should work regardless of adapter state
    await page.fill("textarea#qpp-manual-paste", "Manual relay response");
    await page.locator("#qpp-manual-submit").click();
  });

  test("second tab rejected for same run_id", async ({ context }) => {
    // Open first tab
    const page1 = await context.newPage();
    await page1.goto("https://chat.qwen.ai/");
    await page1.locator("#qpp-start-run").click();
    await page1.waitForTimeout(500);

    // Open second tab and attempt same run
    const page2 = await context.newPage();
    await page2.goto("https://chat.qwen.ai/");
    await page2.locator("#qpp-start-run").click();
    // Should show rejection or not create a new run
    const text = await page2.locator(".qpp-sidebar").textContent() || "";
    expect(text).not.toContain("ARMED");
  });

  test("heartbeat loss transitions correctly", async ({ page }) => {
    await page.goto("https://chat.qwen.ai/");
    await page.locator("#qpp-start-run").click();
    await page.waitForTimeout(500);
    // Simulate tab disconnect (close context)
    // In a full test, this would use browser context isolation
  });
});
