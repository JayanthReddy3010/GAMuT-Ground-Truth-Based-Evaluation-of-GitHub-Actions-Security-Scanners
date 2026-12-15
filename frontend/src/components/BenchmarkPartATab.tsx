import { useEffect, useState } from "react";
import FindingModal from "./FindingModal";
import { UnifiedDiffViewer } from "./YamlCompareViewer";

type CaseTab = "diff" | "ground_truth" | "validation" | "scanners" | "evaluation";

interface BenchmarkPartATabProps {
  initialCaseId?: number | null;
}

export default function BenchmarkPartATab({ initialCaseId = null }: BenchmarkPartATabProps) {
  const [tolerance, setTolerance] = useState<string>("overlap");
  const [metrics, setMetrics] = useState<any>(null);
  const [guideSummary, setGuideSummary] = useState<any>(null);
  const [loadingMetrics, setLoadingMetrics] = useState(false);

  // Level 1: Workflows
  const [wfPage, setWfPage] = useState(1);
  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [archetypeFilter, setArchetypeFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [workflowsData, setWorkflowsData] = useState<any>(null);
  const [loadingWfs, setLoadingWfs] = useState(false);

  // Level 2: Selected Workflow -> Cases (NO YAML)
  const [selectedWfId, setSelectedWfId] = useState<number | null>(null);
  const [wfCasesData, setWfCasesData] = useState<any>(null);
  const [loadingCases, setLoadingCases] = useState(false);

  // Level 3: Selected Case -> On-demand tabs
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(initialCaseId);
  const [caseTab, setCaseTab] = useState<CaseTab>("diff");
  const [caseDetail, setCaseDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [modalFindingId, setModalFindingId] = useState<number | null>(null);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function loadMetrics(tol = tolerance) {
    setLoadingMetrics(true);
    setErrorMsg(null);
    try {
      const [mRes, gRes] = await Promise.all([
        fetch(`/api/v1/metrics/benchmark?tolerance=${encodeURIComponent(tol)}&replicates=1000`),
        fetch("/api/v1/part-a/guide-summary"),
      ]);
      if (!mRes.ok) throw new Error(`Metrics HTTP ${mRes.status}`);
      if (!gRes.ok) throw new Error(`Summary HTTP ${gRes.status}`);
      setMetrics(await mRes.json());
      setGuideSummary(await gRes.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load Part A metrics");
    } finally {
      setLoadingMetrics(false);
    }
  }

  async function loadWorkflows(targetPage = wfPage) {
    setLoadingWfs(true);
    setErrorMsg(null);
    try {
      const params = new URLSearchParams({ page: String(targetPage), page_size: "10" });
      if (search) params.set("search", search);
      if (classFilter) params.set("class", classFilter);
      if (archetypeFilter) params.set("archetype", archetypeFilter);
      if (sourceFilter) params.set("source", sourceFilter);
      const res = await fetch(`/api/v1/part-a/workflows?${params.toString()}`);
      if (!res.ok) throw new Error(`Workflows HTTP ${res.status}`);
      setWorkflowsData(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load Part A workflows");
    } finally {
      setLoadingWfs(false);
    }
  }

  async function selectWorkflow(wfId: number) {
    setSelectedWfId(wfId);
    setSelectedCaseId(null);
    setCaseDetail(null);
    setLoadingCases(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/part-a/workflows/${wfId}/cases`);
      if (!res.ok) throw new Error(`Workflow cases HTTP ${res.status}`);
      setWfCasesData(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load workflow cases");
    } finally {
      setLoadingCases(false);
    }
  }

  async function loadCaseDetail(caseId: number, tab: CaseTab, tol = tolerance) {
    setSelectedCaseId(caseId);
    setCaseTab(tab);
    setLoadingDetail(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/part-a/cases/${caseId}/detail?tab=${tab}&tolerance=${encodeURIComponent(tol)}`);
      if (!res.ok) throw new Error(`Case detail HTTP ${res.status}`);
      setCaseDetail(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load case detail");
    } finally {
      setLoadingDetail(false);
    }
  }

  useEffect(() => {
    loadMetrics(tolerance);
  }, [tolerance]);

  useEffect(() => {
    loadWorkflows(wfPage);
  }, [wfPage]);

  useEffect(() => {
    if (initialCaseId) {
      loadCaseDetail(initialCaseId, "diff", tolerance);
    }
  }, [initialCaseId]);

  const execInfo = metrics?.execution || {};
  const recallRows = (metrics?.recall || []).filter((r: any) => r.evaluable);

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "12px" }}>
        <h2 style={{ margin: 0 }}>Controlled Benchmark (Ground-Truth Evaluation)</h2>
        <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
          <label htmlFor="tol-select">Tolerance:</label>
          <select id="tol-select" value={tolerance} onChange={(e) => setTolerance(e.target.value)}>
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2 (±2)</option>
            <option value="lines_5">lines_5 (±5)</option>
            <option value="whole_step">whole_step</option>
          </select>
          <a className="btn" href={`/api/v1/part-a/exports/json?tolerance=${tolerance}`} download>Export JSON</a>
          <a className="btn" href={`/api/v1/part-a/exports/csv?tolerance=${tolerance}`} download>Export CSV</a>
          <a className="btn" href="/api/v1/part-a/reproducibility-manifest" download="part_a_reproducibility_manifest.json">Reproducibility Manifest</a>
        </div>
      </div>

      {errorMsg && <div className="error-box" role="alert">{errorMsg}</div>}

      {/* Summary Strip */}
      <div className="kpi-grid">
        <div className="card"><div className="kpi-label">Experiment ID</div><div className="kpi-val" data-testid="part-a-exp-id">{metrics?.experiment_id ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">Base Workflows</div><div className="kpi-val">{guideSummary?.workflow_count ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">Accepted Cases</div><div className="kpi-val" data-testid="part-a-cases">{guideSummary?.accepted_case_count ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">Canonical Executions</div><div className="kpi-val">{execInfo.total_executions ?? execInfo.completed ?? execInfo.attempted ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">Tolerance</div><div className="kpi-val" style={{ fontSize: "1.1rem" }}>{tolerance}</div></div>
      </div>

      {/* Master-Detail: Level 1 -> Level 2 -> Level 3 */}
      <div className="card" data-testid="part-a-level-1">
        <h3>Level 1 — Part A Workflows (Server-Side Paginated)</h3>
        <div className="filters-row">
          <input placeholder="Search repo or path..." value={search} onChange={(e) => setSearch(e.target.value)} />
          <select value={classFilter} onChange={(e) => setClassFilter(e.target.value)}>
            <option value="">All Classes</option>
            <option value="injection">injection</option>
            <option value="excessive_permissions">excessive_permissions</option>
            <option value="unpinned_dependencies">unpinned_dependencies</option>
            <option value="privileged_triggers">privileged_triggers</option>
            <option value="secrets_exposure">secrets_exposure</option>
          </select>
          <input placeholder="Archetype..." value={archetypeFilter} onChange={(e) => setArchetypeFilter(e.target.value)} />
          <select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
            <option value="">All Sources</option>
            <option value="real">Real (Permissive)</option>
            <option value="synthetic">Synthetic</option>
          </select>
          <button className="btn btn-primary" onClick={() => { setWfPage(1); loadWorkflows(1); }}>Apply Filters</button>
        </div>

        {loadingWfs && <div>Loading Part A workflows...</div>}
        {!loadingWfs && workflowsData?.items?.length === 0 && <div className="empty-box">No workflows match filters.</div>}
        {!loadingWfs && workflowsData?.items?.length > 0 && (
          <>
            <table>
              <thead><tr><th>ID</th><th>Repository</th><th>Path</th><th>Source</th><th>Archetype</th><th>Classes</th><th>Cases</th><th>Action</th></tr></thead>
              <tbody>
                {workflowsData.items.map((w: any) => (
                  <tr key={w.id} className={selectedWfId === w.id ? "row-selected" : undefined}>
                    <td>{w.id}</td>
                    <td>{w.source_repo}</td>
                    <td>{w.path}</td>
                    <td>{w.source_kind}</td>
                    <td>{w.archetype || "—"}</td>
                    <td>{(w.classes || []).join(", ")}</td>
                    <td>{w.case_count}</td>
                    <td><button className="btn" onClick={() => selectWorkflow(w.id)}>Select</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ display: "flex", justifyContent: "space-between", marginTop: "10px" }}>
              <span>Total Workflows: {workflowsData.total} (Page {workflowsData.page})</span>
              <div style={{ display: "flex", gap: "8px" }}>
                <button className="btn" disabled={wfPage <= 1} onClick={() => setWfPage((p) => p - 1)}>Previous</button>
                <button className="btn" disabled={wfPage * workflowsData.page_size >= workflowsData.total} onClick={() => setWfPage((p) => p + 1)}>Next</button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Level 2: Selected Workflow -> Case List (No YAML) */}
      {selectedWfId !== null && (
        <div className="card" data-testid="part-a-level-2">
          <h3>Level 2 — Cases for Workflow #{selectedWfId} ({wfCasesData?.workflow?.source_repo})</h3>
          {loadingCases && <div>Loading cases...</div>}
          {!loadingCases && wfCasesData?.cases && (
            <table>
              <thead><tr><th>Case ID</th><th>Class</th><th>Operator</th><th>Status</th><th>Target Path</th><th>Lines</th><th>Action</th></tr></thead>
              <tbody>
                {wfCasesData.cases.map((c: any) => (
                  <tr key={c.case_id} className={selectedCaseId === c.case_id ? "row-selected" : undefined}>
                    <td><strong>#{c.case_id}</strong></td>
                    <td><span className="chip">{c.weakness_class}</span></td>
                    <td><span className="chip">{c.operator_id}</span></td>
                    <td><span className="chip">{c.review_status}</span></td>
                    <td><code>{c.target_path}</code></td>
                    <td>L{c.line_start}..L{c.line_end}</td>
                    <td><button className="btn btn-primary" onClick={() => loadCaseDetail(c.case_id, "diff", tolerance)}>Inspect Case</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Level 3: Selected Case -> On-Demand Tabs */}
      {selectedCaseId !== null && (
        <div className="card" data-testid="part-a-level-3">
          <h3>Level 3 — Case #{selectedCaseId} Detail</h3>
          <nav className="nav-tabs" aria-label="Case detail tabs">
            <button className={`tab-btn ${caseTab === "diff" ? "active" : ""}`} onClick={() => loadCaseDetail(selectedCaseId, "diff")}>Diff</button>
            <button className={`tab-btn ${caseTab === "ground_truth" ? "active" : ""}`} onClick={() => loadCaseDetail(selectedCaseId, "ground_truth")}>Ground truth</button>
            <button className={`tab-btn ${caseTab === "validation" ? "active" : ""}`} onClick={() => loadCaseDetail(selectedCaseId, "validation")}>Validation</button>
            <button className={`tab-btn ${caseTab === "scanners" ? "active" : ""}`} onClick={() => loadCaseDetail(selectedCaseId, "scanners")}>Scanners</button>
            <button className={`tab-btn ${caseTab === "evaluation" ? "active" : ""}`} onClick={() => loadCaseDetail(selectedCaseId, "evaluation")}>How it was evaluated</button>
          </nav>

          {loadingDetail && <div>Loading {caseTab}...</div>}

          {!loadingDetail && caseDetail?.tab === "diff" && (
            <div>
              <div className="grid-2">
                <UnifiedDiffViewer
                  title="Hardened → Mutant Diff (Seeded Weakness)"
                  diffText={caseDetail.diff_hardened_to_mutant || "(no diff)"}
                  kind="mutant"
                  downloadName={`case_${selectedCaseId}_mutant.diff`}
                  testId="part-a-diff-mutant"
                />
                <UnifiedDiffViewer
                  title="Mutant → Safe Twin Diff (Safe Control)"
                  diffText={caseDetail.diff_mutant_to_twin || "(no diff)"}
                  kind="twin"
                  downloadName={`case_${selectedCaseId}_twin.diff`}
                  testId="part-a-diff-twin"
                />
              </div>
              <UnifiedDiffViewer
                title="Original → Hardened Diff"
                diffText={caseDetail.diff_original_to_hardened || "(identical)"}
                kind="neutral"
                downloadName={`case_${selectedCaseId}_hardened.diff`}
                testId="part-a-diff-hardened"
              />
            </div>
          )}

          {!loadingDetail && caseDetail?.tab === "ground_truth" && (
            <div className="ground-truth-card" data-testid="ground-truth-section">
              <span className="ground-truth-badge">Verified Ground-Truth Record</span>
              <div className="table-wrap">
                <table>
                  <tbody>
                    <tr><th>Case ID</th><td>{caseDetail.case_id}</td></tr>
                    <tr><th>Weakness Class / Operator</th><td>{caseDetail.weakness_class} / {caseDetail.operator_id}</td></tr>
                    <tr><th>Expected File &amp; Lines</th><td><code className="text-wrap-safe">{caseDetail.expected_file}</code> (L{caseDetail.line_start}..L{caseDetail.line_end})</td></tr>
                    <tr><th>Target Path / Region</th><td><code className="text-wrap-safe">{caseDetail.target_path}</code> / <code className="text-wrap-safe">{caseDetail.region}</code></td></tr>
                    <tr><th>Original Value</th><td><code className="text-wrap-safe">{caseDetail.original_value}</code></td></tr>
                    <tr><th>Mutated Value</th><td><code className="text-wrap-safe">{caseDetail.mutated_value}</code></td></tr>
                    <tr><th>Explanation</th><td className="text-wrap-safe">{caseDetail.explanation}</td></tr>
                    <tr><th>Review Status</th><td>{caseDetail.review_status}</td></tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {!loadingDetail && caseDetail?.tab === "validation" && (
            <div>
              <p><strong>Valid:</strong> {String(caseDetail.validation?.valid)} | <strong>Step Range:</strong> {JSON.stringify(caseDetail.validation?.step_range ?? null)}</p>
              <table>
                <thead><tr><th>Check</th><th>Passed</th><th>Reason</th></tr></thead>
                <tbody>
                  {(caseDetail.validation?.checks || []).map((ck: any) => (
                    <tr key={ck.name}><td>{ck.name}</td><td>{String(ck.passed)}</td><td>{ck.reason}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {!loadingDetail && caseDetail?.tab === "scanners" && (
            <table>
              <thead><tr><th>Scanner</th><th>Capability</th><th>Mutant Status</th><th>Twin Status</th><th>Match Outcome</th><th>Runtime (ms)</th></tr></thead>
              <tbody>
                {(caseDetail.scanners || []).map((sc: any) => (
                  <tr key={sc.scanner_id}>
                    <td><strong>{sc.scanner_name}</strong> ({sc.scanner_version})</td>
                    <td>{sc.capability_level}</td>
                    <td><code>{sc.mutant_status || "—"}</code></td>
                    <td><code>{sc.twin_status || "—"}</code></td>
                    <td><strong>{sc.outcome}</strong></td>
                    <td>{sc.mutant_runtime_ms ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {!loadingDetail && caseDetail?.tab === "evaluation" && (
            <div>
              <p><strong>Matching Rule (§6.8):</strong> <code>{caseDetail.formulas?.matching_rule_6_8}</code></p>
              <p><strong>Differential Twin Control (§6.9):</strong> <code>{caseDetail.formulas?.differential_twin_control_6_9}</code></p>
              <p><strong>Case Inputs:</strong> class=<code>{caseDetail.case_inputs?.weakness_class}</code>, file=<code>{caseDetail.case_inputs?.expected_file}</code>, lines=<code>L{caseDetail.case_inputs?.line_start}..L{caseDetail.case_inputs?.line_end}</code>, step_range=<code>{JSON.stringify(caseDetail.case_inputs?.step_range)}</code></p>
              <table>
                <thead><tr><th>Scanner</th><th>Evaluable</th><th>Mutant Finding ID</th><th>Hardened Finding ID</th><th>Twin Finding ID</th><th>Outcome</th></tr></thead>
                <tbody>
                  {(caseDetail.scanner_outcomes || []).map((so: any) => (
                    <tr key={so.scanner_id}>
                      <td>{so.scanner_name}</td>
                      <td>{String(so.evaluable)}</td>
                      <td>
                        {so.matched_finding_id ? (
                          <button className="btn" onClick={() => setModalFindingId(so.matched_finding_id)}>#{so.matched_finding_id}</button>
                        ) : "—"}
                      </td>
                      <td>
                        {so.hardened_matching_finding_id ? (
                          <button className="btn" onClick={() => setModalFindingId(so.hardened_matching_finding_id)}>#{so.hardened_matching_finding_id}</button>
                        ) : "—"}
                      </td>
                      <td>
                        {so.twin_matching_finding_id ? (
                          <button className="btn" onClick={() => setModalFindingId(so.twin_matching_finding_id)}>#{so.twin_matching_finding_id}</button>
                        ) : "—"}
                      </td>
                      <td><strong>{so.outcome}</strong></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Recall & Twin Control Table */}
      <div className="card">
        <h3>Per-Scanner &amp; Per-Class Recall (Evaluable Contexts, Tolerance: {tolerance})</h3>
        {loadingMetrics && <div>Loading recall metrics...</div>}
        {!loadingMetrics && (
          <table>
            <thead><tr><th>Scanner</th><th>Class</th><th>TP / Denominator</th><th>Recall</th><th>Wilson 95% CI</th><th>Cluster Bootstrap 95% CI</th><th>Excluded (Unsupported)</th></tr></thead>
            <tbody>
              {recallRows.map((r: any) => (
                <tr key={`${r.scanner_name}-${r.weakness_class}`}>
                  <td><strong>{r.scanner_name}</strong></td>
                  <td>{r.weakness_class}</td>
                  <td>{r.tp} / {r.denominator}</td>
                  <td>{r.recall !== null ? `${(r.recall * 100).toFixed(1)}%` : r.display}</td>
                  <td>[{r.wilson_95?.lower !== null ? (r.wilson_95.lower * 100).toFixed(1) : "—"}%, {r.wilson_95?.upper !== null ? (r.wilson_95.upper * 100).toFixed(1) : "—"}%]</td>
                  <td>[{r.cluster_bootstrap_95?.lower !== null ? (r.cluster_bootstrap_95.lower * 100).toFixed(1) : "—"}%, {r.cluster_bootstrap_95?.upper !== null ? (r.cluster_bootstrap_95.upper * 100).toFixed(1) : "—"}%]</td>
                  <td>{r.excluded_unsupported}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <FindingModal findingId={modalFindingId} onClose={() => setModalFindingId(null)} />
    </div>
  );
}
