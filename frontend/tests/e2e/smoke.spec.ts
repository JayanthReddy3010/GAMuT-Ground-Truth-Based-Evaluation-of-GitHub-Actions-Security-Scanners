import { expect, test } from "@playwright/test";

test("GAMuT UI shell, Guide view, sidebar collapse, and persistent theme toggle", async ({ page }) => {
  const pageErrors: string[] = [];
  const serverErrors: string[] = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  page.on("response", (res) => {
    if (res.status() >= 500 && !res.url().includes("/api/v1/ai/")) {
      serverErrors.push(`${res.status()} ${res.url()}`);
    }
  });

  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator(".gamut-brand-svg")).toBeVisible();

  // Verify sidebar collapse button works
  const collapseBtn = page.getByTestId("sidebar-collapse-btn");
  await expect(collapseBtn).toBeVisible();
  await collapseBtn.click();
  await collapseBtn.click();

  // Verify persistent Light/Dark theme toggle across reload and navigation
  const themeBtn = page.getByTestId("theme-toggle-btn");
  await expect(themeBtn).toBeVisible();
  await themeBtn.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

  // Navigate across all top-level tabs and expandable Interactive Lab sub-pages in dark mode
  for (const id of ["benchmark", "scanners", "dataset_quality", "corpus"]) {
    await page.getByTestId(`nav-${id}`).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  }
  await page.getByTestId("nav-lab").click();
  for (const subId of ["nav-lab-operator", "nav-lab-custom", "nav-lab-upload"]) {
    await page.getByTestId(subId).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  }
  for (const id of ["ai", "about"]) {
    await page.getByTestId(`nav-${id}`).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  }

  // Verify About this Project page & Reproducibility Manifest toggle
  await expect(page.getByTestId("about-project-page")).toBeVisible();
  const manifestBtn = page.getByTestId("toggle-repro-manifest-btn");
  if (await manifestBtn.isVisible()) {
    await manifestBtn.click();
    await manifestBtn.click();
  }

  // Restore light theme and test Benchmark case ground truth + expanded code modal
  await page.getByTestId("theme-toggle-btn").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByTestId("nav-benchmark").click();
  const firstExpand = page.getByTestId("yaml-expand-btn").first();
  if (await firstExpand.isVisible()) {
    await firstExpand.click();
    await expect(page.getByTestId("yaml-modal-close-btn")).toBeVisible();
    await page.getByTestId("yaml-modal-close-btn").click();
  }

  // Mobile viewport check
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByTestId("mobile-menu-btn")).toBeVisible();
  await page.getByTestId("mobile-menu-btn").click();
  await page.getByTestId("nav-guide").click();

  expect(pageErrors).toEqual([]);
  expect(serverErrors).toEqual([]);
});

test("AI Insights narrative error handling, retry, loading lock, and no duplicate requests", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));

  let postCount = 0;
  await page.route("**/api/v1/ai/narrative", async (route) => {
    postCount += 1;
    if (postCount === 1) {
      await route.fulfill({ status: 502, contentType: "text/plain", body: "Bad Gateway" });
      return;
    }
    if (postCount === 2) {
      await route.fulfill({
        status: 502,
        contentType: "application/json",
        body: JSON.stringify({ error: { code: "ai_provider_error", message: "AI provider HTTP 429 error", details: {} } }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        call_id: 1,
        label: "AI-generated",
        narrative: "Controlled benchmark recall was 62.9%.",
        number_check: { passed: true, checked_count: 1 },
        evidence_refs: { scope: "part_a", tolerance: "overlap" },
      }),
    });
  });

  await page.goto("/");
  await page.getByTestId("nav-ai").click();
  await expect(page.getByTestId("ai-status-banner")).toBeVisible();

  // Attempt 1: proxy-level non-JSON 502
  await page.getByTestId("ai-narrative-btn").click();
  await expect(page.getByTestId("ai-error-box")).toContainText("Backend API unreachable (HTTP 502 Bad Gateway)");
  await expect(page.getByTestId("ai-retry-btn")).toBeVisible();
  expect(postCount).toBe(1);

  // Attempt 2 (Retry): backend JSON ai_provider_error 502
  await page.getByTestId("ai-retry-btn").click();
  await expect(page.getByTestId("ai-error-box")).toContainText("AI provider error (HTTP 502): AI provider HTTP 429 error");
  expect(postCount).toBe(2);

  // Attempt 3 (Retry): 200 OK
  await page.getByTestId("ai-retry-btn").click();
  await expect(page.getByTestId("ai-narrative-result")).toContainText("Controlled benchmark recall was 62.9%.");
  expect(postCount).toBe(3);

  // Verify dark mode renders AI Insights cleanly too
  await page.getByTestId("theme-toggle-btn").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.getByTestId("ai-narrative-result")).toBeVisible();
  await page.getByTestId("theme-toggle-btn").click();

  // Test /api/v1/ai/why-missed: 502 -> Retry -> 200 (no duplicate requests)
  let wmCount = 0;
  await page.route("**/api/v1/ai/why-missed", async (route) => {
    wmCount += 1;
    if (wmCount === 1) {
      await route.fulfill({
        status: 502,
        contentType: "application/json",
        body: JSON.stringify({ error: { code: "ai_provider_error", message: "AI provider HTTP 503 error", details: {} } }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        call_id: 2,
        label: "Hypothesis, not evidence.",
        case_id: 1,
        scanner_id: 9,
        scanner_name: "zizmor",
        execution_status: "completed_zero_findings",
        match_outcome: "missed",
        is_detection_miss: true,
        hypothesis: "Pattern not matched by default rule.",
        uncertainties: "Advisory only.",
        limitations: "Does not alter stored match outcomes.",
        supporting_evidence_refs: {},
        rule_info: [],
        diff: "+ uses: actions/checkout@v4",
      }),
    });
  });

  await page.getByTestId("ai-why-missed-btn").click();
  await expect(page.getByTestId("ai-error-box")).toContainText("AI provider error (HTTP 502): AI provider HTTP 503 error");
  expect(wmCount).toBe(1);
  await page.getByTestId("ai-retry-btn").click();
  await expect(page.getByTestId("ai-why-missed-result")).toContainText("Pattern not matched by default rule.");
  expect(wmCount).toBe(2);

  // Test /api/v1/ai/cluster: proxy 502 -> Retry -> 200 (no duplicate requests)
  let clCount = 0;
  await page.route("**/api/v1/ai/cluster", async (route) => {
    clCount += 1;
    if (clCount === 1) {
      await route.fulfill({ status: 502, contentType: "text/plain", body: "Bad Gateway" });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        call_id: 3,
        part: "B",
        experiment_id: 21,
        label: "Exploratory AI-assisted cluster",
        deterministic: false,
        is_complete_partition: true,
        clusters: [{ cluster_name: "Unpinned Actions", description: "Mutable tags", finding_ids: [101] }],
        unassigned_finding_ids: [],
        findings_by_id: { 101: { finding_id: 101, scanner: "zizmor", rule_id: "unpinned-uses" } },
      }),
    });
  });

  await page.getByTestId("ai-cluster-btn").click();
  await expect(page.getByTestId("ai-error-box")).toContainText("Backend API unreachable (HTTP 502 Bad Gateway)");
  expect(clCount).toBe(1);
  await page.getByTestId("ai-retry-btn").click();
  await expect(page.getByTestId("ai-cluster-result")).toContainText("Unpinned Actions");
  expect(clCount).toBe(2);

  expect(pageErrors).toEqual([]);
});
