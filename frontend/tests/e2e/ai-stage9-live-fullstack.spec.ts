import { expect, test } from "@playwright/test";

test.describe("Stage 9 live full-stack cross-dashboard acceptance", () => {
  test.skip(
    !process.env.GAMUT_LIVE_E2E,
    "Live full-stack Stage 9 browser test runs only when GAMUT_LIVE_E2E=1.",
  );

  test("navigates all 10 dashboards, asserts page content, context sync, and live AI reports on desktop", async ({
    page,
  }) => {
    test.setTimeout(180_000);
    const consoleErrors: string[] = [];
    const serverErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("response", (resp) => {
      if (resp.status() >= 500) {
        serverErrors.push(`${resp.status()} ${resp.url()}`);
      }
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/");

    const dashboards: Array<[string, string, string]> = [
      ["nav-guide", "Overview", "GAMuT"],
      ["nav-benchmark", "Controlled Benchmark", "Controlled Benchmark"],
      ["nav-scanners", "Scanner Comparison", "Scanner"],
      ["nav-dataset_quality", "Dataset & Quality", "Dataset"],
      ["nav-corpus", "Real-World Corpus", "Real-World Corpus"],
      ["nav-lab-operator", "Operator Mutation Lab", "Operator"],
      ["nav-lab-custom", "Custom Free Edit", "Custom"],
      ["nav-lab-upload", "Upload Workflow YAML", "Upload"],
      ["nav-ai", "AI Workbench", "AI"],
      ["nav-about", "About this Project", "About"],
    ];

    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();

    for (const [id, ctxLabel, expectedText] of dashboards) {
      if (id.startsWith("nav-lab-")) {
        const labToggle = page.getByTestId("nav-lab");
        if (await labToggle.isVisible()) {
          const expanded = await labToggle.getAttribute("aria-expanded");
          if (expanded !== "true") {
            await labToggle.click();
          }
        }
      }
      await page.getByTestId(id).click();
      await expect(page.locator("main")).toContainText(expectedText, { timeout: 10_000 });
      await expect(page.getByTestId("ai-context-dashboard")).toContainText(ctxLabel);
    }

    // Navigate to Controlled Benchmark and test live AI structured report
    await page.getByTestId("nav-benchmark").click();
    await expect(page.getByTestId("ai-context-dashboard")).toContainText("Controlled Benchmark");
    await expect(page.getByTestId("ai-explain-btn-metrics")).toBeVisible({ timeout: 15_000 });

    await page.getByTestId("ai-composer-input").fill("Generate an analytical report for Experiment 3");
    await page.getByTestId("ai-composer-send-btn").click();

    const reportCard = page.getByTestId("ai-structured-report");
    await expect(reportCard).toBeVisible({ timeout: 80_000 });
    await expect(reportCard).toContainText("Controlled Benchmark");

    // Navigate to Real-World Corpus and verify context sync + live grounded answer
    await page.getByTestId("nav-corpus").click();
    await expect(page.getByTestId("ai-context-dashboard")).toContainText("Real-World Corpus");

    await page.getByTestId("ai-composer-input").fill("What does the Real-World Corpus show?");
    await page.getByTestId("ai-composer-send-btn").click();
    await expect(page.getByTestId("ai-chat-answer-mode").nth(1)).toBeVisible({
      timeout: 55_000,
    });

    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(hasOverflow).toBe(false);
    expect(serverErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });

  test("verifies live AI assistant responsiveness on mobile viewport", async ({ page }) => {
    test.setTimeout(90_000);
    const serverErrors: string[] = [];
    page.on("response", (resp) => {
      if (resp.status() >= 500) {
        serverErrors.push(`${resp.status()} ${resp.url()}`);
      }
    });

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/benchmark");

    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();

    await page.getByTestId("ai-composer-input").fill("Summarize Experiment 3");
    await page.getByTestId("ai-composer-send-btn").click();
    await expect(page.getByTestId("ai-chat-answer-mode").first()).toBeVisible({
      timeout: 55_000,
    });

    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(hasOverflow).toBe(false);
    expect(serverErrors).toEqual([]);
  });
});
