import { expect, Page, test } from "@playwright/test";

const SAMPLE_REPORT = {
  report_id: "rep-stage7-e2e",
  title: "Controlled Benchmark Analytical Report (Experiment #3)",
  analytical_question: "Generate an analytical report for Experiment 3",
  scope: "part_a",
  experiment_id: 3,
  tolerance: "overlap",
  partial: true,
  sections: [
    {
      section_id: "sec-1-executive-summary",
      heading: "Executive Summary",
      kind: "executive_summary",
      content:
        "Experiment 3 evaluates 8 pinned scanners across 57 workflows and 300 accepted cases.",
      citations: ["experiment:3", "scanner:9"],
      table: null,
    },
    {
      section_id: "sec-2-deterministic-findings",
      heading: "Deterministic Findings",
      kind: "deterministic_findings",
      content:
        "Per-scanner micro-evaluable recall is capability-gated and not directly comparable across different class sets.",
      citations: ["scanner:9", "scanner:12"],
      table: {
        caption: "Controlled Benchmark Per-Scanner Micro-Evaluable Summary (tolerance: overlap)",
        columns: ["Scanner", "TP", "Evaluable Denom", "Micro-Recall", "Classes"],
        rows: [
          ["zizmor", "148", "224", "66.07%", "4"],
          ["semgrep", "149", "224", "66.52%", "4"],
          ["scorecard", "220", "233", "94.42%", "4"],
        ],
      },
    },
    {
      section_id: "sec-3-limitations",
      heading: "Limitations & Scope Caveats",
      kind: "limitations",
      content:
        "- Recall is capability-gated; unsupported classes have denominator 0.\n- Do not infer a universal scanner ranking.",
      citations: ["experiment:3"],
      table: null,
    },
  ],
  evidence_refs: ["app:benchmark", "experiment:3", "scanner:9", "scanner:12"],
  limitations: [
    "Recall is capability-gated; unsupported classes have denominator 0.",
    "Do not infer a universal scanner ranking.",
  ],
  generated_by: "orchestrator_llm",
};

async function mockStage7Apis(page: Page) {
  let chatCount = 0;
  await page.route("**/api/v1/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/api/v1/ai/chat")) {
      chatCount += 1;
      if (chatCount === 1) {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            status: "answered",
            answer: "Structured report generated.",
            intent: "metrics_explanation",
            answer_mode: "grounded_evidence",
            evidence_status: "verified",
            citations: [
              {
                id: "cit-1",
                kind: "benchmark_record",
                label: "experiment:3",
                source_ref: "experiment:3",
                route: "/benchmark",
              },
              {
                id: "cit-2",
                kind: "scanner",
                label: "scanner:9",
                source_ref: "scanner:9",
                route: "/benchmark",
              },
            ],
            follow_up_suggestions: [
              {
                suggestion_id: "sug-1",
                label: "Compare zizmor vs semgrep",
                question: "Compare zizmor and semgrep in Experiment 3",
                dashboard: "guide",
                intent: "scanner_comparison",
                grounding_level: "evidence",
                entity_refs: ["experiment:3"],
                evidence_refs: ["experiment:3"],
              },
            ],
            rendered_metrics: [],
            resolved_context: { dashboard_id: "guide", route: "/", experiment_id: 3 },
            limitations: ["Recall is capability-gated."],
            report: SAMPLE_REPORT,
            call_id: 101,
            error: null,
          }),
        });
      }
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "answered",
          answer: "Ordinary non-report answer for comparison.",
          intent: "scanner_comparison",
          answer_mode: "grounded_evidence",
          evidence_status: "verified",
          citations: [],
          follow_up_suggestions: [],
          rendered_metrics: [],
          resolved_context: { dashboard_id: "guide", route: "/" },
          limitations: [],
          report: null,
          call_id: 102,
          error: null,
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
          scanner_versions: { zizmor: "1.33.1", semgrep: "1.188.0" },
          example_case_id: 208,
        }),
      });
    }
    if (url.includes("/api/v1/experiments")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], total: 0, limit: 50, offset: 0 }),
      });
    }
    if (url.includes("/api/v1/scanners")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ scanners: [] }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({}),
    });
  });
}

test.describe("Stage 7 structured analytical report UI", () => {
  test("renders structured report, table, badges, citations, and preserves ordinary answers on desktop", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.setViewportSize({ width: 1280, height: 800 });
    await mockStage7Apis(page);
    await page.goto("/");

    const launcher = page.getByTestId("ai-floating-launcher");
    await launcher.focus();
    await page.keyboard.press("Enter");

    const sidebar = page.getByTestId("ai-assistant-sidebar");
    await expect(sidebar).toBeVisible();

    const input = page.getByTestId("ai-composer-input");
    await input.fill("Generate an analytical report for Experiment 3");
    await page.getByTestId("ai-composer-send-btn").click();

    const reportCard = page.getByTestId("ai-structured-report");
    await expect(reportCard).toBeVisible();
    await expect(reportCard).toHaveAttribute(
      "aria-label",
      "Controlled Benchmark Analytical Report (Experiment #3)",
    );
    await expect(reportCard.locator(".ai-report-title")).toHaveText(
      "Controlled Benchmark Analytical Report (Experiment #3)",
    );
    await expect(reportCard).toContainText("Controlled Benchmark");
    await expect(reportCard).toContainText("Exp #3");
    await expect(reportCard).toContainText("Tolerance: overlap");
    await expect(reportCard).toContainText("Partial / Paginated");

    // Semantic sections and table accessibility
    await expect(reportCard.locator("h5.ai-report-section-heading")).toHaveCount(3);
    await expect(reportCard.locator("table caption")).toContainText(
      "Controlled Benchmark Per-Scanner Micro-Evaluable Summary",
    );
    await expect(reportCard.locator('th[scope="col"]')).toHaveCount(5);
    await expect(reportCard.locator("tbody tr")).toHaveCount(3);
    await expect(reportCard).toContainText("66.07%");

    // Follow-up suggestions and citations remain functional
    await expect(page.getByTestId("ai-followup-suggestions")).toBeVisible();
    await page.getByTestId("ai-followup-suggestion").first().click();
    await expect(page.getByText("Ordinary non-report answer for comparison.")).toBeVisible();

    const hasPageOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(hasPageOverflow).toBe(false);
    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });

  test("renders structured report on mobile viewport without page overflow or clipped controls", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.setViewportSize({ width: 390, height: 844 });
    await mockStage7Apis(page);
    await page.goto("/");

    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();

    await page.getByTestId("ai-composer-input").fill("Generate an analytical report for Experiment 3");
    await page.getByTestId("ai-composer-send-btn").click();

    const reportCard = page.getByTestId("ai-structured-report");
    await expect(reportCard).toBeVisible();

    const tableWrap = reportCard.locator(".ai-report-table-wrap");
    await expect(tableWrap).toBeVisible();
    const overflowX = await tableWrap.evaluate((el) => getComputedStyle(el).overflowX);
    expect(overflowX).toBe("auto");

    const hasPageOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(hasPageOverflow).toBe(false);

    const sendBtnBox = await page.getByTestId("ai-composer-send-btn").boundingBox();
    expect(sendBtnBox).not.toBeNull();
    expect(sendBtnBox!.x + sendBtnBox!.width).toBeLessThanOrEqual(390);
    expect(consoleErrors).toEqual([]);
  });
});
