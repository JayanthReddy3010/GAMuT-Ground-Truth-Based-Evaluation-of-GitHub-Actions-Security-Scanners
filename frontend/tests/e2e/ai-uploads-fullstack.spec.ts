import { expect, test } from "@playwright/test";

const RUN_FULLSTACK = process.env.GAMUT_STAGE_E_FULLSTACK_E2E === "1";

test.describe("Stage E Genuine Full-Stack Upload E2E", () => {
  test.skip(!RUN_FULLSTACK, "Run via pytest tests/test_ai_stage_e_fullstack_e2e.py");

  test("real multipart upload -> PostgreSQL chunking -> grounded chat -> delete", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");
    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();

    const uploadPromise = page.waitForResponse(
      (resp) => resp.url().endsWith("/api/v1/ai/uploads") && resp.request().method() === "POST",
    );
    await page.getByTestId("ai-attachment-input").setInputFiles({
      name: "workflow-check.yml",
      mimeType: "text/yaml",
      buffer: Buffer.from("name: check\non: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n"),
    });
    const upResp = await uploadPromise;
    expect(upResp.status()).toBe(200);
    const upJson = await upResp.json();
    const uid = upJson.upload_uid as string;
    await expect(page.getByTestId(`ai-upload-chip-${uid}`)).toBeVisible();

    const chatPromise = page.waitForResponse(
      (resp) => resp.url().endsWith("/api/v1/ai/chat") && resp.request().method() === "POST",
    );
    await page.getByTestId("ai-composer-input").fill("Summarize my uploaded workflow.");
    await page.getByTestId("ai-composer-send-btn").click();
    const chatResp = await chatPromise;
    expect(chatResp.status()).toBe(200);
    const chatJson = await chatResp.json();
    expect(chatJson.status).toBe("answered");
    expect(chatJson.intent).toBe("upload_analysis");
    expect(chatJson.citations[0].kind).toBe("user_upload");

    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Verified Evidence");

    const delPromise = page.waitForResponse(
      (resp) =>
        resp.url().includes(`/api/v1/ai/uploads/${uid}`) && resp.request().method() === "DELETE",
    );
    await page.getByTestId(`ai-upload-remove-${uid}`).click();
    const delResp = await delPromise;
    expect(delResp.status()).toBe(200);
    await expect(page.getByTestId(`ai-upload-chip-${uid}`)).toBeHidden();

    expect(pageErrors).toEqual([]);
  });
});
