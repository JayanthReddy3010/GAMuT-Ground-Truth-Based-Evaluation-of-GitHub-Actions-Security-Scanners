import { expect, test } from "@playwright/test";

test.describe("Phase 4 full-stack AI explanation integration", () => {
  test.skip(
    !process.env.GAMUT_FULLSTACK_E2E,
    "Full-stack E2E requires GAMUT_FULLSTACK_E2E=1 and an isolated backend on gamut_test.",
  );

  test("real browser -> vite preview -> FastAPI -> gamut_test -> real validator -> UI", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") {
        consoleErrors.push(msg.text());
      }
    });
    page.on("pageerror", (err) => {
      pageErrors.push(err.message);
    });

    // Zero browser route mocking for /api/v1/ai/explain: all requests hit real FastAPI.
    await page.goto("/benchmark");
    await expect(page.getByTestId("ai-explain-btn-metrics")).toBeVisible({ timeout: 15_000 });

    // 1. Authorized metrics explanation -> real backend + real validator -> deterministic metrics rendered
    const metricsRespPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/explain") && res.request().method() === "POST",
    );
    await page.getByTestId("ai-explain-btn-metrics").click();
    const metricsResp = await metricsRespPromise;
    expect(metricsResp.status()).toBe(200);
    const metricsJson = await metricsResp.json();
    expect(metricsJson.ai_status).toBe("validated");
    expect(metricsJson.validation_status).toBe("passed");

    await expect(page.getByTestId("ai-explain-validated-content")).toBeVisible();
    await expect(page.getByTestId("ai-explain-rendered-metrics")).toContainText("recall");

    // 2. Real backend validation failure: drill down to finding modal and trigger finding explain
    // The isolated backend's mocked get_ai_provider intentionally returns an ungrounded response
    // for explanation_type === "finding" so the real backend validator rejects it.
    await page.getByRole("button", { name: "Select", exact: true }).first().click();
    await expect(page.getByTestId("part-a-level-2")).toBeVisible();
    await page.getByTestId("part-a-level-2").getByRole("button", { name: /Select|Inspect/i }).first().click();
    await expect(page.getByTestId("part-a-level-3")).toBeVisible();
    await page.getByTestId("part-a-level-3").getByRole("button", { name: "How it was evaluated", exact: true }).click();

    const findingId = process.env.GAMUT_FINDING_ID || "1";
    await page.getByRole("button", { name: `#${findingId}` }).click();
    await expect(page.getByTestId("finding-evidence-modal")).toBeVisible();

    const findingRespPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/explain") && res.request().method() === "POST",
    );
    await page.getByTestId("ai-explain-btn-finding").click();
    const findingResp = await findingRespPromise;
    expect(findingResp.status()).toBe(200);
    const findingJson = await findingResp.json();
    expect(findingJson.ai_status).toBe("validation_failed");
    expect(findingJson.validation_status).toBe("failed");
    expect(findingJson.explanation).toBeNull();

    const findingPanel = page.getByTestId("ai-explain-panel-finding");
    await expect(findingPanel.getByTestId("ai-explain-fallback-note")).toBeVisible();
    await expect(findingPanel.getByTestId("ai-explain-validated-content")).toHaveCount(0);

    await page.getByTestId("finding-evidence-modal").getByRole("button", { name: "Close" }).click();

    // 3. 403 upload/restricted provenance rejection through real vite preview -> FastAPI
    const uploadWorkflowId = Number(process.env.GAMUT_UPLOAD_WORKFLOW_ID || "4");
    const restrictedResp = await page.request.post("/api/v1/ai/explain", {
      data: {
        explanation_type: "workflow",
        context: { workflow_id: uploadWorkflowId },
      },
    });
    expect(restrictedResp.status()).toBe(403);
    const restrictedBody = await restrictedResp.json();
    expect(restrictedBody?.error?.code).toBe("restricted_provenance");

    // 4. Real Stage C chat endpoint through sidebar composer -> vite preview -> FastAPI
    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
    const chatRespPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/chat") && res.request().method() === "POST",
    );
    await page.getByTestId("ai-composer-input").fill("What does this dashboard show?");
    await page.getByTestId("ai-composer-send-btn").click();
    const chatResp = await chatRespPromise;
    expect(chatResp.status()).toBe(200);
    const chatJson = await chatResp.json();
    expect(chatJson.status).toBe("answered");
    expect(chatJson.intent).toBe("dashboard_summary");
    await expect(page.getByTestId("ai-chat-msg-assistant")).toContainText("Controlled Benchmark");

    // Note: browser logs a console error on 4xx if fetch fails, but page.request does not emit browser console errors.
    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });
});
