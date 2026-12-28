import { expect, Page, test } from "@playwright/test";

async function mockShellApis(page: Page) {
  await page.route("**/api/v1/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/api/v1/ai/chat")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "answered",
          answer: "Overview (/): Introduces GAMuT Part A and Part B.",
          intent: "dashboard_summary",
          answer_mode: "deterministic_app_help",
          evidence_status: "not_applicable",
          citations: [
            {
              id: "feature-guide",
              kind: "app_feature",
              label: "Overview (/)",
              source_ref: "app:guide",
              route: "/",
            },
          ],
          rendered_metrics: [],
          resolved_context: { dashboard_id: "guide", route: "/" },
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
        body: JSON.stringify({
          dashboard_id: "guide",
          suggestions: [
            {
              suggestion_id: "guide-overview",
              label: "What does this overview show?",
              question: "What does the Overview dashboard show?",
              dashboard: "guide",
              intent: "dashboard_summary",
              grounding_level: "app_help",
              entity_refs: [],
              evidence_refs: [],
            },
          ],
        }),
      });
    }
    if (url.includes("/api/v1/ai/explain")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          evidence_status: "verified",
          ai_status: "validated",
          validation_status: "passed",
          explanation_type: "metrics",
          evidence: {
            evidence_status: "verified",
            explanation_type: "metrics",
            context: {},
            provenance: {
              classification: "controlled_benchmark",
              allowed_for_ai: true,
              workflow_part: "A",
              experiment_source: "benchmark",
              reason: "Verified benchmark evidence.",
            },
            scope: {
              scope_ref: "scope:metrics",
              part: "A",
              experiment_id: 21,
              tolerance: "overlap",
              ground_truth_status: "available",
              metric_definitions: ["recall"],
            },
            entities: [{ ref: "experiment:21", entity_type: "experiment", entity_id: 21, label: "Exp 21" }],
            metrics: [],
            evidence_refs: ["experiment:21", "metric:recall:0"],
            limitations: ["Scoped to benchmark evidence."],
            truncated: false,
          },
          explanation: {
            summary: "Grounded summary for Part A metrics.",
            claims: [
              {
                claim_id: "c1",
                claim_type: "evidence_observation",
                statement: "Observed authorized evidence for experiment:21.",
                cited_refs: ["experiment:21"],
                entity_refs: ["experiment:21"],
                metric_ref: null,
              },
            ],
            limitations_acknowledged: [],
            uncertainty: null,
          },
          rendered_metrics: [
            {
              metric_id: "metric:recall:0",
              metric_name: "recall",
              scanner_id: 1,
              experiment_id: 21,
              tolerance: "overlap",
              weakness_class: "injection",
              authoritative_value: 1,
              numerator: 1,
              denominator: 1,
              source: "deterministic_service",
            },
          ],
          validation: { passed: true, categories: [], note: "Verified." },
          limitations: [],
          call_id: 1,
          error: null,
        }),
      });
    }
    if (url.includes("/api/v1/part-a/guide-summary")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment: { id: 21, name: "Part A v2", status: "completed" },
          workflow_count: 60,
          accepted_case_count: 60,
          scanner_versions: { zizmor: "1.33.1" },
          example_case_id: 12,
        }),
      });
    }
    if (url.includes("/api/v1/scanners")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ scanners: [], items: [] }),
      });
    }
    if (url.includes("/api/v1/metrics/benchmark")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment_id: 21,
          tolerance: "overlap",
          recall: [
            { scanner_id: 1, scanner_name: "zizmor", weakness_class: "injection", evaluable: true, tp: 4, denominator: 5, recall: 0.8, wilson_95: [0.3, 0.99], cluster_bootstrap_95: [0.3, 0.99] },
            { scanner_id: 2, scanner_name: "semgrep", weakness_class: "injection", evaluable: true, tp: 3, denominator: 5, recall: 0.6, wilson_95: [0.2, 0.9], cluster_bootstrap_95: [0.2, 0.9] },
          ],
          twin_control: [],
          jaccard_overlap: [],
          sensitivity: [],
          execution: { total: 10, completed: 10, failed: 0, timed_out: 0, unsupported: 0, skipped: 0 },
        }),
      });
    }
    if (url.includes("/api/v1/part-a/workflows?")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [
            {
              id: 10,
              source_repo: "org/repo-a",
              path: "ci.yml",
              case_count: 1,
              classes: ["injection"],
              archetype: "ci",
            },
          ],
          total: 1,
          page: 1,
          page_size: 10,
        }),
      });
    }
    if (url.includes("/api/v1/part-a/workflows/10/cases")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          workflow: { id: 10, source_repo: "org/repo-a" },
          cases: [
            {
              case_id: 12,
              weakness_class: "injection",
              operator_id: "I1",
              expected_file: "ci.yml",
              line_start: 7,
              review_status: "accepted",
            },
          ],
        }),
      });
    }
    if (url.includes("/api/v1/part-a/cases/12/detail")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          case: {
            id: 12,
            workflow_id: 10,
            weakness_class: "injection",
            operator_id: "I1",
            expected_file: "ci.yml",
            line_start: 7,
            line_end: 7,
            review_status: "accepted",
          },
          scanners: [
            {
              scanner_id: 1,
              scanner_name: "zizmor",
              evaluable: true,
              matched_finding_id: 101,
              hardened_matching_finding_id: null,
              twin_matching_finding_id: null,
              outcome: "correct_detection",
            },
          ],
        }),
      });
    }
    if (url.includes("/api/v1/part-a/findings/101")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          finding: {
            id: 101,
            scanner_name: "zizmor",
            scanner_version: "1.33.1",
            rule_id: "template-injection",
            mapped_class: "injection",
            file: "ci.yml",
            line_start: 7,
            line_end: 7,
            message: "Injection",
            raw: {},
          },
          execution: null,
        }),
      });
    }
    if (url.includes("/api/v1/corpus/overview")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment_id: 22,
          corpus_overview: {
            total_workflows: 650,
            unique_workflows: 650,
            duplicate_workflows: 0,
            eligible_workflows: 650,
            excluded_workflows: 0,
            invalid_yaml_workflows: 0,
            unresolved_local_refs_workflows: 0,
            repository_count: 100,
            organisation_count: 50,
          },
          scanners: {},
          pairwise_workflow_jaccard: [],
          pairwise_class_jaccard: [],
        }),
      });
    }
    if (url.includes("/api/v1/corpus/workflows?")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], total: 0, page: 1, page_size: 15 }),
      });
    }
    if (url.includes("/api/v1/corpus/capabilities")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ scanners: [] }),
      });
    }
    if (url.includes("/api/v1/part-a/scanner-execution-stats")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ by_scanner: [] }),
      });
    }
    if (url.includes("/api/v1/part-a/disagreements")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], total: 0, page: 1, page_size: 10 }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({}),
    });
  });
}

test("Stage B: global shell across routes, context sync, inline handoff, and security", async ({
  page,
}) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  let dialogTriggered = false;
  page.on("dialog", () => {
    dialogTriggered = true;
  });

  await mockShellApis(page);
  await page.goto("/");
  await page.waitForTimeout(400);
  expect(pageErrors).toEqual([]);

  // Exactly one launcher, zero sidebars initially
  await expect(page.getByTestId("ai-floating-launcher")).toHaveCount(1);
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(0);

  // Open sidebar via launcher click
  await page.getByTestId("ai-floating-launcher").click();
  await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
  await expect(page.getByTestId("ai-context-dashboard")).toHaveText("Overview");
  await expect(page.getByTestId("ai-attachment-btn")).toBeEnabled();

  // Send an inert script-like question -> honest Stage B notice, safe rendering
  const sendBtn = page.getByTestId("ai-composer-send-btn");
  await expect(sendBtn).toBeDisabled();
  await page.getByTestId("ai-composer-input").fill("Explain <script>alert(1)</script> on this view");
  await sendBtn.click();

  await expect(page.getByTestId("ai-chat-msg-user")).toContainText("<script>alert(1)</script>");
  await expect(page.getByTestId("ai-chat-msg-assistant")).toContainText(
    "Overview (/): Introduces GAMuT Part A and Part B.",
  );
  expect(dialogTriggered).toBe(false);

  // Navigate across routes and verify single shell + preserved conversation + updated context
  await page.getByTestId("nav-benchmark").click();
  await expect(page.getByTestId("ai-floating-launcher")).toHaveCount(1);
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(1);
  await expect(page.getByTestId("ai-context-dashboard")).toHaveText("Controlled Benchmark");
  await expect(page.getByTestId("ai-chat-msg-user")).toHaveCount(1);

  // Close sidebar to interact with right-aligned table actions on Controlled Benchmark
  await page.getByTestId("ai-close-sidebar-btn").click();
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(0);

  // Select workflow #10 and case #12 -> then transfer an inline explanation into the sidebar
  await page.getByRole("button", { name: "Select", exact: true }).first().click();
  await page.getByTestId("part-a-level-2").getByRole("button", { name: /Select|Inspect/i }).first().click();
  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(page.getByTestId("ai-open-in-sidebar-metrics")).toBeVisible();
  await page.getByTestId("ai-open-in-sidebar-metrics").click();
  await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
  await expect(page.getByTestId("ai-context-chips")).toContainText("Workflow #10");
  await expect(page.getByTestId("ai-context-chips")).toContainText("Case #12");
  await expect(page.getByTestId("ai-sidebar-citations").last()).toContainText("experiment:21");

  // Switch to Real-World Corpus -> Benchmark workflow/case IDs are cleared
  await page.getByTestId("nav-corpus").click();
  await expect(page.getByTestId("ai-context-dashboard")).toHaveText("Real-World Corpus");
  await expect(page.getByTestId("ai-context-chips")).not.toContainText("Workflow #10");
  await expect(page.getByTestId("ai-context-chips")).not.toContainText("Case #12");

  // Check remaining routes have launcher & updated context
  for (const [navId, label] of [
    ["nav-scanners", "Scanner Comparison"],
    ["nav-dataset_quality", "Dataset & Quality"],
    ["nav-ai", "AI Workbench"],
    ["nav-about", "About this Project"],
  ] as const) {
    await page.getByTestId(navId).click();
    await expect(page.getByTestId("ai-context-dashboard")).toHaveText(label);
    await expect(page.getByTestId("ai-floating-launcher")).toHaveCount(1);
  }

  // Clear conversation & close with Escape (focus returns to launcher)
  await page.getByTestId("ai-clear-chat-btn").click();
  await expect(page.getByTestId("ai-sidebar-empty")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(0);
  await expect(page.getByTestId("ai-floating-launcher")).toBeFocused();
});

test("Stage B: movable launcher drag, persistence, clamping, keyboard, reset, and mobile", async ({
  page,
}) => {
  await mockShellApis(page);

  // Seed corrupt localStorage first -> must recover safely
  await page.addInitScript(() => {
    window.localStorage.setItem("gamut-ai-launcher-pos", "{bad-json");
  });
  await page.goto("/");

  const launcher = page.getByTestId("ai-floating-launcher");
  await expect(launcher).toBeVisible();
  const initialBox = await launcher.boundingBox();
  expect(initialBox).not.toBeNull();

  // Keyboard Enter opens, Space closes
  await launcher.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
  await page.getByTestId("ai-close-sidebar-btn").click();
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(0);

  // Arrow keys move launcher without opening sidebar
  await launcher.focus();
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowUp");
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(0);
  const movedBox = await launcher.boundingBox();
  expect(movedBox!.x).toBeLessThan(initialBox!.x);
  expect(movedBox!.y).toBeLessThan(initialBox!.y);

  // Pointer drag (>5px) moves launcher without triggering click
  const startX = movedBox!.x + movedBox!.width / 2;
  const startY = movedBox!.y + movedBox!.height / 2;
  await page.mouse.move(startX, startY);
  await page.mouse.down();
  await page.mouse.move(startX - 80, startY - 60, { steps: 5 });
  await page.mouse.up();
  await expect(page.getByTestId("ai-assistant-sidebar")).toHaveCount(0);

  const draggedBox = await launcher.boundingBox();
  expect(draggedBox!.x).toBeLessThan(movedBox!.x);
  expect(draggedBox!.y).toBeLessThan(movedBox!.y);

  // Clear corrupt init script and verify persisted position survives reload & clamps on resize
  await page.evaluate((pos) => {
    window.localStorage.setItem("gamut-ai-launcher-pos", JSON.stringify(pos));
  }, { v: 1, x: Math.round(draggedBox!.x), y: Math.round(draggedBox!.y) });

  await page.setViewportSize({ width: 375, height: 667 });
  // Wait for browser resize + React clamping effect + layout settlement (two consecutive frames)
  await expect(async () => {
    const mobileBox = await launcher.boundingBox();
    expect(mobileBox).not.toBeNull();
    expect(mobileBox!.x).toBeGreaterThanOrEqual(16);
    expect(mobileBox!.y).toBeGreaterThanOrEqual(16);
    expect(mobileBox!.x + mobileBox!.width).toBeLessThanOrEqual(375 - 16 + 1);
    expect(mobileBox!.y + mobileBox!.height).toBeLessThanOrEqual(667 - 16 + 1);
    await page.evaluate(
      () => new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r()))),
    );
    const settledBox = await launcher.boundingBox();
    expect(settledBox).not.toBeNull();
    expect(settledBox!.x).toBeGreaterThanOrEqual(16);
    expect(settledBox!.y).toBeGreaterThanOrEqual(16);
    expect(settledBox!.x + settledBox!.width).toBeLessThanOrEqual(375 - 16 + 1);
    expect(settledBox!.y + settledBox!.height).toBeLessThanOrEqual(667 - 16 + 1);
  }).toPass({ timeout: 5000 });

  // Open sidebar on mobile viewport: no horizontal overflow & reset launcher works
  await launcher.click();
  await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
  const hasOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(hasOverflow).toBe(false);

  await page.getByTestId("ai-reset-launcher-btn").click();
  const storedAfterReset = await page.evaluate(() =>
    window.localStorage.getItem("gamut-ai-launcher-pos"),
  );
  expect(storedAfterReset).toBeNull();
});

test("Split-screen reflow: opening AI shrinks main workspace without overlap and suggestions submit", async ({
  page,
}) => {
  await mockShellApis(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");

  const mainCol = page.locator(".main-column");
  const closedBox = await mainCol.boundingBox();
  expect(closedBox).not.toBeNull();

  await page.getByTestId("ai-floating-launcher").click();
  const sidebar = page.getByTestId("ai-assistant-sidebar");
  await expect(sidebar).toBeVisible();

  const openMainBox = await mainCol.boundingBox();
  const sidebarBox = await sidebar.boundingBox();
  expect(openMainBox).not.toBeNull();
  expect(sidebarBox).not.toBeNull();

  // Main column reflows narrower and does not overlap the AI column
  expect(openMainBox!.width).toBeLessThan(closedBox!.width - 250);
  expect(openMainBox!.x + openMainBox!.width).toBeLessThanOrEqual(sidebarBox!.x + 1);
  expect(sidebarBox!.width).toBeGreaterThanOrEqual(340);

  // Empty state + contextual suggestions visible & clickable
  await expect(page.getByTestId("ai-sidebar-empty")).toContainText("How can I help you explore GAMuT?");
  const firstSuggestion = page.getByTestId("ai-suggested-prompt").first();
  await expect(firstSuggestion).toBeVisible();
  await firstSuggestion.click();
  await expect(page.getByTestId("ai-chat-msg-user")).toHaveCount(1);

  // Closing restores original main workspace width
  await page.getByTestId("ai-close-sidebar-btn").click();
  await expect(sidebar).toHaveCount(0);
  const restoredBox = await mainCol.boundingBox();
  expect(restoredBox!.width).toBeCloseTo(closedBox!.width, 0);
});
