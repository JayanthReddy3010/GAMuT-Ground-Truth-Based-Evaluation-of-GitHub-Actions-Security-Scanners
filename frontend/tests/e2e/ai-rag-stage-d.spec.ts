import { expect, Page, test } from "@playwright/test";

async function mockStageDBaseline(page: Page) {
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
    if (url.includes("/api/v1/ai/status")) {
      return route.fulfill({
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
    }
    if (url.includes("/api/v1/ai/chat")) {
      const body = route.request().postDataJSON() as { message: string };
      const q = body.message.toLowerCase();
      if (q.includes("upload") || q.includes("pdf")) {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            status: "capability_unavailable",
            answer: "File and image upload analysis is not yet active in this stage (Stage E).",
            intent: "upload_analysis",
            answer_mode: "capability_unavailable",
            evidence_status: "not_applicable",
            citations: [],
            rendered_metrics: [],
            resolved_context: { dashboard_id: "guide" },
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
          answer: "GAMuT uses PostgreSQL 16 via Docker Compose on port 5433.",
          intent: "doc_question",
          answer_mode: "grounded_evidence",
          evidence_status: "verified",
          retrieval_mode: "hybrid",
          citations: [
            {
              id: "cit-1",
              kind: "documentation",
              label: "Database Setup Guide",
              source_ref: "doc:docs/DATABASE_SETUP.md:0",
              route: "/about",
            },
          ],
          rendered_metrics: [],
          resolved_context: { dashboard_id: "guide" },
          limitations: [],
          call_id: 101,
          error: null,
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({}),
    });
  });
}

test.describe("Stage D RAG and capability notice", () => {
  test("displays active doc/lexical RAG, retrieval mode badge, and keeps Stage E upload disabled", async ({
    page,
  }) => {
    await mockStageDBaseline(page);
    await page.goto("/");

    await page.getByTestId("ai-floating-launcher").click();
    const sidebar = page.getByTestId("ai-assistant-sidebar");
    await expect(sidebar).toBeVisible();

    const capNotice = page.getByTestId("ai-capability-notice");
    await expect(capNotice).toContainText("Documentation & lexical RAG");
    await expect(capNotice).toContainText("Semantic vector search");
    await expect(capNotice).toContainText("File & image uploads");
    await expect(capNotice).toContainText("Active (session-scoped)");

    const input = page.getByTestId("ai-composer-input");
    await input.fill("Search the docs for PostgreSQL database setup.");
    await page.getByTestId("ai-composer-send-btn").click();

    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Verified Evidence");
    await expect(page.getByTestId("ai-chat-retrieval-mode").last()).toHaveText("Hybrid RAG");
    await expect(page.getByTestId("ai-sidebar-citations").last()).toContainText(
      "doc:docs/DATABASE_SETUP.md:0",
    );

    await input.fill("Upload a PDF report and analyze it.");
    await page.getByTestId("ai-composer-send-btn").click();
    await expect(page.getByTestId("ai-chat-answer-mode").last()).toHaveText("Not Yet Available");
  });
});
