import { useEffect, useState } from "react";
import { YamlSourceViewer } from "./YamlCompareViewer";

type SubTab = "overview" | "explorer" | "detail" | "comparison" | "sampling";

const MANDATORY_CAPTION = "Native scanner findings. No ground truth. Not a measure of accuracy.";

export default function CorpusPartBTab() {
  const [subTab, setSubTab] = useState<SubTab>("overview");
  const [overview, setOverview] = useState<any>(null);
  const [capabilities, setCapabilities] = useState<any>(null);
  const [loadingOverview, setLoadingOverview] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [orgFilter, setOrgFilter] = useState("");
  const [triggerFilter, setTriggerFilter] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [licenceFilter, setLicenceFilter] = useState("");
  const [dedupFilter, setDedupFilter] = useState("");
  const [explorerData, setExplorerData] = useState<any>(null);
  const [loadingExplorer, setLoadingExplorer] = useState(false);

  const [selectedWfId, setSelectedWfId] = useState<number | null>(null);
  const [wfDetail, setWfDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailScannerFilter, setDetailScannerFilter] = useState("");

  const [sampleQueue, setSampleQueue] = useState<any>(null);
  const [sampleSummary, setSampleSummary] = useState<any>(null);
  const [loadingSample, setLoadingSample] = useState(false);
  const [sampleReviewer, setSampleReviewer] = useState<"R1" | "R2" | "R3">("R1");
  const [samplePage, setSamplePage] = useState(1);
  const [faReason, setFaReason] = useState("not_exploitable_in_context");
  const [submittingFindingId, setSubmittingFindingId] = useState<number | null>(null);
  const [labelFeedback, setLabelFeedback] = useState<string | null>(null);

  async function loadOverview() {
    setLoadingOverview(true);
    setErrorMsg(null);
    try {
      const [ovRes, capRes] = await Promise.all([
        fetch("/api/v1/corpus/overview"),
        fetch("/api/v1/corpus/capabilities"),
      ]);
      if (!ovRes.ok) throw new Error(`Overview HTTP ${ovRes.status}`);
      if (!capRes.ok) throw new Error(`Capabilities HTTP ${capRes.status}`);
      setOverview(await ovRes.json());
      setCapabilities(await capRes.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load corpus overview");
    } finally {
      setLoadingOverview(false);
    }
  }

  async function loadExplorer(targetPage = page) {
    setLoadingExplorer(true);
    setErrorMsg(null);
    try {
      const params = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (search) params.set("search", search);
      if (orgFilter) params.set("org", orgFilter);
      if (triggerFilter) params.set("trigger", triggerFilter);
      if (classFilter) params.set("weakness_class", classFilter);
      if (licenceFilter) params.set("licence", licenceFilter);
      if (dedupFilter) params.set("dedup_status", dedupFilter);
      const res = await fetch(`/api/v1/corpus/workflows?${params.toString()}`);
      if (!res.ok) throw new Error(`Explorer HTTP ${res.status}`);
      setExplorerData(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load workflows");
    } finally {
      setLoadingExplorer(false);
    }
  }

  async function openWorkflowDetail(wfId: number) {
    setSelectedWfId(wfId);
    setDetailScannerFilter("");
    setSubTab("detail");
    setLoadingDetail(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/corpus/workflows/${wfId}`);
      if (!res.ok) throw new Error(`Detail HTTP ${res.status}`);
      setWfDetail(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load workflow detail");
    } finally {
      setLoadingDetail(false);
    }
  }

  async function loadSampling(targetPage = samplePage, rev = sampleReviewer) {
    setLoadingSample(true);
    setErrorMsg(null);
    try {
      const limit = 20;
      const offset = (targetPage - 1) * limit;
      const [qRes, sRes] = await Promise.all([
        fetch(`/api/v1/finding-labels/queue?blinded=true&reviewer=${rev}&limit=${limit}&offset=${offset}`),
        fetch("/api/v1/finding-labels/summary"),
      ]);
      if (!qRes.ok) throw new Error(`Queue HTTP ${qRes.status}`);
      if (!sRes.ok) throw new Error(`Summary HTTP ${sRes.status}`);
      setSampleQueue(await qRes.json());
      setSampleSummary(await sRes.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load finding-label queue");
    } finally {
      setLoadingSample(false);
    }
  }

  async function submitSampleLabel(findingId: number, label: "true_positive" | "false_alarm" | "unclear", sampleId?: string | null) {
    setSubmittingFindingId(findingId);
    setErrorMsg(null);
    setLabelFeedback(null);
    try {
      const isAdj = sampleReviewer === "R3";
      const url = isAdj ? "/api/v1/finding-labels/adjudicate" : "/api/v1/finding-labels";
      const payload = isAdj
        ? {
            finding_id: findingId,
            adjudicated_by: "R3",
            final_label: label,
            false_alarm_reason: label === "false_alarm" ? faReason : null,
          }
        : {
            finding_id: findingId,
            reviewer: sampleReviewer,
            label,
            false_alarm_reason: label === "false_alarm" ? faReason : null,
            sample_id: sampleId || null,
          };
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody?.error?.message || `Submit HTTP ${res.status}`);
      }
      setLabelFeedback(
        isAdj
          ? `Recorded R3 adjudication (${label}) for finding #${findingId}.`
          : `Saved ${sampleReviewer} label (${label}) for finding #${findingId}.`,
      );
      await loadSampling(samplePage, sampleReviewer);
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to submit label");
    } finally {
      setSubmittingFindingId(null);
    }
  }

  useEffect(() => {
    loadOverview();
  }, []);

  useEffect(() => {
    if (subTab === "explorer") loadExplorer(page);
    if (subTab === "sampling") loadSampling(samplePage, sampleReviewer);
    if (subTab === "comparison" && !sampleSummary) {
      fetch("/api/v1/finding-labels/summary")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => { if (d) setSampleSummary(d); })
        .catch(() => {});
    }
  }, [subTab, page, samplePage, sampleReviewer]);

  const ov = overview?.corpus_overview;
  const scannersObj = overview?.scanners || {};
  const scannerNames = Object.keys(scannersObj).sort();

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
        <h2 style={{ margin: 0 }}>Real-World Corpus</h2>
        <div style={{ display: "flex", gap: "8px" }}>
          <a className="btn" href="/api/v1/corpus/exports/json" download="part_b_corpus_metrics.json">Export JSON</a>
          <a className="btn" href="/api/v1/corpus/exports/csv" download="part_b_corpus_summary.csv">Export CSV</a>
        </div>
      </div>

      <div className="caption-banner" data-testid="part-b-caption">
        {overview?.caption || MANDATORY_CAPTION}
      </div>

      <nav className="nav-tabs" aria-label="Corpus sections">
        <button className={`tab-btn ${subTab === "overview" ? "active" : ""}`} onClick={() => setSubTab("overview")}>Corpus Overview</button>
        <button className={`tab-btn ${subTab === "explorer" ? "active" : ""}`} onClick={() => setSubTab("explorer")}>Workflow Explorer</button>
        <button className={`tab-btn ${subTab === "detail" ? "active" : ""}`} onClick={() => setSubTab("detail")} disabled={!selectedWfId}>
          Workflow Detail {selectedWfId ? `(#${selectedWfId})` : ""}
        </button>
        <button className={`tab-btn ${subTab === "comparison" ? "active" : ""}`} onClick={() => setSubTab("comparison")}>Scanner Comparison</button>
        <button className={`tab-btn ${subTab === "sampling" ? "active" : ""}`} onClick={() => setSubTab("sampling")}>Finding-Label Sample</button>
      </nav>

      {errorMsg && <div className="error-box" role="alert">{errorMsg}</div>}

      {subTab === "overview" && (
        <section>
          {loadingOverview && <div className="card">Loading corpus overview...</div>}
          {!loadingOverview && ov && (
            <>
              <div className="kpi-grid">
                <div className="card"><div className="kpi-label">Imported Workflows</div><div className="kpi-val" data-testid="kpi-total">{ov.total_workflows}</div></div>
                <div className="card"><div className="kpi-label">Eligible Workflows</div><div className="kpi-val" data-testid="kpi-eligible">{ov.eligible_workflows ?? ov.unique_workflows}</div></div>
                <div className="card"><div className="kpi-label">Excluded Workflows</div><div className="kpi-val" data-testid="kpi-excluded">{ov.excluded_workflows ?? 0}</div></div>
                <div className="card"><div className="kpi-label">Repositories</div><div className="kpi-val" data-testid="kpi-repos">{ov.repository_count ?? "—"}</div></div>
                <div className="card"><div className="kpi-label">Organisations</div><div className="kpi-val" data-testid="kpi-orgs">{ov.organisation_count ?? "—"}</div></div>
                <div className="card"><div className="kpi-label">Unique Valid</div><div className="kpi-val" data-testid="kpi-unique">{ov.unique_workflows}</div></div>
                <div className="card"><div className="kpi-label">Duplicates</div><div className="kpi-val" data-testid="kpi-duplicates">{ov.duplicate_workflows}</div></div>
                <div className="card"><div className="kpi-label">Invalid YAML</div><div className="kpi-val" data-testid="kpi-invalid">{ov.invalid_yaml_workflows}</div></div>
                <div className="card"><div className="kpi-label">Unsupported</div><div className="kpi-val" data-testid="kpi-unsupported">{ov.unsupported_workflows}</div></div>
                <div className="card"><div className="kpi-label">Unresolved Local Refs</div><div className="kpi-val" data-testid="kpi-unresolved">{ov.unresolved_local_refs_workflows}</div></div>
              </div>
              <div className="card">
                <h3>Scanner Execution Reliability &amp; Native Findings</h3>
                {scannerNames.length === 0 ? (
                  <div className="empty-box">No scanner records available.</div>
                ) : (
                  <table>
                    <thead>
                      <tr><th>Scanner</th><th>Version</th><th>Attempted</th><th>Completed</th><th>Failed</th><th>Timed Out</th><th>Unsupported</th><th>Skipped</th><th>Success Rate</th><th>Native Findings</th><th>Density / 100 WFs</th><th>Median (ms)</th><th>p95 (ms)</th></tr>
                    </thead>
                    <tbody>
                      {scannerNames.map((name) => {
                        const s = scannersObj[name];
                        const st = s.status_counts || {};
                        return (
                          <tr key={name}>
                            <td><strong>{name}</strong></td>
                            <td>{s.version}</td>
                            <td>{s.attempted}</td>
                            <td>{s.completed}</td>
                            <td>{st.failed ?? 0}</td>
                            <td>{st.timed_out ?? 0}</td>
                            <td>{st.unsupported ?? 0}</td>
                            <td>{st.skipped ?? 0}</td>
                            <td>{s.success_rate !== null ? `${(s.success_rate * 100).toFixed(1)}% (${s.completed}/${s.attempted})` : "—"}</td>
                            <td>{s.finding_count}</td>
                            <td>{s.finding_density_per_100_workflows ?? "—"}</td>
                            <td>{s.runtime_ms?.median ?? "—"}</td>
                            <td>{s.runtime_ms?.p95 ?? "—"}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                )}
              </div>
              {Object.keys(overview.scanners || {}).length > 0 && (
                <div className="card">
                  <h3>Native Findings by Scanner (No Ground Truth)</h3>
                  {(() => {
                    const entries = Object.entries(overview.scanners || {}) as [string, any][];
                    const maxFindings = Math.max(1, ...entries.map(([, s]) => Number(s.finding_count || 0)));
                    return (
                      <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                        {entries.map(([name, s]) => {
                          const cnt = Number(s.finding_count || 0);
                          const pct = Math.round((cnt / maxFindings) * 100);
                          return (
                            <div key={name} style={{ display: "grid", gridTemplateColumns: "110px 1fr 70px", alignItems: "center", gap: "10px" }}>
                              <strong>{name}</strong>
                              <div style={{ background: "var(--bg-surface-subtle)", borderRadius: "4px", height: "14px", overflow: "hidden" }}>
                                <div style={{ width: `${pct}%`, background: "var(--accent)", height: "100%" }} />
                              </div>
                              <span style={{ textAlign: "right", fontSize: "0.85rem" }}>{cnt}</span>
                            </div>
                          );
                        })}
                      </div>
                    );
                  })()}
                </div>
              )}
            </>
          )}
        </section>
      )}

      {subTab === "explorer" && (
        <section className="card">
          <h3>Workflow Explorer (Server-Side Paginated)</h3>
          <div className="filters-row">
            <input placeholder="Search repo or path..." value={search} onChange={(e) => setSearch(e.target.value)} />
            <input placeholder="Org..." value={orgFilter} onChange={(e) => setOrgFilter(e.target.value)} />
            <input placeholder="Trigger (e.g. pull_request)" value={triggerFilter} onChange={(e) => setTriggerFilter(e.target.value)} />
            <select value={classFilter} onChange={(e) => setClassFilter(e.target.value)}>
              <option value="">All Weakness Classes</option>
              <option value="injection">injection</option>
              <option value="excessive_permissions">excessive_permissions</option>
              <option value="unpinned_dependencies">unpinned_dependencies</option>
              <option value="privileged_triggers">privileged_triggers</option>
              <option value="secrets_exposure">secrets_exposure</option>
            </select>
            <input placeholder="Licence (e.g. MIT)" value={licenceFilter} onChange={(e) => setLicenceFilter(e.target.value)} />
            <select value={dedupFilter} onChange={(e) => setDedupFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="unique">unique</option>
              <option value="duplicate">duplicate</option>
              <option value="invalid">invalid</option>
            </select>
            <button className="btn btn-primary" onClick={() => { setPage(1); loadExplorer(1); }}>Apply Filters</button>
          </div>

          {loadingExplorer && <div>Loading workflows...</div>}
          {!loadingExplorer && explorerData?.items?.length === 0 && (
            <div className="empty-box">No Part B workflows match the current filters.</div>
          )}
          {!loadingExplorer && explorerData?.items?.length > 0 && (
            <>
              <table>
                <thead>
                  <tr><th>ID</th><th>Repository</th><th>Path</th><th>Licence</th><th>Triggers</th><th>Jobs</th><th>Status</th><th>Context</th><th>Native Findings</th><th>Action</th></tr>
                </thead>
                <tbody>
                  {explorerData.items.map((w: any) => {
                    const isInvalid = w.valid === false || w.dedup_status === "invalid";
                    const hasUnresolved = Boolean(w.has_unresolved_local_refs);
                    return (
                      <tr key={w.id}>
                        <td>{w.id}</td>
                        <td>{w.source_repo}</td>
                        <td>{w.path}</td>
                        <td>{w.licence}</td>
                        <td>{(w.triggers || []).join(", ")}</td>
                        <td>{w.job_count}</td>
                        <td>{w.dedup_status}</td>
                        <td data-testid={`wf-context-${w.id}`}>
                          {isInvalid ? (
                            <span className="chip chip-err">
                              Invalid YAML (not scanned){hasUnresolved ? "; unresolved local refs" : ""}
                            </span>
                          ) : hasUnresolved ? (
                            <span className="chip chip-warn">
                              Incomplete context (unresolved local refs)
                            </span>
                          ) : (
                            <span className="chip chip-ok">Complete context</span>
                          )}
                        </td>
                        <td>{w.native_finding_count}</td>
                        <td><button className="btn" onClick={() => openWorkflowDetail(w.id)}>Inspect</button></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <div style={{ display: "flex", justifyContent: "space-between", marginTop: "12px" }}>
                <span>Total: {explorerData.total} (Page {explorerData.page})</span>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button className="btn" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
                  <button className="btn" disabled={page * explorerData.page_size >= explorerData.total} onClick={() => setPage((p) => p + 1)}>Next</button>
                </div>
              </div>
            </>
          )}
        </section>
      )}

      {subTab === "detail" && (
        <section>
          {loadingDetail && <div className="card">Loading workflow detail...</div>}
          {!loadingDetail && wfDetail && (
            <>
              <div className="card">
                <h3>Workflow #{wfDetail.workflow.id} — {wfDetail.workflow.source_repo}</h3>
                <p><strong>Path:</strong> {wfDetail.workflow.path} | <strong>Licence:</strong> {wfDetail.workflow.licence} | <strong>Commit:</strong> {wfDetail.workflow.commit_sha || "N/A"}</p>
                <p><strong>File SHA-256:</strong> <code>{wfDetail.workflow.file_hash}</code> | <strong>Normalised SHA-256:</strong> <code>{wfDetail.workflow.normalised_hash}</code></p>
                {(() => {
                  const wf = wfDetail.workflow;
                  const isValid = wf.valid !== false;
                  const hasUnresolved = Boolean(wf.has_unresolved_local_refs);
                  const localDeps: string[] = wf.categories?.local_dependencies || [];
                  const unsupported: string[] = wf.categories?.unsupported_constructs || [];
                  const invalidReason: string | null = wf.categories?.invalid_reason || null;
                  const execCount = (wfDetail.executions || []).length;

                  if (!isValid) {
                    return (
                      <div className="error-box" data-testid="wf-detail-context-warning">
                        <strong>Invalid Workflow (Not Scanned):</strong> This workflow failed YAML/schema validation and received {execCount} scanner executions.
                        {invalidReason && <div><strong>Validation reason:</strong> {invalidReason}</div>}
                        {unsupported.length > 0 && <div><strong>Unsupported constructs:</strong> {unsupported.join(", ")}</div>}
                        {localDeps.length > 0 && (
                          <div><strong>Unresolved local references:</strong> {localDeps.map((d, idx) => <span key={d}>{idx > 0 ? ", " : ""}<code>{d}</code></span>)}</div>
                        )}
                      </div>
                    );
                  }
                  if (hasUnresolved || unsupported.length > 0) {
                    return (
                      <div className="caption-banner" data-testid="wf-detail-context-warning">
                        <strong>Incomplete Repository Context (Scanned: {execCount} scanner executions):</strong> Scanner results for workflows with unresolved local dependencies may be incomplete or affected by missing repository context. Native findings are unverified and are not confirmed vulnerabilities.
                        {unsupported.length > 0 && <div><strong>Unsupported constructs:</strong> {unsupported.join(", ")}</div>}
                        {localDeps.length > 0 && (
                          <div><strong>Unresolved local references:</strong> {localDeps.map((d, idx) => <span key={d}>{idx > 0 ? ", " : ""}<code>{d}</code></span>)}</div>
                        )}
                      </div>
                    );
                  }
                  return (
                    <div className="caption-banner banner-ok" data-testid="wf-detail-context-ok">
                      <strong>Complete Repository Context (Scanned: {execCount} scanner executions):</strong> No unresolved local references or unsupported constructs recorded for this workflow.
                    </div>
                  );
                })()}
              </div>
              <div className="card">
                <h4>Scanner Executions &amp; Raw Evidence References</h4>
                {(wfDetail.executions || []).length === 0 ? (
                  <div className="empty-box">No scanner executions recorded for this workflow.</div>
                ) : (
                  <table>
                    <thead><tr><th>Scanner</th><th>Version</th><th>Status</th><th>Runtime (ms)</th><th>Exit Code</th><th>Raw Evidence Hash</th></tr></thead>
                    <tbody>
                      {(wfDetail.executions || []).map((ex: any) => (
                        <tr key={ex.execution_id}>
                          <td><strong>{ex.scanner}</strong></td>
                          <td>{ex.scanner_version}</td>
                          <td>{ex.status}</td>
                          <td>{ex.runtime_ms ?? "—"}</td>
                          <td>{ex.exit_code ?? "—"}</td>
                          <td><code>{ex.raw_output_hash ? `${ex.raw_output_hash.slice(0, 16)}…` : "—"}</code></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
              <div className="card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "8px" }}>
                  <h4 style={{ margin: 0 }}>Native Findings (Unverified — Not Confirmed Vulnerabilities)</h4>
                  <select value={detailScannerFilter} onChange={(e) => setDetailScannerFilter(e.target.value)}>
                    <option value="">All Scanners</option>
                    {Array.from(new Set((wfDetail.native_findings || []).map((f: any) => f.scanner))).map((sc: any) => (
                      <option key={sc} value={sc}>{sc}</option>
                    ))}
                  </select>
                </div>
                {wfDetail.native_findings.length === 0 ? (
                  <div className="empty-box">No native findings recorded for this workflow.</div>
                ) : (
                  <table>
                    <thead><tr><th>Scanner</th><th>Rule</th><th>Class</th><th>Lines</th><th>Severity</th><th>Message</th><th>Evidence Ref</th></tr></thead>
                    <tbody>
                      {wfDetail.native_findings
                        .filter((f: any) => !detailScannerFilter || f.scanner === detailScannerFilter)
                        .map((f: any) => (
                        <tr key={f.id}>
                          <td>{f.scanner} ({f.scanner_version})</td>
                          <td>{f.rule_id}</td>
                          <td>{f.mapped_class || "unmapped"}</td>
                          <td>{f.line_start ?? "—"}..{f.line_end ?? "—"}</td>
                          <td>{f.severity}</td>
                          <td>{f.message}</td>
                          <td><code>{f.raw_output_hash ? `${f.raw_output_hash.slice(0, 12)}…` : "—"}</code></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
              <div className="card">
                <YamlSourceViewer
                  title={`Original YAML — ${wfDetail.workflow.path}`}
                  yamlText={wfDetail.yaml_content || "(empty)"}
                  downloadName={`workflow_${wfDetail.workflow.id}.yml`}
                />
              </div>
            </>
          )}
        </section>
      )}

      {subTab === "comparison" && (
        <section>
          <div className="card">
            <h3>Pairwise Scanner Jaccard Agreement (No Ranking / No Ground Truth)</h3>
            {(overview?.pairwise_workflow_jaccard || []).length === 0 ? (
              <div className="empty-box">No pairwise comparisons available.</div>
            ) : (
              <table>
                <thead><tr><th>Scanner A</th><th>Scanner B</th><th>Workflow Intersection / Union</th><th>Workflow Jaccard</th><th>Class Jaccard</th></tr></thead>
                <tbody>
                  {(overview?.pairwise_workflow_jaccard || []).map((row: any, idx: number) => {
                    const cl = (overview?.pairwise_class_jaccard || [])[idx];
                    return (
                      <tr key={`${row.scanner_a}-${row.scanner_b}`}>
                        <td>{row.scanner_a}</td>
                        <td>{row.scanner_b}</td>
                        <td>{row.intersection} / {row.union}</td>
                        <td>{row.jaccard !== null ? row.jaccard.toFixed(4) : "—"}</td>
                        <td>{cl?.jaccard !== null && cl?.jaccard !== undefined ? cl.jaccard.toFixed(4) : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
          <div className="card">
            <h3>Runtime Distribution (ms)</h3>
            {scannerNames.length === 0 ? (
              <div className="empty-box">No runtime statistics available.</div>
            ) : (
              <table>
                <thead><tr><th>Scanner</th><th>Min</th><th>p25</th><th>Median</th><th>p75</th><th>p95</th><th>Max</th></tr></thead>
                <tbody>
                  {scannerNames.map((name) => {
                    const rt = scannersObj[name]?.runtime_ms || {};
                    return (
                      <tr key={name}>
                        <td><strong>{name}</strong></td>
                        <td>{rt.min ?? "—"}</td>
                        <td>{rt.p25 ?? "—"}</td>
                        <td>{rt.median ?? "—"}</td>
                        <td>{rt.p75 ?? "—"}</td>
                        <td>{rt.p95 ?? "—"}</td>
                        <td>{rt.max ?? "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
          <div className="card">
            <h3>Human-Labelled Finding Precision Estimates</h3>
            {!sampleSummary?.human_labels_present ? (
              <div className="empty-box">Precision estimates are withheld until genuine human finding labels are submitted.</div>
            ) : (
              <table>
                <thead><tr><th>Scanner</th><th>Labelled / Sampled</th><th>TP / FP / Unclear</th><th>Precision (excl. unclear)</th><th>Wilson 95% CI</th></tr></thead>
                <tbody>
                  {Object.entries(sampleSummary.by_scanner || {}).map(([scName, b]: [string, any]) => (
                    <tr key={scName}>
                      <td><strong>{scName}</strong></td>
                      <td>{b.labelled} / {b.sampled}</td>
                      <td>{b.true_positive} / {b.false_alarm} / {b.unclear}</td>
                      <td>{b.precision_excluding_unclear !== null ? `${(b.precision_excluding_unclear * 100).toFixed(1)}%` : "—"}</td>
                      <td>{b.precision_wilson_95ci?.[0] !== null ? `[${(b.precision_wilson_95ci[0] * 100).toFixed(1)}%, ${(b.precision_wilson_95ci[1] * 100).toFixed(1)}%]` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <div className="card">
            <h3>Frozen Scanner Capability Matrix</h3>
            <table>
              <thead><tr><th>Scanner</th><th>injection</th><th>excessive_permissions</th><th>unpinned_dependencies</th><th>privileged_triggers</th><th>secrets_exposure</th></tr></thead>
              <tbody>
                {(capabilities?.scanners || []).map((sc: any) => (
                  <tr key={sc.name}>
                    <td><strong>{sc.name}</strong> ({sc.version})</td>
                    <td>{sc.capabilities?.injection || "no"}</td>
                    <td>{sc.capabilities?.excessive_permissions || "no"}</td>
                    <td>{sc.capabilities?.unpinned_dependencies || "no"}</td>
                    <td>{sc.capabilities?.privileged_triggers || "no"}</td>
                    <td>{sc.capabilities?.secrets_exposure || "no"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {subTab === "sampling" && (
        <section>
          <div className="card">
            <h3>Finding-Label Sample Summary</h3>
            <div className="caption-banner">Sample-based estimate of finding precision, not recall.</div>
            <div className="filters-row" style={{ marginTop: "8px" }}>
              <label>
                Reviewer:{" "}
                <select value={sampleReviewer} onChange={(e) => { setSamplePage(1); setSampleReviewer(e.target.value as "R1" | "R2" | "R3"); }}>
                  <option value="R1">R1</option>
                  <option value="R2">R2</option>
                  <option value="R3">R3 (Adjudicator)</option>
                </select>
              </label>
              <label>
                False-Alarm Reason:{" "}
                <select value={faReason} onChange={(e) => setFaReason(e.target.value)}>
                  <option value="not_exploitable_in_context">not_exploitable_in_context</option>
                  <option value="informational_or_lint">informational_or_lint</option>
                  <option value="wrong_location">wrong_location</option>
                  <option value="duplicate">duplicate</option>
                  <option value="other">other</option>
                </select>
              </label>
            </div>
            {labelFeedback && <div className="caption-banner banner-ok">{labelFeedback}</div>}
            {loadingSample && <div>Loading sample...</div>}
            {!loadingSample && sampleSummary && (
              <>
                <p>
                  <strong>Sampled Items:</strong> {sampleSummary.total_sampled_items} |{" "}
                  <strong>R1 Completed:</strong> {sampleSummary.r1_completed ?? 0} |{" "}
                  <strong>R2 Completed:</strong> {sampleSummary.r2_completed ?? 0} |{" "}
                  <strong>Cohen&apos;s Kappa (All):</strong> {sampleSummary.agreement_kappa_all ?? "N/A"} |{" "}
                  <strong>Human Labels Present:</strong> {String(sampleSummary.human_labels_present)}
                </p>
                {!sampleSummary.two_reviewer_complete && (
                  <div className="empty-box" style={{ marginBottom: "8px" }}>
                    Agreement &amp; final precision lock (§27.2): Cohen&apos;s kappa ({sampleSummary.r1_completed ?? 0}/{sampleSummary.total_sampled_items} R1, {sampleSummary.r2_completed ?? 0}/{sampleSummary.total_sampled_items} R2) remains locked until both R1 and R2 complete all sampled items.
                  </div>
                )}
                {!sampleSummary.human_labels_present ? (
                  <div className="empty-box">Precision estimates are withheld until genuine human finding labels are submitted.</div>
                ) : (
                  <table>
                    <thead><tr><th>Scanner</th><th>Labelled / Sampled</th><th>TP / FP / Unclear</th><th>Precision (excl. unclear)</th><th>Wilson 95% CI</th><th>Unclear Bounds</th></tr></thead>
                    <tbody>
                      {Object.entries(sampleSummary.by_scanner || {}).map(([scName, b]: [string, any]) => (
                        <tr key={scName}>
                          <td><strong>{scName}</strong></td>
                          <td>{b.labelled} / {b.sampled}</td>
                          <td>{b.true_positive} / {b.false_alarm} / {b.unclear}</td>
                          <td>{b.precision_excluding_unclear !== null ? `${(b.precision_excluding_unclear * 100).toFixed(1)}%` : "—"}</td>
                          <td>{b.precision_wilson_95ci?.[0] !== null ? `[${(b.precision_wilson_95ci[0] * 100).toFixed(1)}%, ${(b.precision_wilson_95ci[1] * 100).toFixed(1)}%]` : "—"}</td>
                          <td>{b.precision_lower_bound_unclear_as_fa !== null ? `[${(b.precision_lower_bound_unclear_as_fa * 100).toFixed(1)}%, ${(b.precision_upper_bound_unclear_as_tp * 100).toFixed(1)}%]` : "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </>
            )}
          </div>
          <div className="card">
            <h4>Blinded Sample Queue ({sampleReviewer})</h4>
            {!loadingSample && (sampleQueue?.items || []).length === 0 ? (
              <div className="empty-box">No finding-label sample generated yet.</div>
            ) : (
              <>
                <table>
                  <thead><tr><th>Rank</th><th>Finding ID</th><th>Class</th><th>Rule</th><th>Lines</th><th>Message</th><th>{sampleReviewer} Label</th><th>Submit Label</th></tr></thead>
                  <tbody>
                    {(sampleQueue?.items || []).map((it: any) => (
                      <tr key={it.finding_id}>
                        <td>{it.presentation_rank}</td>
                        <td>{it.finding_id}</td>
                        <td>{it.weakness_class || "unmapped"}</td>
                        <td>{it.rule_id}</td>
                        <td>{it.line_start ?? "—"}</td>
                        <td style={{ minWidth: "280px", maxWidth: "420px", wordBreak: "break-word" }}>
                          <div>{it.message}</div>
                          {it.context_excerpt && <pre style={{ fontSize: "11px", margin: "4px 0 0", whiteSpace: "pre-wrap", wordBreak: "break-word", maxHeight: "140px", overflowY: "auto" }}>{it.context_excerpt}</pre>}
                        </td>
                        <td>{it.latest_label ? `${it.latest_label.label} (rev ${it.latest_label.revision})` : "unlabelled"}</td>
                        <td>
                          <div style={{ display: "flex", gap: "4px", flexWrap: "wrap" }}>
                            <button className="btn" disabled={submittingFindingId === it.finding_id} onClick={() => submitSampleLabel(it.finding_id, "true_positive", it.sample_id)}>TP</button>
                            <button className="btn" disabled={submittingFindingId === it.finding_id} onClick={() => submitSampleLabel(it.finding_id, "false_alarm", it.sample_id)}>FA</button>
                            <button className="btn" disabled={submittingFindingId === it.finding_id} onClick={() => submitSampleLabel(it.finding_id, "unclear", it.sample_id)}>Unclear</button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div style={{ display: "flex", justifyContent: "space-between", marginTop: "12px" }}>
                  <span>Total: {sampleQueue?.total ?? 0} (Page {samplePage})</span>
                  <div style={{ display: "flex", gap: "8px" }}>
                    <button className="btn" disabled={samplePage <= 1} onClick={() => setSamplePage((p) => p - 1)}>Previous</button>
                    <button className="btn" disabled={samplePage * (sampleQueue?.limit ?? 20) >= (sampleQueue?.total ?? 0)} onClick={() => setSamplePage((p) => p + 1)}>Next</button>
                  </div>
                </div>
              </>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
