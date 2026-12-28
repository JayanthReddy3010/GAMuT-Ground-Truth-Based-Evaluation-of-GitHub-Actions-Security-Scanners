import { expect, Page, test } from "@playwright/test";

async function mockHybridNavApis(page: Page, chatCounter?: { count: number }) {
  await page.route("**/api/v1/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/api/v1/ai/chat")) {
      if (chatCounter) chatCounter.count += 1;
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "answered",
          answer: "Controlled Benchmark uses deterministic ground-truth mutations.",
          intent: "dashboard_summary",
          answer_mode: "deterministic_app_help",
          evidence_status: "not_applicable",
          citations: [],
          follow_up_suggestions: [],
          rendered_metrics: [],
          resolved_context: { dashboard_id: "benchmark", route: "/benchmark" },
          limitations: [],
          call_id: null,
          error: null,
        }),
      });
    }
    if (url.includes("/api/v1/ai/suggestions")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ dashboard_id: "benchmark", suggestions: [] }),
      });
    }
    if (url.includes("/api/v1/ai/status")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          available: true,
          provider: "gemini",
          model: "gemini-3.5-flash-lite",
          message: "Optional AI provider ready.",
        }),
      });
    }
    if (url.includes("/api/v1/part-a/guide-summary")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment: { id: 3, name: "Part A v2", status: "completed" },
          workflow_count: 57,
          accepted_case_count: 300,
          scanner_versions: { zizmor: "1.33.1" },
          example_case_id: 208,
        }),
      });
    }
    if (url.includes("/api/v1/metrics/benchmark")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment_id: 3,
          tolerance: "overlap",
          recall: [],
          twin_control: [],
          jaccard_overlap: [],
          sensitivity: [],
          execution: { total: 0, completed: 0, failed: 0, timed_out: 0, unsupported: 0, skipped: 0 },
        }),
      });
    }
    if (url.includes("/api/v1/scanners")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [{ id: 9, name: "zizmor", version: "1.33.1" }],
          scanners: [{ id: 9, name: "zizmor", version: "1.33.1" }],
        }),
      });
    }
    if (url.includes("/api/v1/corpus/overview")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment_id: 21,
          corpus_overview: { total_workflows: 653, eligible_workflows: 650 },
          scanners: {},
          pairwise_workflow_jaccard: [],
          pairwise_class_jaccard: [],
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ items: [], total: 0 }),
    });
  });
}

test.describe("Hybrid AI Assistant & Workbench Navigation (Option C)", () => {
  test("Tests 1-4, 6-8, 10-11: sidebar opens shared assistant, preserves dashboard/history, syncs context, keyboard accessible, workbench discoverable", async ({
    page,
  }) => {
    const chatCounter = { count: 0 };
    await page.setViewportSize({ width: 1280, height: 800 });
    await mockHybridNavApis(page, chatCounter);
    await page.goto("/benchmark");

    // Test 1 & Test 6 & Test 7: Sidebar opens assistant preserving /benchmark, history, and firing 0 chat requests
    await expect(page).toHaveURL(/\/benchmark$/);
    const histBefore = await page.evaluate(() => window.history.length);
    const navAssistant = page.getByTestId("nav-ai-assistant");
    await expect(navAssistant).toBeVisible();
    await expect(navAssistant).toContainText("AI Assistant");
    await navAssistant.click();

    const sidebar = page.getByTestId("ai-assistant-sidebar");
    await expect(sidebar).toBeVisible();
    await expect(sidebar).toHaveCount(1);
    await expect(page).toHaveURL(/\/benchmark$/);
    await expect(page.getByTestId("ai-context-dashboard")).toContainText("Controlled Benchmark");
    expect(await page.evaluate(() => window.history.length)).toBe(histBefore);
    expect(chatCounter.count).toBe(0);

    // Idempotent click on nav-ai-assistant keeps sidebar open
    await navAssistant.click();
    await expect(sidebar).toBeVisible();

    // Test 2 & Test 3: Shared assistant instance & closing preserves dashboard
    await page.getByTestId("ai-composer-input").fill("Hello shared instance");
    await page.getByTestId("ai-composer-send-btn").click();
    await expect(page.getByTestId("ai-chat-msg-user")).toContainText("Hello shared instance");
    expect(chatCounter.count).toBe(1);

    await page.getByTestId("ai-close-sidebar-btn").click();
    await expect(sidebar).toHaveCount(0);
    await expect(page).toHaveURL(/\/benchmark$/);

    await page.getByTestId("ai-floating-launcher").click();
    await expect(sidebar).toHaveCount(1);
    await expect(page.getByTestId("ai-chat-msg-user")).toContainText("Hello shared instance");
    expect(chatCounter.count).toBe(1);

    // Test 4: Context synchronization on dashboard navigation while assistant is open
    await page.getByTestId("nav-corpus").click();
    await expect(page).toHaveURL(/\/corpus$/);
    await expect(page.getByTestId("ai-context-dashboard")).toContainText("Real-World Corpus");

    // Test 8: Desktop layout has no horizontal overflow
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth),
    ).toBe(false);

    // Test 10: Keyboard activation (Enter & Space) on semantic <button>
    await page.getByTestId("ai-close-sidebar-btn").click();
    await expect(sidebar).toHaveCount(0);
    await expect(navAssistant).toHaveAttribute("type", "button");
    await expect(navAssistant).toHaveAttribute("aria-label", "Open AI Assistant side panel");
    await navAssistant.focus();
    await page.keyboard.press("Enter");
    await expect(sidebar).toBeVisible();

    await page.getByTestId("ai-close-sidebar-btn").click();
    await navAssistant.focus();
    await page.keyboard.press("Space");
    await expect(sidebar).toBeVisible();

    // Test 11 & Test 6: AI Workbench discoverable via nav-ai, and browser Back returns to /corpus
    await page.getByTestId("nav-ai").click();
    await expect(page).toHaveURL(/\/ai$/);
    await expect(page.getByTestId("ai-insights-page")).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/\/corpus$/);
  });

  test("Test 5: direct /ai deep link preserves all AI Workbench structured features & human verification", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await mockHybridNavApis(page);
    await page.goto("/ai");

    await expect(page.getByTestId("ai-insights-page")).toBeVisible();
    await expect(page.getByTestId("ai-narrative-card")).toBeVisible();
    await expect(page.getByTestId("ai-why-missed-card")).toBeVisible();
    await expect(page.getByTestId("ai-filter-card")).toBeVisible();
    await expect(page.getByTestId("ai-filter-input")).toBeVisible();
    await expect(page.getByTestId("ai-filter-draft-btn")).toBeVisible();
    await expect(page.getByTestId("ai-cluster-card")).toBeVisible();
    await expect(page.getByTestId("ai-cluster-btn")).toBeVisible();
    await expect(page.getByTestId("ai-mapping-card")).toBeVisible();
    await expect(page.getByTestId("ai-mapping-card")).toContainText("human verification is required");
    await expect(page.getByTestId("ai-mapping-btn")).toBeVisible();
  });

  test("Test 9: mobile 390x844 drawer exposes AI Assistant and AI Workbench cleanly without overflow", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockHybridNavApis(page);
    await page.goto("/benchmark");

    await page.getByTestId("mobile-menu-btn").click();
    const navAssistant = page.getByTestId("nav-ai-assistant");
    await expect(navAssistant).toBeVisible();
    await expect(page.getByTestId("nav-ai")).toContainText("AI Workbench");

    await navAssistant.click();
    const sidebar = page.getByTestId("ai-assistant-sidebar");
    await expect(sidebar).toBeVisible();
    await expect(sidebar).toHaveCount(1);
    await expect(page).toHaveURL(/\/benchmark$/);

    expect(
      await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth),
    ).toBe(false);

    await page.getByTestId("ai-close-sidebar-btn").click();
    await expect(sidebar).toHaveCount(0);
    await expect(page.getByTestId("ai-floating-launcher")).toBeVisible();
  });
});
