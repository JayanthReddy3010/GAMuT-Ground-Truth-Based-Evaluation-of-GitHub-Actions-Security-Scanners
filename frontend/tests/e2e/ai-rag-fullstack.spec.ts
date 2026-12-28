import { expect, test } from "@playwright/test";

test.describe("Stage D full-stack RAG integration", () => {
  test.skip(
    !process.env.GAMUT_STAGE_D_FULLSTACK_E2E,
    "Stage D full-stack E2E requires GAMUT_STAGE_D_FULLSTACK_E2E=1 and an isolated backend on gamut_test.",
  );

  test("real browser -> vite preview -> FastAPI -> gamut_test FTS -> real sidebar UI", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    // Zero browser route mocking for /api/v1/ai/chat: all requests hit real FastAPI + PostgreSQL.
    await page.goto("/");
    await page.getByTestId("ai-floating-launcher").click();
    await expect(page.getByTestId("ai-assistant-sidebar")).toBeVisible();

    const capNotice = page.getByTestId("ai-capability-notice");
    await expect(capNotice).toContainText("Documentation & lexical RAG");
    await expect(capNotice).toContainText("File & image uploads");

    const input = page.getByTestId("ai-composer-input");
    const sendBtn = page.getByTestId("ai-composer-send-btn");

    // Case 1: Real doc_question -> PostgreSQL FTS -> lexical fallback -> verified citation
    const docRespPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/chat") && res.request().method() === "POST",
    );
    await input.fill("Search the docs for PostgreSQL database setup.");
    await sendBtn.click();
    const docResp = await docRespPromise;
    expect(docResp.status()).toBe(200);
    const docJson = await docResp.json();
    expect(docJson.error).toBeNull();
    expect(docJson).toMatchObject({ status: "answered" });
    expect(docJson.intent).toBe("doc_question");
    expect(docJson.retrieval_mode).toBe("lexical");
    expect(docJson.citations.length).toBeGreaterThan(0);

    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Verified Evidence");
    await expect(page.getByTestId("ai-chat-retrieval-mode").last()).toHaveText("Lexical FTS");
    await expect(page.getByTestId("ai-sidebar-citations").last()).toContainText("doc:");

    // Case 2: Fabricated citation rejected by backend
    const badCitPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/chat") && res.request().method() === "POST",
    );
    await input.fill("Search the docs for scanner setup.");
    await sendBtn.click();
    const badCitResp = await badCitPromise;
    expect(badCitResp.status()).toBe(200);
    const badCitJson = await badCitResp.json();
    expect(badCitJson.status).toBe("evidence_unavailable");
    expect(badCitJson.error?.code).toBe("rag_ungrounded_citation");
    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Evidence Unavailable");
    await expect(page.getByTestId("ai-sidebar-citations").last()).not.toContainText("fabricated:999");

    // Case 3: No matching evidence in PostgreSQL FTS
    const noEvPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/chat") && res.request().method() === "POST",
    );
    await input.fill("Search the docs for xyzzynonexistenttoken987654.");
    await sendBtn.click();
    const noEvResp = await noEvPromise;
    expect(noEvResp.status()).toBe(200);
    const noEvJson = await noEvResp.json();
    expect(noEvJson.status).toBe("evidence_unavailable");
    expect(noEvJson.retrieval_mode).toBe("unavailable");
    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Evidence Unavailable");

    // Case 4: Stage E upload remains reserved
    const upPromise = page.waitForResponse(
      (res) => res.url().includes("/api/v1/ai/chat") && res.request().method() === "POST",
    );
    await input.fill("Upload a PDF report and analyze it.");
    await sendBtn.click();
    const upResp = await upPromise;
    expect(upResp.status()).toBe(200);
    const upJson = await upResp.json();
    expect(upJson.status).toBe("clarification");
    expect(upJson.intent).toBe("upload_analysis");
    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Clarification");

    expect(pageErrors).toEqual([]);
  });
});
