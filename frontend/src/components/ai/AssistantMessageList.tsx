import { useEffect, useRef } from "react";
import { useAIAssistant } from "../../context/AIAssistantContext";
import type {
  AssistantAnswerMode,
  AssistantMessage,
  AssistantRetrievalMode,
} from "../../types/assistant";
import AssistantCitationList from "./AssistantCitationList";
import AssistantReportView from "./AssistantReportView";

function retrievalModeLabel(mode?: AssistantRetrievalMode): string | null {
  switch (mode) {
    case "hybrid":
      return "Hybrid RAG";
    case "lexical":
      return "Lexical FTS";
    case "semantic":
      return "Semantic Vector";
    case "exact_only":
      return "Exact Lookup";
    default:
      return null;
  }
}

function answerModeLabel(mode?: AssistantAnswerMode): string | null {
  switch (mode) {
    case "grounded_evidence":
      return "Verified Evidence";
    case "deterministic_app_help":
      return "App Help";
    case "general_security_knowledge":
      return "General Security";
    case "clarification":
      return "Clarification";
    case "evidence_unavailable":
      return "Evidence Unavailable";
    case "capability_unavailable":
      return "Not Yet Available";
    case "provider_unavailable":
      return "Provider Unavailable";
    case "rate_limited":
      return "Rate Limited";
    case "unsupported":
      return "Unsupported";
    default:
      return null;
  }
}

export default function AssistantMessageList({
  messages,
}: {
  messages: AssistantMessage[];
}) {
  const {
    dashboardContext,
    initialSuggestions,
    requestStatus,
    executeSuggestion,
  } = useAIAssistant();
  const listRef = useRef<HTMLDivElement | null>(null);
  const lastAssistantId = [...messages]
    .reverse()
    .find((m) => m.role === "assistant" && m.status === "complete")?.id;

  useEffect(() => {
    const el = listRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 64;
    if (nearBottom) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages]);

  return (
    <div
      ref={listRef}
      className="ai-sidebar-messages"
      role="log"
      aria-live="polite"
      aria-relevant="additions text"
      data-testid="ai-sidebar-messages"
    >
      {messages.length === 0 ? (
        <div className="ai-sidebar-empty" data-testid="ai-sidebar-empty">
          <div className="ai-empty-hero">
            <div className="ai-empty-sparkle" aria-hidden="true">
              <svg width="34" height="34" viewBox="0 0 24 24" fill="none">
                <defs>
                  <linearGradient id="gamutHeroSparkle" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#7aa7ff" />
                    <stop offset="45%" stopColor="#a78bfa" />
                    <stop offset="75%" stopColor="#67d5f5" />
                    <stop offset="100%" stopColor="#f28bc3" />
                  </linearGradient>
                </defs>
                <path
                  d="M12 1.5L14.8 9.2L22.5 12L14.8 14.8L12 22.5L9.2 14.8L1.5 12L9.2 9.2L12 1.5Z"
                  fill="url(#gamutHeroSparkle)"
                />
              </svg>
            </div>
            <h3 className="ai-empty-heading">How can I help you explore GAMuT?</h3>
            <p className="ai-empty-sub">
              Ask about dashboards, security findings, workflows, scanners or benchmark evidence.
            </p>
          </div>
          <div className="ai-empty-suggestions" data-testid="ai-suggested-prompts">
            {initialSuggestions.map((item) => (
              <button
                key={item.suggestion_id}
                type="button"
                className="ai-suggestion-pill"
                disabled={requestStatus === "pending"}
                onClick={() => void executeSuggestion(item)}
                data-testid="ai-suggested-prompt"
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      ) : (
        messages.map((msg) => (
          <article
            key={msg.id}
            className={`ai-chat-msg ai-chat-${msg.role} ${
              msg.status === "error" ? "is-error" : ""
            } ${msg.status === "cancelled" ? "is-cancelled" : ""}`}
            data-testid={`ai-chat-msg-${msg.role}`}
          >
            <div className="ai-chat-msg-meta">
              <span className="ai-chat-role">
                {msg.role === "user"
                  ? "You"
                  : msg.role === "assistant"
                    ? "GAMuT AI"
                    : "System"}
              </span>
              {msg.contextSnapshot && (
                <span className="bm-pill bm-pill-muted">
                  {msg.contextSnapshot.dashboardLabel}
                  {msg.contextSnapshot.caseId
                    ? ` · Case #${msg.contextSnapshot.caseId}`
                    : msg.contextSnapshot.workflowId
                      ? ` · WF #${msg.contextSnapshot.workflowId}`
                      : ""}
                </span>
              )}
              {msg.status === "pending" && (
                <span className="bm-pill bm-pill-muted">Pending</span>
              )}
              {msg.status === "cancelled" && (
                <span className="bm-pill bm-pill-muted">Cancelled</span>
              )}
              {answerModeLabel(msg.answerMode) && (
                <span
                  className={`bm-pill ${
                    msg.answerMode === "grounded_evidence" ? "ai-pill-ok" : "bm-pill-muted"
                  }`}
                  data-testid="ai-chat-answer-mode"
                >
                  {answerModeLabel(msg.answerMode)}
                </span>
              )}
              {retrievalModeLabel(msg.retrievalMode) && (
                <span
                  className="bm-pill bm-pill-muted"
                  data-testid="ai-chat-retrieval-mode"
                >
                  {retrievalModeLabel(msg.retrievalMode)}
                </span>
              )}
            </div>

            {msg.report ? (
              <AssistantReportView report={msg.report} />
            ) : (
              <div className="ai-chat-msg-body">{msg.content}</div>
            )}

            {(msg.renderedMetrics || msg.explainData?.rendered_metrics) &&
              (msg.renderedMetrics || msg.explainData?.rendered_metrics)!.length > 0 && (
                <div className="ai-sidebar-metrics">
                  {(msg.renderedMetrics || msg.explainData?.rendered_metrics)!.map((m) => (
                    <span key={m.metric_id} className="bm-pill bm-pill-muted">
                      {m.metric_name}:{" "}
                      {m.authoritative_value === null
                        ? "undefined"
                        : String(m.authoritative_value)}
                    </span>
                  ))}
                </div>
              )}

            {msg.limitations && msg.limitations.length > 0 && (
              <div className="muted ai-explain-note">
                {msg.limitations[0]}
              </div>
            )}

            <AssistantCitationList citations={msg.citations} />

            {msg.id === lastAssistantId &&
              msg.followUpSuggestions &&
              msg.followUpSuggestions.length > 0 &&
              (!msg.contextSnapshot ||
                msg.contextSnapshot.dashboardId === dashboardContext.dashboardId) && (
                <div
                  className="ai-followup-suggestions"
                  data-testid="ai-followup-suggestions"
                  aria-label="Verified follow-up suggestions"
                >
                  {msg.followUpSuggestions.map((s) => (
                    <button
                      key={s.suggestion_id}
                      type="button"
                      className="ai-suggestion-pill"
                      disabled={requestStatus === "pending"}
                      onClick={() => void executeSuggestion(s, msg.id)}
                      data-testid="ai-followup-suggestion"
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              )}
          </article>
        ))
      )}
    </div>
  );
}
