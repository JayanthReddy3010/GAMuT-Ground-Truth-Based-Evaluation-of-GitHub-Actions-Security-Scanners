import { useEffect, useState } from "react";

export default function AiInsightsTab() {
  const [status, setStatus] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Result Narrative
  const [narScope, setNarScope] = useState<"part_a" | "part_b">("part_a");
  const [narTol, setNarTol] = useState("overlap");
  const [narrativeRes, setNarrativeRes] = useState<any>(null);

  // Why did scanner X miss this?
  const [whyCaseId, setWhyCaseId] = useState("1");
  const [whyScannerId, setWhyScannerId] = useState("1");
  const [whyRes, setWhyRes] = useState<any>(null);

  // AI-Assisted Workflow Selection
  const [nlQuery, setNlQuery] = useState("Corpus workflows triggered by pull_request_target");
  const [draftedFilterJson, setDraftedFilterJson] = useState<string>("");
  const [filterMeta, setFilterMeta] = useState<any>(null);
  const [executedWorkflows, setExecutedWorkflows] = useState<any>(null);

  // Exploratory Finding Clustering
  const [clusterPart, setClusterPart] = useState<"A" | "B">("B");
  const [clusterRes, setClusterRes] = useState<any>(null);

  // Rule-to-Class Mapping Draft
  const [mapScannerId, setMapScannerId] = useState("1");
  const [mapRuleId, setMapRuleId] = useState("template-injection");
  const [mapDoc, setMapDoc] = useState("Detects untrusted GitHub event context in run steps.");
  const [mapRes, setMapRes] = useState<any>(null);

  const [scanners, setScanners] = useState<any[]>([]);
  const [auditCallDetail, setAuditCallDetail] = useState<any>(null);
  const [loadingOps, setLoadingOps] = useState<Record<string, boolean>>({});
  const [lastFailedRetry, setLastFailedRetry] = useState<(() => void) | null>(null);

  function setOpLoading(op: string, val: boolean) {
    setLoadingOps((prev) => ({ ...prev, [op]: val }));
  }

  async function openAuditCall(callId: number) {
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/ai/calls/${callId}`);
      if (!res.ok) throw new Error(`Audit record HTTP ${res.status}`);
      setAuditCallDetail(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load AI audit record");
    }
  }

  useEffect(() => {
    fetch("/api/v1/ai/status")
      .then(async (r) => {
        if (r.ok) setStatus(await r.json());
      })
      .catch(() => {});
    fetch("/api/v1/scanners?limit=50")
      .then(async (r) => {
        if (r.ok) {
          const j = await r.json();
          const items = j.items || [];
          setScanners(items);
          if (items.length > 0) {
            setWhyScannerId(String(items[0].id));
            setMapScannerId(String(items[0].id));
          }
        }
      })
      .catch(() => {});
  }, []);

  async function postJson(url: string, body: any) {
    setErrorMsg(null);
    setLastFailedRetry(null);
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const rawText = await res.text();
    let j: any = null;
    try {
      j = rawText ? JSON.parse(rawText) : null;
    } catch {
      j = null;
    }
    if (!res.ok) {
      if (res.status === 502 && !j?.error) {
        throw new Error(
          "Backend API unreachable (HTTP 502 Bad Gateway). Ensure the FastAPI server is running on 127.0.0.1:8000.",
        );
      }
      if (j?.error?.code === "ai_provider_error") {
        throw new Error(`AI provider error (HTTP 502): ${j.error.message}`);
      }
      throw new Error(j?.error?.message || `Request failed with HTTP ${res.status}`);
    }
    if (j === null) {
      throw new Error("Received empty or invalid JSON response from backend.");
    }
    return j;
  }

  async function handleNarrative() {
    if (loadingOps.narrative) return;
    setOpLoading("narrative", true);
    try {
      setNarrativeRes(await postJson("/api/v1/ai/narrative", { scope: narScope, tolerance: narTol }));
    } catch (e: any) {
      setErrorMsg(e?.message || "Narrative failed");
      setLastFailedRetry(() => () => handleNarrative());
    } finally {
      setOpLoading("narrative", false);
    }
  }

  async function handleWhyMissed() {
    if (loadingOps.whyMissed) return;
    setOpLoading("whyMissed", true);
    try {
      setWhyRes(
        await postJson("/api/v1/ai/why-missed", {
          case_id: Number(whyCaseId),
          scanner_id: Number(whyScannerId),
          tolerance: "overlap",
        }),
      );
    } catch (e: any) {
      setErrorMsg(e?.message || "Why-missed failed");
      setLastFailedRetry(() => () => handleWhyMissed());
    } finally {
      setOpLoading("whyMissed", false);
    }
  }

  async function handleDraftFilter() {
    if (loadingOps.filter) return;
    setOpLoading("filter", true);
    try {
      const j = await postJson("/api/v1/ai/filter", { text: nlQuery });
      setFilterMeta(j);
      setDraftedFilterJson(JSON.stringify(j.filter, null, 2));
      setExecutedWorkflows(null);
    } catch (e: any) {
      setErrorMsg(e?.message || "Filter draft failed");
      setLastFailedRetry(() => () => handleDraftFilter());
    } finally {
      setOpLoading("filter", false);
    }
  }

  async function handleConfirmAndRunFilter() {
    if (loadingOps.execFilter) return;
    setOpLoading("execFilter", true);
    setErrorMsg(null);
    setLastFailedRetry(null);
    try {
      const f = JSON.parse(draftedFilterJson);
      setExecutedWorkflows(await postJson("/api/v1/workflows/filter", f));
    } catch (e: any) {
      setErrorMsg(e?.message || "Invalid edited filter JSON or query failed");
    } finally {
      setOpLoading("execFilter", false);
    }
  }

  async function handleCluster() {
    if (loadingOps.cluster) return;
    setOpLoading("cluster", true);
    try {
      setClusterRes(await postJson("/api/v1/ai/cluster", { part: clusterPart, limit: 30 }));
    } catch (e: any) {
      setErrorMsg(e?.message || "Clustering failed");
      setLastFailedRetry(() => () => handleCluster());
    } finally {
      setOpLoading("cluster", false);
    }
  }

  async function handleMappingDraft() {
    if (loadingOps.mapping) return;
    setOpLoading("mapping", true);
    try {
      setMapRes(
        await postJson("/api/v1/ai/mapping-draft", {
          scanner_id: Number(mapScannerId),
          rule_id: mapRuleId,
          rule_documentation: mapDoc,
        }),
      );
    } catch (e: any) {
      setErrorMsg(e?.message || "Mapping draft failed");
      setLastFailedRetry(() => () => handleMappingDraft());
    } finally {
      setOpLoading("mapping", false);
    }
  }

  return (
    <div className="bm-root" data-testid="ai-insights-page">
      <div className="bm-header">
        <div>
          <h2 className="bm-title">AI Insights</h2>
          <p className="bm-subtitle">
            Optional advisory narratives, miss-analysis hypotheses, closed-schema workflow filtering, exploratory clustering, and mapping drafts.
          </p>
        </div>
        {status && (
          <span className={`sc-cap-badge ${status.available ? "sc-cap-yes" : "sc-cap-partial"}`}>
            {status.provider ? `${status.provider}${status.model ? ` · ${status.model}` : ""}` : "Optional Provider"}
          </span>
        )}
      </div>

      <div className="caption-banner" data-testid="ai-status-banner">
        <strong>Provider &amp; Research Boundary:</strong>{" "}
        {status?.message || "Checking optional AI provider configuration..."} · AI outputs are strictly advisory and never scan, score, rank scanners, or modify ground-truth labels.
      </div>

      {errorMsg && (
        <div
          className="error-box"
          role="alert"
          data-testid="ai-error-box"
          style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "10px", flexWrap: "wrap" }}
        >
          <span>{errorMsg}</span>
          {lastFailedRetry && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={lastFailedRetry}
              disabled={Object.values(loadingOps).some(Boolean)}
              data-testid="ai-retry-btn"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* Result Narrative */}
      <section className="bm-card" data-testid="ai-narrative-card">
        <div className="bm-card-head">
          <div>
            <h3>Result Narrative</h3>
            <p className="bm-card-desc">
              Generate an advisory summary of stored evaluation metrics, verified automatically by the deterministic number checker.
            </p>
          </div>
        </div>
        <div className="bm-filters">
          <select
            className="bm-select"
            aria-label="Narrative dataset scope"
            value={narScope}
            onChange={(e) => setNarScope(e.target.value as "part_a" | "part_b")}
          >
            <option value="part_a">Controlled Benchmark</option>
            <option value="part_b">Real-World Corpus</option>
          </select>
          <select
            className="bm-select"
            aria-label="Narrative tolerance"
            value={narTol}
            onChange={(e) => setNarTol(e.target.value)}
          >
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2</option>
            <option value="lines_5">lines_5</option>
            <option value="whole_step">whole_step</option>
          </select>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleNarrative}
            disabled={!!loadingOps.narrative}
            data-testid="ai-narrative-btn"
          >
            {loadingOps.narrative ? "Generating..." : "Generate Narrative"}
          </button>
        </div>
        {narrativeRes && (
          <div className="dq-version-box" data-testid="ai-narrative-result">
            <div className="dq-version-head">
              <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                <span className="bm-pill">{narrativeRes.label}</span>
                <span className={`sc-cap-badge ${narrativeRes.number_check?.passed ? "sc-cap-yes" : "sc-cap-partial"}`}>
                  Number Check: {narrativeRes.number_check?.passed ? "PASS" : "WARN"} ({narrativeRes.number_check?.checked_count ?? 0} verified)
                </span>
              </div>
              {narrativeRes.call_id && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => openAuditCall(narrativeRes.call_id)}
                  data-testid="ai-inspect-call-btn"
                >
                  Inspect Audit Record
                </button>
              )}
            </div>
            <p style={{ whiteSpace: "pre-wrap", margin: "8px 0" }}>{narrativeRes.narrative}</p>
            <div className="muted" style={{ fontSize: "0.78rem" }}>
              Call <span className="bm-wf-id">#{narrativeRes.call_id}</span> · Evidence:{" "}
              <code>{JSON.stringify(narrativeRes.evidence_refs)}</code>
            </div>
          </div>
        )}
      </section>

      {/* Why Did the Scanner Miss This? */}
      <section className="bm-card" data-testid="ai-why-missed-card">
        <div className="bm-card-head">
          <div>
            <h3>Why Did the Scanner Miss This?</h3>
            <p className="bm-card-desc">
              Formulate an advisory hypothesis for a benchmark case and scanner execution (labeled strictly as a hypothesis, not verified evidence).
            </p>
          </div>
        </div>
        <div className="bm-filters">
          <input
            className="bm-input"
            aria-label="Benchmark Case ID"
            value={whyCaseId}
            onChange={(e) => setWhyCaseId(e.target.value)}
            placeholder="Case ID..."
            style={{ width: "110px" }}
          />
          <select
            className="bm-select"
            aria-label="Scanner for miss analysis"
            value={whyScannerId}
            onChange={(e) => setWhyScannerId(e.target.value)}
          >
            {scanners.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} (v{s.version})
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleWhyMissed}
            disabled={!!loadingOps.whyMissed}
            data-testid="ai-why-missed-btn"
          >
            {loadingOps.whyMissed ? "Analyzing..." : "Analyze Case Result"}
          </button>
        </div>
        {whyRes && (
          <div className="dq-version-box" data-testid="ai-why-missed-result">
            <div className="dq-version-head">
              <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                <span className="bm-pill">{whyRes.label || "Hypothesis (Advisory)"}</span>
                <span className="bm-pill bm-pill-muted">Execution: {whyRes.execution_status}</span>
                <span className="bm-pill bm-pill-muted">Match: {whyRes.match_outcome ?? "N/A"}</span>
                <span className="bm-pill bm-pill-muted">Detection Miss: {String(whyRes.is_detection_miss)}</span>
              </div>
            </div>
            <div className="dq-version-meta" style={{ gap: "8px", marginTop: "6px" }}>
              <div>
                <strong>Hypothesis:</strong> {whyRes.hypothesis}
              </div>
              <div>
                <strong>Uncertainties:</strong> {whyRes.uncertainties}
              </div>
              <div>
                <strong>Limitations:</strong> {whyRes.limitations}
              </div>
            </div>
            <div className="code-block" style={{ marginTop: "10px" }}>
              {whyRes.diff || "(no diff available)"}
            </div>
          </div>
        )}
      </section>

      {/* AI-Assisted Workflow Selection */}
      <section className="bm-card" data-testid="ai-filter-card">
        <div className="bm-card-head">
          <div>
            <h3>AI-Assisted Workflow Selection</h3>
            <p className="bm-card-desc">
              Draft a closed-schema structured filter JSON from natural language, inspect or edit the JSON, and execute a deterministic query.
            </p>
          </div>
        </div>
        <div className="bm-filters">
          <input
            className="bm-input"
            aria-label="Natural language workflow filter query"
            style={{ minWidth: "min(100%, 260px)", flex: 1 }}
            value={nlQuery}
            onChange={(e) => setNlQuery(e.target.value)}
            data-testid="ai-filter-input"
          />
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleDraftFilter}
            disabled={!!loadingOps.filter}
            data-testid="ai-filter-draft-btn"
          >
            {loadingOps.filter ? "Drafting..." : "Draft Structured Filter"}
          </button>
        </div>
        {filterMeta && (
          <div data-testid="ai-filter-draft-result">
            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
              <span className="bm-pill">{filterMeta.label}</span>
              <span className="muted" style={{ fontSize: "0.82rem" }}>
                Inspect or edit the validated structured filter JSON before running:
              </span>
            </div>
            <textarea
              rows={8}
              className="dq-yaml-textarea"
              style={{ minHeight: "170px" }}
              value={draftedFilterJson}
              onChange={(e) => setDraftedFilterJson(e.target.value)}
              data-testid="ai-filter-json"
            />
            <button
              type="button"
              className="btn btn-primary btn-sm"
              style={{ marginTop: "10px" }}
              onClick={handleConfirmAndRunFilter}
              disabled={!!loadingOps.execFilter}
              data-testid="ai-filter-confirm-btn"
            >
              {loadingOps.execFilter ? "Executing..." : "Confirm & Execute Deterministic Query"}
            </button>
          </div>
        )}
        {executedWorkflows && (
          <div style={{ marginTop: "12px" }} data-testid="ai-filter-exec-result">
            <div style={{ marginBottom: "8px", fontSize: "0.86rem" }}>
              <strong>Matched Workflows:</strong> {executedWorkflows.total} (showing {executedWorkflows.items?.length || 0})
            </div>
            {(executedWorkflows.items || []).length > 0 && (
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Repository</th>
                      <th>Path</th>
                      <th>Source</th>
                      <th>Triggers</th>
                    </tr>
                  </thead>
                  <tbody>
                    {executedWorkflows.items.map((w: any) => (
                      <tr key={w.id}>
                        <td>
                          <span className="bm-wf-id">#{w.id}</span>
                        </td>
                        <td>
                          <span className="bm-cell-trunc" title={w.source_repo}>
                            {w.source_repo}
                          </span>
                        </td>
                        <td>
                          <span className="bm-wf-id bm-cell-trunc" title={w.path}>
                            {w.path}
                          </span>
                        </td>
                        <td>
                          <span className="bm-pill bm-pill-muted">{w.source_kind}</span>
                        </td>
                        <td>{(w.triggers || []).join(", ") || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Exploratory Finding Clustering */}
      <section className="bm-card" data-testid="ai-cluster-card">
        <div className="bm-card-head">
          <div>
            <h3>Finding Clustering</h3>
            <p className="bm-card-desc">
              Exploratory grouping of stored scanner findings (not ground truth or scanner ranking).
            </p>
          </div>
        </div>
        <div className="bm-filters">
          <select
            className="bm-select"
            aria-label="Clustering dataset scope"
            value={clusterPart}
            onChange={(e) => setClusterPart(e.target.value as "A" | "B")}
          >
            <option value="B">Real-World Corpus Findings</option>
            <option value="A">Controlled Benchmark Findings</option>
          </select>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleCluster}
            disabled={!!loadingOps.cluster}
            data-testid="ai-cluster-btn"
          >
            {loadingOps.cluster ? "Clustering..." : "Cluster Findings"}
          </button>
        </div>
        {clusterRes && (
          <div data-testid="ai-cluster-result">
            <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap", marginBottom: "10px" }}>
              <span className="bm-pill">{clusterRes.label}</span>
              <span className="bm-pill bm-pill-muted">
                {clusterRes.part === "A" ? "Controlled Benchmark" : "Real-World Corpus"}
              </span>
              {clusterRes.experiment_id != null && (
                <span className="bm-pill bm-pill-muted">Experiment #{clusterRes.experiment_id}</span>
              )}
              {Array.isArray(clusterRes.unassigned_finding_ids) && clusterRes.unassigned_finding_ids.length > 0 && (
                <span className="bm-pill bm-pill-muted">Unassigned: {clusterRes.unassigned_finding_ids.length}</span>
              )}
            </div>
            <div className="dq-two-col">
              {(clusterRes.clusters || []).map((cl: any, idx: number) => {
                const validIds: number[] = Array.from(
                  new Set<number>(
                    (cl.finding_ids || []).filter(
                      (id: any) => typeof id === "number" && Boolean(clusterRes.findings_by_id?.[id]),
                    ),
                  ),
                );
                return (
                  <div key={idx} className="dq-version-box">
                    <div className="dq-version-head">
                      <strong>{cl.cluster_name}</strong>
                      <span className="bm-pill bm-pill-muted">{validIds.length} findings</span>
                    </div>
                    <div className="dq-version-meta">
                      <div>{cl.description}</div>
                      {validIds.length > 0 && (
                        <div>
                          Finding IDs: <span className="bm-wf-id">{validIds.join(", ")}</span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* Rule-to-Class Mapping Drafts */}
      <section className="bm-card" data-testid="ai-mapping-card">
        <div className="bm-card-head">
          <div>
            <h3>Rule-to-Class Mapping Drafts</h3>
            <p className="bm-card-desc">
              Suggest a candidate weakness class for a scanner rule; human verification is required before any mapping change.
            </p>
          </div>
        </div>
        <div className="bm-filters">
          <select
            className="bm-select"
            aria-label="Scanner for mapping draft"
            value={mapScannerId}
            onChange={(e) => setMapScannerId(e.target.value)}
          >
            {scanners.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} (v{s.version})
              </option>
            ))}
          </select>
          <input
            className="bm-input"
            aria-label="Rule ID"
            value={mapRuleId}
            onChange={(e) => setMapRuleId(e.target.value)}
            placeholder="Rule ID..."
          />
          <input
            className="bm-input"
            aria-label="Rule documentation"
            value={mapDoc}
            onChange={(e) => setMapDoc(e.target.value)}
            placeholder="Rule documentation..."
            style={{ minWidth: "240px", flex: 1 }}
          />
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleMappingDraft}
            disabled={!!loadingOps.mapping}
            data-testid="ai-mapping-btn"
          >
            {loadingOps.mapping ? "Drafting..." : "Draft Mapping"}
          </button>
        </div>
        {mapRes && (
          <div className="bm-table-wrap" data-testid="ai-mapping-result">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Rule ID</th>
                  <th>Suggested Class</th>
                  <th>Human Verification</th>
                  <th>Advisory Label</th>
                  <th>Reasoning</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <code>{mapRuleId}</code>
                  </td>
                  <td>
                    <span className="bm-pill">{mapRes.suggested_class ?? "none"}</span>
                  </td>
                  <td>
                    <span className="sc-cap-badge sc-cap-partial">
                      {mapRes.human_verification_required ? "Required" : "No"}
                    </span>
                  </td>
                  <td>
                    <span className="bm-pill bm-pill-muted">{mapRes.label}</span>
                  </td>
                  <td>{mapRes.reasoning}</td>
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </section>

      {auditCallDetail && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={`AI Audit Call #${auditCallDetail.id}`}
          onClick={() => setAuditCallDetail(null)}
        >
          <div className="bm-card modal-panel modal-panel-xl" onClick={(e) => e.stopPropagation()}>
            <div className="bm-card-head">
              <div>
                <h3>AI Call Audit Record #{auditCallDetail.id}</h3>
                <p className="bm-card-desc">
                  Purpose: <code>{auditCallDetail.purpose}</code> · Model: <code>{auditCallDetail.model}</code> (
                  {auditCallDetail.model_version})
                </p>
              </div>
              <button type="button" className="btn btn-sm btn-primary" onClick={() => setAuditCallDetail(null)}>
                Close
              </button>
            </div>
            <pre
              className="yaml-lines"
              style={{ padding: "12px", background: "var(--bm-subsurface)", borderRadius: "10px", border: "1px solid var(--bm-border)" }}
            >
              {JSON.stringify(auditCallDetail, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
