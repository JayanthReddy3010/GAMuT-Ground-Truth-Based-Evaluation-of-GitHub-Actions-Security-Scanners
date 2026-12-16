import { useEffect, useState } from "react";

export const CLASSES = [
  "injection",
  "excessive_permissions",
  "unpinned_dependencies",
  "privileged_triggers",
  "secrets_exposure",
] as const;

export const SLOW_SCANNERS = new Set(["semgrep", "scorecard"]);

export async function parseJsonSafe(res: Response) {
  try {
    return await res.json();
  } catch {
    return {};
  }
}

interface LabWorkflowSelectorProps {
  selectedWf: any;
  onSelectWorkflow: (wf: any) => void;
  title?: string;
  description?: string;
}

export function LabWorkflowSelector({
  selectedWf,
  onSelectWorkflow,
  title = "Base Workflow Selection",
  description = "Filter and select an existing workflow from the repository catalogue.",
}: LabWorkflowSelectorProps) {
  const [orgFilter, setOrgFilter] = useState("");
  const [repoFilter, setRepoFilter] = useState("");
  const [triggerFilter, setTriggerFilter] = useState("");
  const [sizeFilter, setSizeFilter] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [wfOffset, setWfOffset] = useState(0);
  const [wfData, setWfData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function loadWorkflows(
    nextOffset = wfOffset,
    overrides?: {
      org?: string;
      repo?: string;
      trigger?: string;
      size?: string;
      cls?: string;
      source?: string;
    },
  ) {
    setErr(null);
    setLoading(true);
    const o = overrides?.org !== undefined ? overrides.org : orgFilter;
    const r = overrides?.repo !== undefined ? overrides.repo : repoFilter;
    const t = overrides?.trigger !== undefined ? overrides.trigger : triggerFilter;
    const s = overrides?.size !== undefined ? overrides.size : sizeFilter;
    const c = overrides?.cls !== undefined ? overrides.cls : classFilter;
    const src = overrides?.source !== undefined ? overrides.source : sourceFilter;

    const params = new URLSearchParams({ limit: "10", offset: String(nextOffset) });
    if (o) params.set("org", o);
    if (r) params.set("repo", r);
    if (t) params.set("trigger", t);
    if (s) params.set("size", s);
    if (c) params.set("class", c);
    if (src) params.set("source", src);
    try {
      const res = await fetch(`/api/v1/workflows?${params.toString()}`);
      if (!res.ok) throw new Error(`Workflows HTTP ${res.status}`);
      setWfData(await res.json());
    } catch (e: any) {
      setErr(e?.message || "Failed to load workflows");
    } finally {
      setLoading(false);
    }
  }

  function resetFilters() {
    setOrgFilter("");
    setRepoFilter("");
    setTriggerFilter("");
    setSizeFilter("");
    setClassFilter("");
    setSourceFilter("");
    if (wfOffset !== 0) {
      setWfOffset(0);
    } else {
      loadWorkflows(0, { org: "", repo: "", trigger: "", size: "", cls: "", source: "" });
    }
  }

  useEffect(() => {
    loadWorkflows(wfOffset);
  }, [wfOffset]);

  const total = Number(wfData?.total ?? 0);
  const start = total === 0 ? 0 : wfOffset + 1;
  const end = Math.min(wfOffset + 10, total);

  return (
    <section className="bm-card" data-testid="lab-workflow-select">
      <div className="bm-card-head">
        <div>
          <h3>{title}</h3>
          <p className="bm-card-desc">{description}</p>
        </div>
        {selectedWf && (
          <span className="bm-pill" data-testid="lab-selected-wf-pill">
            Selected: #{selectedWf.id} ({selectedWf.source_repo})
          </span>
        )}
      </div>

      <div className="bm-filters">
        <input
          className="bm-input"
          aria-label="Filter by organization"
          placeholder="Org..."
          value={orgFilter}
          onChange={(e) => setOrgFilter(e.target.value)}
        />
        <input
          className="bm-input"
          aria-label="Filter by repository"
          placeholder="Repo..."
          value={repoFilter}
          onChange={(e) => setRepoFilter(e.target.value)}
        />
        <input
          className="bm-input"
          aria-label="Filter by trigger"
          placeholder="Trigger..."
          value={triggerFilter}
          onChange={(e) => setTriggerFilter(e.target.value)}
        />
        <select
          className="bm-select"
          aria-label="Filter by workflow size"
          value={sizeFilter}
          onChange={(e) => setSizeFilter(e.target.value)}
        >
          <option value="">All Sizes</option>
          <option value="small">small (&le;1 job)</option>
          <option value="medium">medium (2–4 jobs)</option>
          <option value="large">large (&gt;4 jobs)</option>
        </select>
        <select
          className="bm-select"
          aria-label="Filter by eligible weakness class"
          value={classFilter}
          onChange={(e) => setClassFilter(e.target.value)}
        >
          <option value="">All Eligible Classes</option>
          {CLASSES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select
          className="bm-select"
          aria-label="Filter by workflow source"
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
        >
          <option value="">All Sources</option>
          <option value="real">Real</option>
          <option value="synthetic">Synthetic</option>
          <option value="upload">Upload</option>
        </select>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => {
            if (wfOffset !== 0) setWfOffset(0);
            else loadWorkflows(0);
          }}
        >
          Filter
        </button>
        <button type="button" className="btn btn-sm" onClick={resetFilters}>
          Reset
        </button>
      </div>

      {err && (
        <div className="error-box" role="alert" style={{ marginBottom: "10px" }}>
          {err}
        </div>
      )}

      {loading && !wfData ? (
        <div style={{ padding: "12px 0" }}>Loading workflows...</div>
      ) : (wfData?.items || []).length === 0 ? (
        <div className="empty-box">No workflows match the selected filters.</div>
      ) : (
        <>
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Repository</th>
                  <th>Path</th>
                  <th>Source</th>
                  <th>Triggers</th>
                  <th>Eligible Classes</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {(wfData?.items || []).map((w: any) => (
                  <tr key={w.id} className={selectedWf?.id === w.id ? "bm-row-selected" : undefined}>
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
                    <td>
                      <span className="bm-cell-trunc" title={(w.triggers || []).join(", ")}>
                        {(w.triggers || []).join(", ") || "—"}
                      </span>
                    </td>
                    <td>{(w.eligible_classes || []).join(", ") || "—"}</td>
                    <td>
                      <button
                        type="button"
                        className={`btn btn-sm ${selectedWf?.id === w.id ? "btn-primary" : ""}`}
                        onClick={() => onSelectWorkflow(w)}
                      >
                        {selectedWf?.id === w.id ? "Selected" : "Select"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bm-pagination">
            <div className="bm-page-range">
              <strong>
                {start}–{end}
              </strong>{" "}
              of <strong>{total}</strong>
            </div>
            <div className="bm-page-controls" role="navigation" aria-label="Workflow selection pagination">
              <button
                type="button"
                className="bm-page-btn"
                aria-label="Previous workflows"
                disabled={wfOffset === 0}
                onClick={() => setWfOffset((o) => Math.max(0, o - 10))}
              >
                ‹
              </button>
              <button
                type="button"
                className="bm-page-btn"
                aria-label="Next workflows"
                disabled={wfOffset + 10 >= total}
                onClick={() => setWfOffset((o) => o + 10)}
              >
                ›
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}

interface LabExecutionSectionProps {
  mode: "operator" | "custom_edit" | "upload";
  canRun: boolean;
  buildRequestBody: (selectedScannerIds: number[]) => any;
  experimentId: number | null;
  onExperimentStarted: (expId: number) => void;
}

export function LabExecutionSection({
  mode,
  canRun,
  buildRequestBody,
  experimentId,
  onExperimentStarted,
}: LabExecutionSectionProps) {
  const [scanners, setScanners] = useState<any[]>([]);
  const [selectedScannerIds, setSelectedScannerIds] = useState<number[]>([]);
  const [includeSlow, setIncludeSlow] = useState(true);
  const [submittingRun, setSubmittingRun] = useState(false);
  const [pollingBackedOff, setPollingBackedOff] = useState(false);
  const [progress, setProgress] = useState<any>(null);
  const [results, setResults] = useState<any>(null);
  const [rawModal, setRawModal] = useState<any>(null);
  const [promoteMsg, setPromoteMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/scanners?limit=50")
      .then(async (r) => {
        if (!r.ok) return;
        const j = await r.json();
        const items = j.items || [];
        setScanners(items);
        setSelectedScannerIds(items.map((s: any) => s.id));
      })
      .catch(() => {});
  }, []);

  function toggleSlowScanners(next: boolean) {
    setIncludeSlow(next);
    const slowIds = new Set(scanners.filter((s) => SLOW_SCANNERS.has(s.name)).map((s) => s.id));
    if (next) {
      setSelectedScannerIds((prev) => Array.from(new Set([...prev, ...slowIds])));
    } else {
      setSelectedScannerIds((prev) => prev.filter((id) => !slowIds.has(id)));
    }
  }

  function toggleScanner(id: number) {
    setSelectedScannerIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  }

  async function refreshProgressAndResults(
    expId: number,
  ): Promise<{ allTerminal: boolean; queuedWithoutWorker: boolean }> {
    try {
      const pRes = await fetch(`/api/v1/experiments/${expId}/progress`);
      if (!pRes.ok) {
        const errJ = await parseJsonSafe(pRes);
        throw new Error(errJ?.error?.message || `Progress HTTP ${pRes.status}`);
      }
      const pJson = await pRes.json();
      setProgress(pJson);
      const rRes = await fetch(`/api/v1/experiments/${expId}/results`);
      if (!rRes.ok) {
        const errJ = await parseJsonSafe(rRes);
        throw new Error(errJ?.error?.message || `Results HTTP ${rRes.status}`);
      }
      setResults(await rRes.json());
      return {
        allTerminal: Boolean(pJson?.all_terminal),
        queuedWithoutWorker: Boolean(pJson?.queued_without_worker),
      };
    } catch (e: any) {
      setErr(e?.message || "Failed to refresh experiment progress");
      return { allTerminal: false, queuedWithoutWorker: false };
    }
  }

  useEffect(() => {
    if (!experimentId) {
      setProgress(null);
      setResults(null);
      setPromoteMsg(null);
      return;
    }
    let cancelled = false;
    let timerId: number | null = null;
    let idleQueuedPolls = 0;
    setPollingBackedOff(false);
    const poll = async () => {
      const st = await refreshProgressAndResults(experimentId);
      if (cancelled) return;
      if (st.allTerminal) {
        setPollingBackedOff(false);
        return;
      }
      let nextDelayMs = 1500;
      if (st.queuedWithoutWorker) {
        idleQueuedPolls += 1;
        if (idleQueuedPolls >= 4) {
          setPollingBackedOff(true);
          nextDelayMs = 5000;
        }
      } else {
        idleQueuedPolls = 0;
        setPollingBackedOff(false);
      }
      timerId = window.setTimeout(() => {
        if (!cancelled) void poll();
      }, nextDelayMs);
    };
    void poll();
    return () => {
      cancelled = true;
      if (timerId !== null) window.clearTimeout(timerId);
    };
  }, [experimentId]);

  async function runExperiment() {
    setErr(null);
    setPromoteMsg(null);
    if (selectedScannerIds.length === 0) {
      setErr("Select at least one scanner.");
      return;
    }
    const body = buildRequestBody(selectedScannerIds);
    if (!body) return;
    setSubmittingRun(true);
    try {
      const res = await fetch("/api/v1/experiments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Create experiment HTTP ${res.status}`);
      onExperimentStarted(j.experiment_id);
      void refreshProgressAndResults(j.experiment_id);
    } catch (e: any) {
      setErr(e?.message || "Failed to start experiment");
    } finally {
      setSubmittingRun(false);
    }
  }

  async function openRawExecution(executionId: number) {
    try {
      const res = await fetch(`/api/v1/executions/${executionId}/raw`);
      if (!res.ok) throw new Error(`Raw execution HTTP ${res.status}`);
      setRawModal(await res.json());
    } catch (e: any) {
      setErr(e?.message || "Failed to load raw execution");
    }
  }

  async function promoteExperiment() {
    if (!experimentId) return;
    setErr(null);
    setPromoteMsg(null);
    try {
      const res = await fetch(`/api/v1/experiments/${experimentId}/promote`, { method: "POST" });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Promote HTTP ${res.status}`);
      setPromoteMsg(`Promoted Case #${j.case_id} (${j.new_review_status}) and logged to promotion audit log.`);
    } catch (e: any) {
      setErr(e?.message || "Promotion failed");
    }
  }

  return (
    <>
      <section className="bm-card" data-testid="lab-scanner-select">
        <div className="bm-card-head">
          <div>
            <h3>Scanner Selection &amp; Execution</h3>
            <p className="bm-card-desc">
              Select pinned scanner containers to run asynchronously in isolated offline sandboxes.
            </p>
          </div>
          <label style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "0.84rem", fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={includeSlow}
              onChange={(e) => toggleSlowScanners(e.target.checked)}
              data-testid="slow-scanners-toggle"
            />
            Include slow scanners (semgrep, scorecard)
          </label>
        </div>

        <div className="dq-scanner-grid">
          {scanners.map((s) => {
            const active = selectedScannerIds.includes(s.id);
            return (
              <label key={s.id} className={`dq-scanner-chip ${active ? "selected" : ""}`}>
                <input
                  type="checkbox"
                  checked={active}
                  onChange={() => toggleScanner(s.id)}
                />
                <strong>{s.name}</strong>
                <span className="bm-wf-id">v{s.version}</span>
                {SLOW_SCANNERS.has(s.name) && <span className="bm-pill bm-pill-muted">slow</span>}
              </label>
            );
          })}
        </div>

        <div style={{ marginTop: "14px", display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-primary"
            disabled={submittingRun || !canRun}
            onClick={runExperiment}
            data-testid="lab-run-btn"
          >
            {submittingRun ? "Submitting..." : "Run Async Scan"}
          </button>
          {!canRun && (
            <span className="muted" style={{ fontSize: "0.82rem" }}>
              {mode === "upload"
                ? "Upload a valid YAML workflow above before scanning."
                : mode === "custom_edit"
                ? "Select a base workflow above to attach this scan."
                : "Select a base workflow, mutation operator, and target above before scanning."}
            </span>
          )}
        </div>

        {err && (
          <div className="error-box" role="alert" style={{ marginTop: "12px" }}>
            {err}
          </div>
        )}
      </section>

      {experimentId !== null && (
        <section className="bm-card" data-testid="lab-results-card">
          <div className="bm-card-head">
            <div>
              <h3>Experiment #{experimentId} Progress &amp; Results</h3>
              <p className="bm-card-desc">
                {mode === "upload" || results?.source === "upload"
                  ? "Native scanner findings. No ground truth."
                  : mode === "custom_edit"
                  ? "Custom, unvalidated ground truth."
                  : "Single case, illustrative, not a statistic."}
                {results?.ground_truth_status ? ` · Status: ${results.ground_truth_status}` : ""}
              </p>
            </div>
            <div className="bm-toolbar">
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => refreshProgressAndResults(experimentId)}
              >
                Refresh
              </button>
              <a
                className="btn btn-sm"
                href={`/api/v1/experiments/${experimentId}/export?format=json`}
                download
                data-testid="lab-export-json"
              >
                Export JSON
              </a>
              <a
                className="btn btn-sm"
                href={`/api/v1/experiments/${experimentId}/export?format=csv`}
                download
                data-testid="lab-export-csv"
              >
                Export CSV
              </a>
              {mode === "operator" && results?.case_id && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={promoteExperiment}
                  data-testid="promote-exp-btn"
                >
                  Promote Case
                </button>
              )}
            </div>
          </div>

          {promoteMsg && <div className="caption-banner banner-ok">{promoteMsg}</div>}

          {progress && (
            <div style={{ marginBottom: "14px" }} data-testid="lab-progress-box">
              <div className="dq-mini-stats">
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Total Jobs</span>
                  <strong>{progress.total_jobs}</strong>
                </div>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Job States</span>
                  <code className="bm-cell-trunc" title={JSON.stringify(progress.job_states)}>
                    {JSON.stringify(progress.job_states)}
                  </code>
                </div>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Execution Statuses</span>
                  <code className="bm-cell-trunc" title={JSON.stringify(progress.execution_statuses)}>
                    {JSON.stringify(progress.execution_statuses)}
                  </code>
                </div>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">State</span>
                  <strong>{progress.all_terminal ? "Completed" : "Running / Queued"}</strong>
                </div>
              </div>

              {progress.queued_without_worker && (
                <div
                  className={progress.worker_status && !progress.worker_status.alive ? "error-box" : "caption-banner"}
                  style={{ marginTop: "10px" }}
                  data-testid="lab-worker-hint"
                >
                  {progress.worker_status?.alive ? (
                    <>
                      <strong>Background worker active</strong> (<code>{progress.worker_status.worker_id}</code>):{" "}
                      {progress.total_jobs} job(s) queued and will be claimed automatically
                      {pollingBackedOff ? " (auto-polling every 5s)" : ""}.
                    </>
                  ) : progress.worker_status && !progress.worker_status.alive ? (
                    <>
                      <strong>Background worker unavailable</strong>
                      {progress.worker_status.enabled === false
                        ? " (auto-worker disabled)"
                        : progress.worker_status.last_error
                        ? `: ${progress.worker_status.last_error}`
                        : ""}
                      . {progress.total_jobs} job(s) remain queued; auto-polling continues every 5s.
                    </>
                  ) : (
                    <>
                      <strong>Waiting for background worker{pollingBackedOff ? " (polling every 5s)" : ""}:</strong>{" "}
                      {progress.total_jobs} job(s) are queued and awaiting worker pickup.
                    </>
                  )}
                </div>
              )}

              {(progress.job_errors || []).length > 0 && (
                <div className="error-box" style={{ marginTop: "10px" }} data-testid="lab-job-errors">
                  <strong>Job Errors:</strong>
                  <ul style={{ margin: "4px 0 0 18px" }}>
                    {(progress.job_errors || []).map((je: any) => (
                      <li key={je.job_id}>
                        Job #{je.job_id} ({je.state}, attempts={je.attempts}): {je.error}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {results?.executions && (
            <div className="bm-table-wrap">
              <table className="bm-table">
                <thead>
                  <tr>
                    <th>Exec ID</th>
                    <th>Scanner</th>
                    <th>Variant</th>
                    <th>Status</th>
                    <th className="bm-cell-num">Runtime (ms)</th>
                    <th className="bm-cell-num">Findings</th>
                    <th>Error</th>
                    <th>Evidence</th>
                  </tr>
                </thead>
                <tbody>
                  {results.executions.map((ex: any) => (
                    <tr key={ex.execution_id}>
                      <td>
                        <span className="bm-wf-id">#{ex.execution_id}</span>
                      </td>
                      <td>
                        <strong>{ex.scanner_name}</strong> <span className="bm-wf-id">v{ex.scanner_version}</span>
                      </td>
                      <td>{ex.variant_kind || "—"}</td>
                      <td>
                        <span className="bm-pill bm-pill-muted">{ex.status}</span>
                      </td>
                      <td className="bm-cell-num">{ex.runtime_ms ?? "—"}</td>
                      <td className="bm-cell-num">
                        <strong>{(ex.findings || []).length}</strong>
                      </td>
                      <td>
                        <code>{ex.error || "—"}</code>
                      </td>
                      <td>
                        <button type="button" className="btn btn-sm" onClick={() => openRawExecution(ex.execution_id)}>
                          Raw / Logs
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {(results?.matches || []).length > 0 && (
            <div style={{ marginTop: "16px" }}>
              <h4 className="dq-subhead">Match Outcomes</h4>
              <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Scanner</th>
                      <th>Tolerance</th>
                      <th>Outcome</th>
                    </tr>
                  </thead>
                  <tbody>
                    {results.matches.map((m: any) => (
                      <tr key={m.id}>
                        <td>
                          <strong>{m.scanner_name}</strong>
                        </td>
                        <td className="mono">{m.tolerance_used}</td>
                        <td>
                          <span className="bm-pill">{m.outcome}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {results?.executions?.some((e: any) => (e.findings || []).length > 0) && (
            <div style={{ marginTop: "16px" }}>
              <h4 className="dq-subhead">Normalised Findings</h4>
              <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Scanner</th>
                      <th>Rule</th>
                      <th>Class</th>
                      <th>File &amp; Lines</th>
                      <th>Severity</th>
                      <th>Message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {results.executions.flatMap((e: any) =>
                      (e.findings || []).map((f: any) => (
                        <tr key={f.id}>
                          <td>
                            <strong>{e.scanner_name}</strong>
                          </td>
                          <td>
                            <code>{f.rule_id}</code>
                          </td>
                          <td>
                            <span className="bm-pill">{f.mapped_class || "unmapped"}</span>
                          </td>
                          <td className="mono">
                            {f.file} L{f.line_start ?? "—"}..L{f.line_end ?? "—"}
                          </td>
                          <td>
                            <span className="bm-pill bm-pill-muted">{f.severity || "—"}</span>
                          </td>
                          <td>{f.message}</td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      )}

      {rawModal && (
        <div
          data-testid="lab-raw-modal"
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(15,23,42,0.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
            padding: "20px",
          }}
        >
          <div className="bm-card" style={{ maxWidth: "780px", width: "100%", maxHeight: "85vh", overflowY: "auto" }}>
            <div className="bm-card-head">
              <div>
                <h3>
                  Execution #{rawModal.execution_id} ({rawModal.scanner_name})
                </h3>
                <p className="bm-card-desc">
                  Status: <code>{rawModal.status}</code> · Raw SHA-256: <code>{rawModal.raw_output_hash || "—"}</code>
                </p>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setRawModal(null)}>
                Close
              </button>
            </div>
            {rawModal.error && <div className="error-box">{rawModal.error}</div>}
            <div className="code-block">{JSON.stringify(rawModal.raw_finding_records, null, 2)}</div>
          </div>
        </div>
      )}
    </>
  );
}
