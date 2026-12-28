import { expect, Page, test } from "@playwright/test";

async function mockChatBaseline(page: Page) {
  await page.route("**/api/v1/**", async (route) => {
    const url = route.request().url();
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
          ],
          twin_control: [],
          jaccard_overlap: [],
          sensitivity: [],
          execution: { total: 10, completed: 10, failed: 0, timed_out: 0, unsupported: 0, skipped: 0 },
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
    if (url.includes("/api/v1/corpus/capabilities")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ scanners: [] }) });
    }
    if (url.includes("/api/v1/part-a/scanner-execution-stats")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ by_scanner: [] }) });
    }
    if (url.includes("/api/v1/part-a/disagreements")) {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [], total: 0, page: 1, page_size: 10 }) });
    }
    if (url.includes("/api/v1/part-a/workflows?")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [{ id: 10, source_repo: "org/repo-a", path: "ci.yml", case_count: 1, classes: ["injection"], archetype: "ci" }],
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
          cases: [{ case_id: 12, weakness_class: "injection", operator_id: "I1", expected_file: "ci.yml", line_start: 7, review_status: "accepted" }],
        }),
      });
    }
    if (url.includes("/api/v1/part-a/cases/12/detail")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          tab: url.includes("tab=evaluation") ? "evaluation" : "diff",
          case_id: 12,
          diff_mutant: "--- a\n+++ b",
          scanner_outcomes: [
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
          finding: { id: 101, scanner_name: "zizmor", scanner_version: "1.33.1", rule_id: "template-injection", mapped_class: "injection", file: "ci.yml", line_start: 7, line_end: 7, message: "Injection", raw: {} },
          execution: null,
        }),
      });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({}) });
  });
}

test("Stage C: multi-turn chat, bounded history, lab routes, FindingModal context, and race protection", async ({
  page,
}) => {
  await mockChatBaseline(page);

  const chatRequests: Array<{ message: string; context: Record<string, unknown>; history: unknown[] }> = [];
  let releaseDelayedFirst: (() => void) | null = null;
  let delayNext = false;

  await page.route("**/api/v1/ai/chat", async (route) => {
    const body = route.request().postDataJSON() as {
      message: string;
      context: Record<string, unknown>;
      history: unknown[];
    };
    chatRequests.push(body);

    if (delayNext) {
      delayNext = false;
      await new Promise<void>((resolve) => {
        releaseDelayedFirst = resolve;
      });
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "answered",
          answer: "STALE_ANSWER_SHOULD_BE_DISCARDED",
          intent: "dashboard_summary",
          answer_mode: "deterministic_app_help",
          evidence_status: "not_applicable",
          citations: [],
          rendered_metrics: [],
          resolved_context: body.context,
          limitations: [],
          call_id: null,
          error: null,
        }),
      });
    }

    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        status: "answered",
        answer: `Grounded answer for ${body.context.dashboard_id}: ${body.message}`,
        intent: "workflow_explanation",
        answer_mode: "grounded_evidence",
        evidence_status: "verified",
        citations: [
          { id: "c1", kind: "benchmark_record", label: "Workflow #10", source_ref: "workflow:10", route: "/benchmark" },
        ],
        rendered_metrics: [],
        resolved_context: body.context,
        limitations: [],
        call_id: 1,
        error: null,
      }),
    });
  });

  await page.goto("/");
  await page.getByTestId("ai-floating-launcher").click();

  // Turn 1
  await page.getByTestId("ai-composer-input").fill("What does this dashboard show?");
  await page.getByTestId("ai-composer-send-btn").click();
  await expect(page.getByTestId("ai-chat-msg-assistant").first()).toContainText("Grounded answer for guide");
  await expect(page.getByTestId("ai-chat-answer-mode").first()).toHaveText("Verified Evidence");

  // Turn 2 sends bounded history
  await page.getByTestId("ai-composer-input").fill("Tell me more.");
  await page.getByTestId("ai-composer-send-btn").click();
  await expect(page.getByTestId("ai-chat-msg-assistant").nth(1)).toContainText("Tell me more.");
  expect(chatRequests[1].history.length).toBe(2);

  // Visit all 3 Interactive Lab routes and verify context updates without leaking editor text
  await page.getByRole("button", { name: "Interactive Lab" }).click();
  for (const [testId, label] of [
    ["nav-lab-operator", "Operator Mutation Lab"],
    ["nav-lab-custom", "Custom Free Edit"],
    ["nav-lab-upload", "Upload Workflow YAML"],
  ] as const) {
    await page.getByTestId(testId).click();
    await expect(page.getByTestId("ai-context-dashboard")).toHaveText(label);
  }

  // Race condition: start delayed request on Benchmark, switch to Corpus, ensure stale answer is discarded
  await page.getByTestId("nav-benchmark").click();
  delayNext = true;
  await page.getByTestId("ai-composer-input").fill("Slow benchmark question");
  await page.getByTestId("ai-composer-send-btn").click();
  await expect(page.getByTestId("ai-composer-cancel-btn")).toBeVisible();

  // Switch route while pending -> cancels and prevents stale overwrite
  await page.getByTestId("nav-corpus").click();
  releaseDelayedFirst?.();
  await page.waitForTimeout(200);
  await expect(page.getByTestId("ai-assistant-sidebar")).not.toContainText("STALE_ANSWER_SHOULD_BE_DISCARDED");

  // FindingModal context override & Escape layer priority:
  // Keep sidebar open while opening #101 (FindingModal z-index 1000 sits above sidebar 900)
  await page.getByTestId("ai-close-sidebar-btn").click();
  await page.getByTestId("nav-benchmark").click();
  await page.getByRole("button", { name: "Select", exact: true }).first().click();
  await page.getByTestId("part-a-level-2").getByRole("button", { name: /Select|Inspect/i }).first().click();
  await page.getByTestId("part-a-level-3").getByRole("button", { name: "How it was evaluated", exact: true }).click();
  await page.getByRole("button", { name: "#101" }).click();
  await expect(page.getByTestId("finding-evidence-modal")).toBeVisible();
  // Reopen sidebar via Escape-closed modal -> open sidebar first, then open modal
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("finding-evidence-modal")).toHaveCount(0);
  await page.getByTestId("ai-floating-launcher").click();
  await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
  await page.getByRole("button", { name: "#101" }).click();
  await expect(page.getByTestId("finding-evidence-modal")).toBeVisible();
  await expect(page.getByTestId("ai-context-chips")).toContainText("Finding #101");

  // Escape closes FindingModal first, leaving sidebar open and clearing Finding #101 chip
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("finding-evidence-modal")).toHaveCount(0);
  await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
  await expect(page.getByTestId("ai-context-chips")).not.toContainText("Finding #101");
});
