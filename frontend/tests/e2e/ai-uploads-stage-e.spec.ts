import { expect, test } from "@playwright/test";

const TINY_PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);

test.describe("Stage E Global Assistant Uploads (Mocked)", () => {
  test("attach workflow and image, preview, consent gate, remove, and beacon cleanup", async ({
    page,
  }) => {
    let beaconCalled = false;
    let deletedUid: string | null = null;
    let lastChatBody: Record<string, unknown> | null = null;

    await page.route("**/api/v1/**", async (route) => {
      const url = route.request().url();
      const method = route.request().method();

      if (url.includes("/api/v1/part-a/guide-summary")) {
        await route.fulfill({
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
        return;
      }

      if (url.includes("/api/v1/ai/status")) {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            configured: true,
            provider: "ollama",
            model: "llama3.1",
            model_version: "test",
            message: "AI Insights enabled",
          }),
        });
        return;
      }

      if (url.endsWith("/api/v1/ai/uploads/sessions") && method === "POST") {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            session_token: "tok-stage-e-mock",
            status: "active",
            total_bytes: 0,
            file_count: 0,
            expires_at: "2030-01-01T00:00:00Z",
            external_provider_configured: true,
            external_consent_required: true,
            limits: { max_file_bytes: 5242880 },
            items: [],
          }),
        });
        return;
      }

      if (url.endsWith("/api/v1/ai/uploads") && method === "POST") {
        const bodyText = route.request().postData() || "";
        const isImg = bodyText.includes("shot.png");
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            upload_uid: isImg ? "upl_img_1" : "upl_yml_1",
            display_name: isImg ? "shot.png" : "ci.yml",
            media_kind: isImg ? "image" : "yaml",
            declared_mime: isImg ? "image/png" : "text/yaml",
            detected_mime: isImg ? "image/png" : "text/yaml",
            size_bytes: isImg ? 68 : 42,
            sha256: "abc123",
            status: "ready",
            metadata: {},
            created_at: "2026-12-25T00:00:00Z",
          }),
        });
        return;
      }

      if (url.includes("/api/v1/ai/uploads/upl_") && method === "DELETE") {
        deletedUid = url.split("/").pop() || null;
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ deleted: true }),
        });
        return;
      }

      if (url.endsWith("/api/v1/ai/uploads/sessions/expire")) {
        beaconCalled = true;
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ deleted: true }),
        });
        return;
      }

      if (url.endsWith("/api/v1/ai/chat") && method === "POST") {
        lastChatBody = route.request().postDataJSON() as Record<string, unknown>;
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            status: "answered",
            answer: "Uploaded workflow ci.yml and image shot.png inspected.",
            intent: "upload_analysis",
            answer_mode: "grounded_evidence",
            evidence_status: "verified",
            citations: [
              {
                id: "cit-1",
                kind: "user_upload",
                label: "ci.yml (job:build)",
                source_ref: "upload:upl_yml_1:0",
                route: null,
              },
              {
                id: "cit-2",
                kind: "user_image",
                label: "shot.png",
                source_ref: "image:upl_img_1",
                route: null,
              },
            ],
            rendered_metrics: [],
            resolved_context: { dashboard_id: "guide" },
            limitations: [],
            retrieval_mode: "lexical",
            call_id: 101,
            error: null,
          }),
        });
        return;
      }

      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({}),
      });
    });

    await page.goto("/");
    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();
    await expect(page.getByTestId("ai-attachment-btn")).toBeEnabled();

    const fileInput = page.getByTestId("ai-attachment-input");
    await fileInput.setInputFiles([
      { name: "ci.yml", mimeType: "text/yaml", buffer: Buffer.from("name: ci\non: push\n") },
      { name: "shot.png", mimeType: "image/png", buffer: TINY_PNG },
    ]);

    await expect(page.getByTestId("ai-upload-chip-upl_yml_1")).toBeVisible();
    await expect(page.getByTestId("ai-upload-chip-upl_img_1")).toBeVisible();
    await expect(page.getByTestId("ai-upload-consent-checkbox")).toBeVisible();
    await page.getByTestId("ai-upload-consent-checkbox").check();

    await page.getByTestId("ai-composer-input").fill("Analyze my uploaded files.");
    await page.getByTestId("ai-composer-send-btn").click();

    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Verified Evidence");
    expect(lastChatBody?.upload_session_token).toBe("tok-stage-e-mock");
    expect(lastChatBody?.external_consent).toBe(true);

    // Delete one attachment
    await page.getByTestId("ai-upload-remove-upl_img_1").click();
    await expect(page.getByTestId("ai-upload-chip-upl_img_1")).toBeHidden();
    expect(deletedUid).toBe("upl_img_1");

    // Trigger pagehide cleanup beacon
    await page.evaluate(() => {
      window.dispatchEvent(new Event("pagehide"));
    });
    await expect.poll(() => beaconCalled).toBe(true);
  });
});
