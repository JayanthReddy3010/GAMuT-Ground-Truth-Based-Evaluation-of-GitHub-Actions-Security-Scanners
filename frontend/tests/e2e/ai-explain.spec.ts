import { expect, Page, test } from "@playwright/test";

function makeExplainPayload(
  explanationType: string,
  overrides: Partial<Record<string, unknown>> = {},
) {
  return {
    evidence_status: "verified",
    ai_status: "validated",
    validation_status: "passed",
    explanation_type: explanationType,
    evidence: {
      evidence_status: "verified",
      explanation_type: explanationType,
      context: {},
      provenance: {
        classification: "controlled_benchmark",
        allowed_for_ai: true,
        workflow_part: "A",
        experiment_source: "benchmark",
        reason: "Verified benchmark evidence.",
      },
      scope: {
        scope_ref: `scope:${explanationType}`,
        part: explanationType === "metrics" ? "A" : "A",
        experiment_id: 21,
        tolerance: "overlap",
        ground_truth_status: "available",
        metric_definitions: ["recall"],
      },
      entities: [{ ref: "workflow:1", entity_type: "workflow", entity_id: 1, label: "org/repo-a" }],
      metrics: [],
      evidence_refs: ["workflow:1", "metric:recall:0"],
      limitations: ["Scoped to verified benchmark evidence."],
      truncated: false,
    },
    explanation: {
      summary: `Grounded summary for ${explanationType}.`,
      claims: [
        {
          claim_id: "c1",
          claim_type: "evidence_observation",
          statement: "Observed <script>alert(1)</script> and [click](javascript:alert(1)) safely.",
          cited_refs: ["workflow:1"],
          entity_refs: ["workflow:1"],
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
        authoritative_value: 0,
        numerator: 0,
        denominator: 5,
        source: "deterministic_service",
      },
      {
        metric_id: "metric:undef:1",
        metric_name: "twin_control_pass",
        scanner_id: null,
        experiment_id: 21,
        tolerance: "overlap",
        weakness_class: null,
        authoritative_value: null,
        numerator: null,
        denominator: null,
        source: "deterministic_service",
      },
    ],
    validation: {
      passed: true,
      categories: [],
      note: "Citation and structural validation verify grounding against supplied evidence; they do not prove natural-language entailment.",
    },
    limitations: ["Scoped to verified benchmark evidence."],
    call_id: 77,
    error: null,
    ...overrides,
  };
}

async function mockBaselineApis(page: Page) {
  await page.route("**/api/v1/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/api/v1/ai/explain")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(makeExplainPayload("metrics")),
      });
    }
    if (url.includes("/api/v1/overview")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ part_a: {}, part_b: {} }) });
    }
    if (url.includes("/api/v1/metrics/benchmark")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          experiment_id: 21,
          tolerance: "overlap",
          recall: [
            { scanner_id: 1, scanner_name: "zizmor", weakness_class: "injection", tp: 4, denominator: 5, recall: 0.8, wilson_95: [0.3, 0.99], cluster_bootstrap_95: [0.3, 0.99] },
            { scanner_id: 2, scanner_name: "semgrep", weakness_class: "injection", tp: 3, denominator: 5, recall: 0.6, wilson_95: [0.2, 0.9], cluster_bootstrap_95: [0.2, 0.9] },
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
          items: [{ id: 1, source_repo: "org/repo-a", path: ".github/workflows/ci.yml", case_count: 1, classes: ["injection"], archetype: "ci" }],
          total: 1,
          page: 1,
          page_size: 10,
        }),
      });
    }
    if (url.includes("/api/v1/part-a/workflows/1/cases")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          workflow: { id: 1, source_repo: "org/repo-a" },
          cases: [{ case_id: 10, weakness_class: "injection", operator_id: "I1", expected_file: "ci.yml", line_start: 7, line_end: 7, review_status: "accepted" }],
        }),
      });
    }
    if (url.includes("/api/v1/part-a/cases/10")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          tab: url.includes("tab=evaluation") ? "evaluation" : "diff",
          case_id: 10,
          diff_mutant: "--- a\n+++ b",
          diff_twin: "",
          diff_hardened: "",
          scanners: [],
          scanner_outcomes: [
            { scanner_id: 1, scanner_name: "zizmor", evaluable: true, matched_finding_id: 101, hardened_matching_finding_id: null, twin_matching_finding_id: null, outcome: "correct_detection" },
            { scanner_id: 2, scanner_name: "semgrep", evaluable: true, matched_finding_id: null, hardened_matching_finding_id: null, twin_matching_finding_id: null, outcome: "missed" },
          ],
        }),
      });
    }
    if (url.includes("/api/v1/part-a/findings/101")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          finding: { id: 101, scanner_name: "zizmor", scanner_version: "1.33.1", rule_id: "template-injection", mapped_class: "injection", file: "ci.yml", line_start: 7, line_end: 7, message: "Injection", raw: {} },
          execution: null,
        }),
      });
    }
    if (url.includes("/api/v1/corpus/overview")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          part: "B",
          caption: "Native scanner findings. No ground truth. Not a measure of accuracy.",
          experiment_id: 22,
          dataset_id: null,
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
        body: JSON.stringify({
          items: [
            { id: 50, source_repo: "org/corpus-b", path: "b.yml", licence: "MIT", finding_count: 1, classes: ["injection"] },
            { id: 51, source_repo: "org/corpus-b2", path: "b2.yml", licence: "MIT", finding_count: 0, classes: [] },
          ],
          total: 2,
          page: 1,
          page_size: 15,
        }),
      });
    }
    if (url.includes("/api/v1/corpus/workflows/50")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          workflow: { id: 50, source_repo: "org/corpus-b", path: "b.yml", licence: "MIT", commit_sha: "abc123", file_hash: "f1", normalised_hash: "n1" },
          executions: [],
          native_findings: [],
          yaml_content: "on: push",
        }),
      });
    }
    if (url.includes("/api/v1/corpus/workflows/51")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          workflow: { id: 51, source_repo: "org/corpus-b2", path: "b2.yml", licence: "MIT", commit_sha: "def456", file_hash: "f2", normalised_hash: "n2" },
          executions: [],
          native_findings: [],
          yaml_content: "on: pull_request",
        }),
      });
    }
    if (url.includes("/api/v1/corpus/capabilities")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ scanners: [] }) });
    }
    if (url.includes("/api/v1/part-a/scanner-execution-stats")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ by_scanner: [] }) });
    }
    if (url.includes("/api/v1/part-a/disagreements")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [], total: 0, page: 1, page_size: 10 }) });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({}) });
  });
}

test("Phase 3: six scoped explain points, explicit invocation, safe rendering, and state handling", async ({ page }) => {
  let explainCalls = 0;
  let dialogTriggered = false;
  page.on("dialog", () => {
    dialogTriggered = true;
  });

  await mockBaselineApis(page);
  await page.route("**/api/v1/ai/explain", async (route) => {
    explainCalls += 1;
    const reqBody = route.request().postDataJSON() as { explanation_type: string; context: Record<string, unknown> };
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(makeExplainPayload(reqBody.explanation_type)),
    });
  });

  await page.goto("/benchmark");
  await expect(page.getByTestId("ai-explain-btn-metrics")).toBeVisible();

  // Zero automatic explain calls on load
  expect(explainCalls).toBe(0);

  // 1. Part A Metrics explanation
  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(page.getByTestId("ai-explain-validated-content")).toBeVisible();
  await expect(page.getByTestId("ai-explain-rendered-metrics")).toContainText("undefined");
  await expect(page.getByTestId("ai-explain-rendered-metrics")).toContainText("0");
  expect(dialogTriggered).toBe(false);
  expect(explainCalls).toBe(1);

  // 2. Workflow explanation (Part A)
  await page.getByRole("button", { name: "Select", exact: true }).first().click();
  await expect(page.getByTestId("part-a-level-2")).toBeVisible();
  await page.getByTestId("ai-explain-btn-workflow").click();
  await expect(page.getByTestId("ai-explain-panel-workflow").getByTestId("ai-explain-validated-content")).toBeVisible();

  // 3. Mutation explanation
  await page.getByTestId("part-a-level-2").getByRole("button", { name: /Select|Inspect/i }).first().click();
  await expect(page.getByTestId("part-a-level-3")).toBeVisible();
  await page.getByTestId("ai-explain-btn-mutation").click();
  await expect(page.getByTestId("ai-explain-panel-mutation").getByTestId("ai-explain-validated-content")).toBeVisible();

  // 4 & 5. Detection-miss & Finding modal explanations
  await page.getByTestId("part-a-level-3").getByRole("button", { name: "How it was evaluated", exact: true }).click();
  await page.getByTestId("explain-outcome-btn-2").click();
  await page.getByTestId("ai-explain-btn-detection_miss").click();
  await expect(page.getByTestId("ai-explain-panel-detection_miss").getByTestId("ai-explain-validated-content")).toBeVisible();

  // Open Finding modal & explain finding
  await page.getByRole("button", { name: "#101" }).click();
  await expect(page.getByTestId("finding-evidence-modal")).toBeVisible();
  await page.getByTestId("ai-explain-btn-finding").click();
  await expect(page.getByTestId("ai-explain-panel-finding").getByTestId("ai-explain-validated-content")).toBeVisible();
  await page.getByTestId("finding-evidence-modal").getByRole("button", { name: "Close" }).click();

  // 6. Comparison explanation in ScannersTab
  await page.getByTestId("nav-scanners").click();
  await page.getByTestId("ai-explain-btn-comparison").click();
  await expect(page.getByTestId("ai-explain-panel-comparison").getByTestId("ai-explain-validated-content")).toBeVisible();

  // Context change (tolerance) clears prior explanation
  await page.locator("select").first().selectOption("lines_2");
  await expect(page.getByTestId("ai-explain-panel-comparison").getByTestId("ai-explain-result")).toHaveCount(0);
});

test("Phase 3: fallback states, restricted 403, stale-response rejection, and narrow viewport", async ({ page }) => {
  await mockBaselineApis(page);

  let mode: "restricted" | "validation_failed" | "rate_limited" | "slow" = "restricted";
  await page.route("**/api/v1/ai/explain", async (route) => {
    if (mode === "restricted") {
      return route.fulfill({
        status: 403,
        contentType: "application/json",
        body: JSON.stringify({ detail: { code: "restricted_provenance", message: "User-uploaded workflows are blocked." } }),
      });
    }
    if (mode === "validation_failed") {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(makeExplainPayload("metrics", {
          ai_status: "validation_failed",
          validation_status: "failed",
          explanation: null,
          rendered_metrics: [],
          error: { code: "ai_validation_failed", message: "AI explanation failed six-category grounding validation." },
        })),
      });
    }
    if (mode === "rate_limited") {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(makeExplainPayload("metrics", {
          ai_status: "rate_limited",
          validation_status: "skipped",
          explanation: null,
          rendered_metrics: [],
          error: { code: "ai_rate_limited", message: "AI rate limit exceeded." },
        })),
      });
    }
    await new Promise((r) => setTimeout(r, 400));
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(makeExplainPayload("metrics")),
    });
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/benchmark");
  await expect(page.getByTestId("ai-explain-btn-metrics")).toBeVisible();

  // Restricted 403 -> shows restricted alert, zero evidence, zero explanation
  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(page.getByTestId("ai-explain-restricted")).toBeVisible();
  await expect(page.getByTestId("ai-explain-result")).toHaveCount(0);

  // Validation failed -> shows evidence-only status, zero explanation
  mode = "validation_failed";
  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(page.getByTestId("ai-explain-status-badge")).toContainText("Validation");
  await expect(page.getByTestId("ai-explain-validated-content")).toHaveCount(0);

  // Rate limited
  mode = "rate_limited";
  await page.getByTestId("ai-explain-retry-metrics").click();
  await expect(page.getByTestId("ai-explain-status-badge")).toContainText("Rate Limit");

  // Slow response discarded when context changes
  mode = "slow";
  await page.getByTestId("ai-explain-retry-metrics").click();
  await expect(page.getByTestId("ai-explain-loading")).toBeVisible();
  await page.locator("#tol-select").selectOption("lines_2");
  await page.waitForTimeout(500);
  await expect(page.getByTestId("ai-explain-result")).toHaveCount(0);
});

test("Phase 3: Part B metrics experiment_id propagation, workflow explanation, and stale-response isolation", async ({ page }) => {
  await mockBaselineApis(page);

  let activeExpId = 22;
  await page.route("**/api/v1/corpus/overview", async (route) => {
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        part: "B",
        caption: "Native scanner findings. No ground truth. Not a measure of accuracy.",
        experiment_id: activeExpId,
        dataset_id: null,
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
  });

  const captured: Array<{ explanation_type: string; context: Record<string, unknown> }> = [];
  let releaseDeferred: (() => void) | null = null;
  let deferNext = false;

  await page.route("**/api/v1/ai/explain", async (route) => {
    const reqBody = route.request().postDataJSON() as { explanation_type: string; context: Record<string, unknown> };
    captured.push(reqBody);
    const isDeferred = deferNext;
    deferNext = false;
    if (isDeferred) {
      await new Promise<void>((resolve) => {
        releaseDeferred = resolve;
      });
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(
          makeExplainPayload(reqBody.explanation_type, {
            explanation: {
              summary: "STALE_PART_B_RESPONSE",
              claims: [],
              limitations_acknowledged: [],
              uncertainty: null,
            },
          }),
        ),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(
        makeExplainPayload(reqBody.explanation_type, {
          evidence: {
            ...makeExplainPayload(reqBody.explanation_type).evidence,
            scope: {
              scope_ref: `scope:part_b:${reqBody.explanation_type}`,
              part: "B",
              experiment_id: activeExpId,
              tolerance: null,
              ground_truth_status: "not_applicable",
              metric_definitions: ["finding_count"],
            },
          },
          explanation: {
            summary: `FRESH_PART_B_${reqBody.explanation_type}_EXP_${activeExpId}`,
            claims: [
              {
                claim_id: "c1",
                claim_type: "evidence_observation",
                statement: "Observed Part B corpus evidence.",
                cited_refs: ["workflow:1"],
                entity_refs: ["workflow:1"],
                metric_ref: null,
              },
            ],
            limitations_acknowledged: [],
            uncertainty: null,
          },
        }),
      ),
    });
  });

  await page.goto("/corpus");
  await expect(page.getByTestId("corpus-section-overview")).toBeVisible();
  await expect(page.getByTestId("kpi-total")).toContainText("650");
  expect(captured).toHaveLength(0);

  // Part B metrics explanation pins exact top-level experiment_id (22), not null
  const metricsPanel = page.getByTestId("ai-explain-panel-metrics");
  await expect(metricsPanel).toHaveAttribute("data-context-key", "metrics-b-22");
  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(metricsPanel.getByTestId("ai-explain-validated-content")).toContainText("FRESH_PART_B_metrics_EXP_22");
  expect(captured[0]).toEqual({
    explanation_type: "metrics",
    context: { scope: "part_b", experiment_id: 22 },
  });

  // Part B workflow explanation (#50) + context switch to #51 + deferred stale rejection
  await page.getByRole("button", { name: "Workflow Explorer" }).click();
  await page.getByRole("button", { name: "Inspect" }).first().click();
  await expect(page.getByTestId("corpus-section-detail")).toBeVisible();
  expect(captured).toHaveLength(1);

  deferNext = true;
  await page.getByTestId("ai-explain-btn-workflow").click();
  await expect(page.getByTestId("ai-explain-loading")).toBeVisible();
  await page.getByRole("button", { name: "Back to Explorer" }).click();
  await page.getByRole("button", { name: "Inspect" }).nth(1).click();
  await expect(page.getByTestId("ai-explain-panel-workflow")).toHaveAttribute("data-context-key", "wf-b-51");
  await page.getByTestId("ai-explain-btn-workflow").click();
  await expect(page.getByTestId("ai-explain-panel-workflow").getByTestId("ai-explain-validated-content")).toContainText("FRESH_PART_B_workflow_EXP_22");
  expect(captured[1]).toEqual({ explanation_type: "workflow", context: { workflow_id: 50 } });
  expect(captured[2]).toEqual({ explanation_type: "workflow", context: { workflow_id: 51 } });

  // Release deferred #50 response and confirm it does not overwrite #51
  releaseDeferred?.();
  await expect(page.locator("body")).not.toContainText("STALE_PART_B_RESPONSE");
  await expect(page.getByTestId("ai-explain-panel-workflow").getByTestId("ai-explain-validated-content")).toContainText("FRESH_PART_B_workflow_EXP_22");

  // Part B experiment switch (22 -> 23) via tab remount clears old state and pins 23
  await page.getByTestId("corpus-tab-overview").click();
  await expect(page.getByTestId("corpus-section-overview")).toBeVisible();
  deferNext = true;
  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(page.getByTestId("ai-explain-loading")).toBeVisible();

  activeExpId = 23;
  await page.getByTestId("nav-benchmark").click();
  await page.getByTestId("nav-corpus").click();
  await expect(page.getByTestId("ai-explain-panel-metrics")).toHaveAttribute("data-context-key", "metrics-b-23");
  releaseDeferred?.();
  await expect(page.locator("body")).not.toContainText("STALE_PART_B_RESPONSE");

  await page.getByTestId("ai-explain-btn-metrics").click();
  await expect(page.getByTestId("ai-explain-panel-metrics").getByTestId("ai-explain-validated-content")).toContainText("FRESH_PART_B_metrics_EXP_23");
  expect(captured[captured.length - 1]).toEqual({
    explanation_type: "metrics",
    context: { scope: "part_b", experiment_id: 23 },
  });
});
