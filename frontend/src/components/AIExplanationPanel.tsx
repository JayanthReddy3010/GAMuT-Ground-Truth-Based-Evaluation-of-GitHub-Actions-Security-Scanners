import { useEffect, useRef, useState } from "react";
import { useOptionalAIAssistant } from "../context/AIAssistantContext";
import {
  ExplainApiError,
  ExplainResponse,
  ExplanationType,
  RenderedMetricClaim,
  explainEvidence,
} from "../api/explain";

export type PanelState =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "response"; data: ExplainResponse }
  | { kind: "restricted"; code: string; message: string }
  | { kind: "evidence_error"; code: string; message: string }
  | { kind: "network_error"; message: string };

interface AIExplanationPanelProps {
  explanationType: ExplanationType;
  context: Record<string, unknown>;
  contextKey: string;
  buttonLabel?: string;
  compact?: boolean;
}

function formatAuthoritativeValue(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) {
    return "undefined";
  }
  return String(val);
}

function formatFraction(num: number | null, den: number | null): string {
  if (num === null && den === null) return "—";
  return `${num ?? "—"} / ${den ?? "—"}`;
}

function statusHeading(res: ExplainResponse): string {
  switch (res.ai_status) {
    case "validated":
      return res.validation_status === "passed"
        ? "AI-Assisted Explanation (Validated Against Evidence)"
        : "AI Validation Incomplete";
    case "unavailable":
      return "Evidence Only — AI Provider Unavailable";
    case "rate_limited":
      return "Evidence Only — AI Rate Limit Reached";
    case "provider_error":
      return "Evidence Only — AI Provider Error";
    case "validation_failed":
      return "Evidence Only — AI Output Failed Grounding Validation";
  }
}

export default function AIExplanationPanel({
  explanationType,
  context,
  contextKey,
  buttonLabel = "Explain with AI",
  compact = false,
}: AIExplanationPanelProps) {
  const [state, setState] = useState<PanelState>({ kind: "idle" });
  const [showRefs, setShowRefs] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const reqSeqRef = useRef(0);
  const activeKeyRef = useRef(contextKey);

  // Reset state and abort any in-flight request whenever contextKey changes.
  useEffect(() => {
    activeKeyRef.current = contextKey;
    reqSeqRef.current += 1;
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setState({ kind: "idle" });
    setShowRefs(false);
  }, [contextKey]);

  // Abort on unmount.
  useEffect(() => {
    return () => {
      if (abortRef.current) {
        abortRef.current.abort();
        abortRef.current = null;
      }
    };
  }, []);

  async function handleRequestExplanation() {
    if (state.kind === "loading") return;

    if (abortRef.current) {
      abortRef.current.abort();
    }
    const controller = new AbortController();
    abortRef.current = controller;
    const seq = ++reqSeqRef.current;
    const expectedKey = contextKey;

    setState({ kind: "loading" });

    try {
      const result = await explainEvidence(
        { explanation_type: explanationType, context },
        controller.signal,
      );
      if (
        controller.signal.aborted ||
        seq !== reqSeqRef.current ||
        activeKeyRef.current !== expectedKey
      ) {
        return;
      }
      setState({ kind: "response", data: result });
    } catch (err: unknown) {
      if (
        controller.signal.aborted ||
        seq !== reqSeqRef.current ||
        activeKeyRef.current !== expectedKey
      ) {
        return;
      }
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (err instanceof ExplainApiError) {
        if (
          err.status === 403 ||
          err.code === "restricted_provenance" ||
          err.code === "unknown_provenance"
        ) {
          setState({ kind: "restricted", code: err.code, message: err.message });
          return;
        }
        setState({ kind: "evidence_error", code: err.code, message: err.message });
        return;
      }
      setState({
        kind: "network_error",
        message: "Network failure while requesting explanation. Deterministic data remains available.",
      });
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
    }
  }

  const isLoading = state.kind === "loading";
  const isRestricted = state.kind === "restricted";
  const assistant = useOptionalAIAssistant();

  return (
    <div
      className={`ai-explain-panel ${compact ? "ai-explain-compact" : ""}`}
      data-testid={`ai-explain-panel-${explanationType}`}
      data-context-key={contextKey}
    >
      <div className="ai-explain-toolbar">
        <button
          type="button"
          className="btn btn-sm ai-explain-trigger"
          data-testid={`ai-explain-btn-${explanationType}`}
          aria-label={`${buttonLabel} (${explanationType})`}
          aria-busy={isLoading}
          disabled={isLoading}
          onClick={handleRequestExplanation}
        >
          {isLoading ? "Generating explanation..." : buttonLabel}
        </button>

        {state.kind !== "idle" && state.kind !== "loading" && !isRestricted && (
          <button
            type="button"
            className="btn btn-sm"
            data-testid={`ai-explain-retry-${explanationType}`}
            onClick={handleRequestExplanation}
          >
            Retry
          </button>
        )}

        {state.kind === "response" && assistant && (
          <button
            type="button"
            className="btn btn-sm"
            data-testid={`ai-open-in-sidebar-${explanationType}`}
            onClick={() =>
              assistant.importExplanationToSidebar(
                buttonLabel,
                state.data,
                assistant.dashboardContext,
              )
            }
          >
            Open in AI Sidebar
          </button>
        )}

        {state.kind !== "idle" && (
          <button
            type="button"
            className="btn btn-sm"
            data-testid={`ai-explain-clear-${explanationType}`}
            onClick={() => {
              reqSeqRef.current += 1;
              if (abortRef.current) abortRef.current.abort();
              setState({ kind: "idle" });
            }}
          >
            Dismiss
          </button>
        )}
      </div>

      {state.kind === "loading" && (
        <div
          className="ai-explain-status"
          role="status"
          aria-live="polite"
          data-testid="ai-explain-loading"
        >
          Retrieving authorized evidence and validating AI explanation...
        </div>
      )}

      {state.kind === "restricted" && (
        <div
          className="error-box ai-explain-alert"
          role="alert"
          data-testid="ai-explain-restricted"
        >
          <strong>Restricted Provenance ({state.code}):</strong> {state.message}
        </div>
      )}

      {state.kind === "evidence_error" && (
        <div
          className="error-box ai-explain-alert"
          role="alert"
          data-testid="ai-explain-evidence-error"
        >
          <strong>Evidence Unavailable ({state.code}):</strong> {state.message}
        </div>
      )}

      {state.kind === "network_error" && (
        <div
          className="error-box ai-explain-alert"
          role="alert"
          data-testid="ai-explain-network-error"
        >
          <strong>Request Failed:</strong> {state.message}
        </div>
      )}

      {state.kind === "response" && (
        <div className="ai-explain-body" data-testid="ai-explain-result">
          <div className="ai-explain-header">
            <span
              className={`bm-pill ${
                state.data.ai_status === "validated" &&
                state.data.validation_status === "passed"
                  ? "ai-pill-ok"
                  : "bm-pill-muted"
              }`}
              data-testid="ai-explain-status-badge"
            >
              {statusHeading(state.data)}
            </span>
            <span className="bm-wf-id" data-testid="ai-explain-scope-meta">
              Scope: Part {state.data.evidence.scope.part} · GT:{" "}
              {state.data.evidence.scope.ground_truth_status}
              {state.data.evidence.scope.tolerance
                ? ` · Tolerance: ${state.data.evidence.scope.tolerance}`
                : ""}
            </span>
          </div>

          {state.data.ai_status !== "validated" && state.data.error?.message && (
            <div
              className="ai-explain-fallback-note"
              role="status"
              data-testid="ai-explain-fallback-note"
            >
              {state.data.error.message} Authorized GAMuT evidence remains available below.
            </div>
          )}

          {state.data.ai_status === "validated" &&
            state.data.validation_status === "passed" &&
            state.data.explanation && (
              <div className="ai-explain-prose" data-testid="ai-explain-validated-content">
                <p className="ai-explain-summary">{state.data.explanation.summary}</p>
                <ul className="ai-explain-claims">
                  {state.data.explanation.claims.map((claim) => (
                    <li key={claim.claim_id} className="ai-explain-claim">
                      <span className="bm-pill bm-pill-muted">{claim.claim_type}</span>{" "}
                      <span>{claim.statement}</span>
                      {claim.cited_refs.length > 0 && (
                        <div className="ai-explain-refs-inline">
                          <span className="muted">Supporting evidence: </span>
                          {Array.from(new Set(claim.cited_refs)).map((ref) => (
                            <code key={ref} className="ai-ref-chip">
                              {ref}
                            </code>
                          ))}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
                {state.data.explanation.uncertainty && (
                  <div className="ai-explain-uncertainty">
                    <strong>Uncertainty:</strong> {state.data.explanation.uncertainty}
                  </div>
                )}
              </div>
            )}

          {state.data.rendered_metrics.length > 0 && (
            <div className="ai-explain-metrics" data-testid="ai-explain-rendered-metrics">
              <h4>Server-Rendered Deterministic Metrics</h4>
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th className="bm-cell-num">Authoritative Value</th>
                      <th className="bm-cell-num">Num / Den</th>
                      <th>Scanner</th>
                      <th>Experiment</th>
                      <th>Tolerance</th>
                      <th>Class</th>
                      <th>Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {state.data.rendered_metrics.map((m: RenderedMetricClaim) => (
                      <tr key={`${m.metric_id}-${m.scanner_id ?? "agg"}`}>
                        <td>
                          <code>{m.metric_name}</code>
                        </td>
                        <td className="bm-cell-num">
                          <strong>{formatAuthoritativeValue(m.authoritative_value)}</strong>
                        </td>
                        <td className="bm-cell-num">
                          {formatFraction(m.numerator, m.denominator)}
                        </td>
                        <td>{m.scanner_id !== null ? `#${m.scanner_id}` : "aggregate"}</td>
                        <td>{m.experiment_id !== null ? `#${m.experiment_id}` : "—"}</td>
                        <td>{m.tolerance ?? "—"}</td>
                        <td>{m.weakness_class ?? "—"}</td>
                        <td>
                          <code>{m.source}</code>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {state.data.limitations.length > 0 && (
            <div className="ai-explain-limitations" data-testid="ai-explain-limitations">
              <strong>Limitations:</strong>
              <ul>
                {state.data.limitations.map((lim, idx) => (
                  <li key={idx}>{lim}</li>
                ))}
              </ul>
            </div>
          )}

          {state.data.validation?.note && (
            <div className="muted ai-explain-note" data-testid="ai-explain-validation-note">
              {state.data.validation.note}
              {state.data.call_id !== null ? ` (Audit call #${state.data.call_id})` : ""}
            </div>
          )}

          {state.data.evidence.evidence_refs.length > 0 && (
            <div className="ai-explain-refs-toggle">
              <button
                type="button"
                className="btn btn-sm"
                aria-expanded={showRefs}
                onClick={() => setShowRefs((v) => !v)}
              >
                {showRefs
                  ? "Hide Evidence References"
                  : `Evidence References (${state.data.evidence.evidence_refs.length})`}
              </button>
              {showRefs && (
                <div className="ai-explain-refs-list" data-testid="ai-explain-evidence-refs">
                  {Array.from(new Set(state.data.evidence.evidence_refs)).map((ref) => (
                    <code key={ref} className="ai-ref-chip">
                      {ref}
                    </code>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
