import { useEffect, useState } from "react";
import { useOptionalAIAssistant } from "../context/AIAssistantContext";
import type { Tolerance } from "../types/assistant";
import AIExplanationPanel from "./AIExplanationPanel";
import FindingModal from "./FindingModal";
import { UnifiedDiffViewer } from "./YamlCompareViewer";

type CaseTab = "diff" | "ground_truth" | "validation" | "scanners" | "evaluation";

interface BenchmarkPartATabProps {
  initialCaseId?: number | null;
}

const PAGE_SIZE_OPTIONS = [10, 25, 50, 100] as const;

export default function BenchmarkPartATab({ initialCaseId = null }: BenchmarkPartATabProps) {
  const [tolerance, setTolerance] = useState<string>("overlap");
  const [metrics, setMetrics] = useState<any>(null);
  const [guideSummary, setGuideSummary] = useState<any>(null);
  const [loadingMetrics, setLoadingMetrics] = useState(false);

  // Server-side paginated benchmark workflows
  const [wfPage, setWfPage] = useState(1);
  const [wfPageSize, setWfPageSize] = useState<number>(10);
  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [archetypeFilter, setArchetypeFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [workflowsData, setWorkflowsData] = useState<any>(null);
  const [loadingWfs, setLoadingWfs] = useState(false);

  // Selected workflow -> ground-truth cases
  const [selectedWfId, setSelectedWfId] = useState<number | null>(null);
  const [wfCasesData, setWfCasesData] = useState<any>(null);
  const [loadingCases, setLoadingCases] = useState(false);

  // Selected case -> on-demand inspection tabs
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(initialCaseId);
  const [caseTab, setCaseTab] = useState<CaseTab>("diff");
  const [caseDetail, setCaseDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [modalFindingId, setModalFindingId] = useState<number | null>(null);
  const [selectedOutcomeScannerId, setSelectedOutcomeScannerId] = useState<number | null>(null);
  const assistant = useOptionalAIAssistant();
  const updateCtx = assistant?.updateDashboardContext;

  useEffect(() => {
    setSelectedOutcomeScannerId(null);
  }, [selectedCaseId, tolerance]);

  useEffect(() => {
    if (!updateCtx) return;
    const validTol =
      tolerance === "exact" || tolerance === "lines_2" || tolerance === "overlap"
        ? (tolerance as Tolerance)
        : undefined;
    updateCtx({
      experimentId:
        typeof metrics?.experiment_id === "number" ? metrics.experiment_id : undefined,
      workflowId: selectedWfId ?? undefined,
      caseId: selectedCaseId ?? undefined,
      scannerId: selectedOutcomeScannerId ?? undefined,
      tolerance: validTol,
      activeTab: selectedCaseId !== null ? caseTab : undefined,
      activeFilters: {
        search: search || undefined,
        weaknessClass: classFilter || undefined,
        archetype: archetypeFilter || undefined,
        source: sourceFilter || undefined,
      },
    });
  }, [
    updateCtx,
    metrics?.experiment_id,
    selectedWfId,
    selectedCaseId,
    selectedOutcomeScannerId,
    tolerance,
    caseTab,
    search,
    classFilter,
    archetypeFilter,
    sourceFilter,
  ]);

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
      setErrorMsg(e?.message || "Failed to load benchmark metrics");
    } finally {
      setLoadingMetrics(false);
    }
  }

  async function loadWorkflows(targetPage = wfPage, targetPageSize = wfPageSize) {
    setLoadingWfs(true);
    setErrorMsg(null);
    try {
      const params = new URLSearchParams({
        page: String(targetPage),
        page_size: String(targetPageSize),
      });
      if (search.trim()) params.set("search", search.trim());
      if (classFilter) params.set("class", classFilter);
      if (archetypeFilter.trim()) params.set("archetype", archetypeFilter.trim());
      if (sourceFilter) params.set("source", sourceFilter);
      const res = await fetch(`/api/v1/part-a/workflows?${params.toString()}`);
      if (!res.ok) throw new Error(`Workflows HTTP ${res.status}`);
      setWorkflowsData(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load benchmark workflows");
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
      const res = await fetch(
        `/api/v1/part-a/cases/${caseId}/detail?tab=${tab}&tolerance=${encodeURIComponent(tol)}`
      );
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
    if (selectedCaseId !== null) {
      loadCaseDetail(selectedCaseId, caseTab, tolerance);
    }
  }, [tolerance]);

  useEffect(() => {
    loadWorkflows(wfPage, wfPageSize);
  }, [wfPage, wfPageSize]);

  useEffect(() => {
    if (initialCaseId) {
      loadCaseDetail(initialCaseId, "diff", tolerance);
    }
  }, [initialCaseId]);

  const execInfo = metrics?.execution || {};
  const recallRows = (metrics?.recall || []).filter((r: any) => r.evaluable);

  const totalWorkflows = Number(workflowsData?.total ?? 0);
  const currentPage = Number(workflowsData?.page ?? wfPage);
  const currentPageSize = Number(workflowsData?.page_size ?? wfPageSize);
  const totalPages = Math.max(1, Math.ceil(totalWorkflows / Math.max(1, currentPageSize)));
  const rangeStart = totalWorkflows === 0 ? 0 : (currentPage - 1) * currentPageSize + 1;
  const rangeEnd = totalWorkflows === 0 ? 0 : Math.min(currentPage * currentPageSize, totalWorkflows);

  const pageNumbers: number[] = [];
  for (let p = 1; p <= totalPages; p += 1) {
    pageNumbers.push(p);
  }

  function handleApplyFilters() {
    if (wfPage !== 1) {
      setWfPage(1);
    } else {
      loadWorkflows(1, wfPageSize);
    }
  }

  function handlePageSizeChange(nextSize: number) {
    setWfPageSize(nextSize);
    setWfPage(1);
  }

  return (
    <div className="bm-root">
      {/* Header & Global Benchmark Controls */}
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Controlled Benchmark Evaluation</h2>
          <p className="bm-subtitle">
            Ground-truth mutation workflows, differential scanner outcomes, and confidence intervals
          </p>
        </div>
        <div className="bm-toolbar">
          <label htmlFor="tol-select" style={{ fontSize: "0.84rem", fontWeight: 600 }}>
            Tolerance:
          </label>
          <select
            id="tol-select"
            className="bm-select"
            value={tolerance}
            onChange={(e) => setTolerance(e.target.value)}
          >
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2 (±2)</option>
            <option value="lines_5">lines_5 (±5)</option>
            <option value="whole_step">whole_step</option>
          </select>
          <a
            className="btn"
            href={`/api/v1/part-a/exports/json?tolerance=${encodeURIComponent(tolerance)}`}
            download
          >
            Export JSON
          </a>
          <a
            className="btn"
            href={`/api/v1/part-a/exports/csv?tolerance=${encodeURIComponent(tolerance)}`}
            download
          >
            Export CSV
          </a>
          <a
            className="btn"
            href="/api/v1/part-a/reproducibility-manifest"
            download="benchmark_reproducibility_manifest.json"
          >
            Reproducibility Manifest
          </a>
        </div>
      </div>

      {errorMsg && (
        <div className="error-box" role="alert">
          {errorMsg}
        </div>
      )}

      {/* KPI Summary Cards */}
      <div className="bm-kpi-grid">
        <div className="bm-kpi-card">
          <div className="bm-kpi-label">Experiment ID</div>
          <div className="bm-kpi-val" data-testid="part-a-exp-id">
            {metrics?.experiment_id ?? "—"}
          </div>
        </div>
        <div className="bm-kpi-card">
          <div className="bm-kpi-label">Baseline Workflows</div>
          <div className="bm-kpi-val">{guideSummary?.workflow_count ?? "—"}</div>
        </div>
        <div className="bm-kpi-card">
          <div className="bm-kpi-label">Accepted Cases</div>
          <div className="bm-kpi-val" data-testid="part-a-cases">
            {guideSummary?.accepted_case_count ?? "—"}
          </div>
        </div>
        <div className="bm-kpi-card">
          <div className="bm-kpi-label">Canonical Executions</div>
          <div className="bm-kpi-val">
            {execInfo.total_executions ?? execInfo.completed ?? execInfo.attempted ?? "—"}
          </div>
        </div>
        <div className="bm-kpi-card">
          <div className="bm-kpi-label">Matching Tolerance</div>
          <div className="bm-kpi-val" style={{ fontSize: "1.15rem" }}>
            {tolerance}
          </div>
        </div>
      </div>

      {/* Controlled Benchmark Workflows Table (Server-Side Paginated) */}
      <section className="bm-card" data-testid="part-a-level-1">
        <div className="bm-card-head">
          <div>
            <h3>Controlled Benchmark Workflows</h3>
            <p className="bm-card-desc">
              Explore benchmark workflows and their associated ground-truth evaluation cases.
            </p>
          </div>
        </div>

        <div className="bm-filters">
          <input
            className="bm-input"
            placeholder="Search repo or path..."
            aria-label="Search repository or workflow path"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleApplyFilters();
            }}
          />
          <select
            className="bm-select"
            aria-label="Filter by weakness class"
            value={classFilter}
            onChange={(e) => setClassFilter(e.target.value)}
          >
            <option value="">All Classes</option>
            <option value="injection">injection</option>
            <option value="excessive_permissions">excessive_permissions</option>
            <option value="unpinned_dependencies">unpinned_dependencies</option>
            <option value="privileged_triggers">privileged_triggers</option>
            <option value="secrets_exposure">secrets_exposure</option>
          </select>
          <input
            className="bm-input"
            placeholder="Archetype..."
            aria-label="Filter by workflow archetype"
            value={archetypeFilter}
            onChange={(e) => setArchetypeFilter(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleApplyFilters();
            }}
          />
          <select
            className="bm-select"
            aria-label="Filter by workflow source"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
          >
            <option value="">All Sources</option>
            <option value="real">Real (Permissive)</option>
            <option value="synthetic">Synthetic</option>
          </select>
          <button type="button" className="btn btn-primary" onClick={handleApplyFilters}>
            Apply Filters
          </button>
        </div>

        {loadingWfs && <div style={{ padding: "16px 0" }}>Loading benchmark workflows...</div>}
        {!loadingWfs && workflowsData?.items?.length === 0 && (
          <div className="empty-box">No benchmark workflows match the selected filters.</div>
        )}
        {!loadingWfs && workflowsData?.items?.length > 0 && (
          <>
            <div className="bm-table-wrap">
              <table className="bm-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Repository</th>
                    <th>Path</th>
                    <th>Source</th>
                    <th>Archetype</th>
                    <th>Classes</th>
                    <th className="bm-cell-num">Cases</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {workflowsData.items.map((w: any) => (
                    <tr
                      key={w.id}
                      className={selectedWfId === w.id ? "bm-row-selected" : undefined}
                    >
                      <td className="mono">#{w.id}</td>
                      <td>
                        <span className="bm-cell-trunc" title={w.source_repo}>
                          {w.source_repo}
                        </span>
                      </td>
                      <td>
                        <span className="bm-cell-trunc mono" title={w.path}>
                          {w.path}
                        </span>
                      </td>
                      <td>
                        <span className="bm-pill bm-pill-muted">{w.source_kind}</span>
                      </td>
                      <td>{w.archetype || "—"}</td>
                      <td>{(w.classes || []).join(", ") || "—"}</td>
                      <td className="bm-cell-num">
                        <strong>{w.case_count}</strong>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => selectWorkflow(w.id)}
                        >
                          {selectedWfId === w.id ? "Selected" : "Select"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* 3-Zone Enterprise Pagination Footer */}
            <div className="bm-pagination" data-testid="bm-pagination">
              <div className="bm-page-range" data-testid="bm-page-range">
                <strong>
                  {rangeStart}–{rangeEnd}
                </strong>{" "}
                of <strong>{totalWorkflows}</strong>
              </div>

              <div className="bm-page-controls" role="navigation" aria-label="Workflow pagination">
                <button
                  type="button"
                  className="bm-page-btn"
                  data-testid="bm-page-prev"
                  aria-label="Previous page"
                  disabled={currentPage <= 1}
                  onClick={() => setWfPage((p) => Math.max(1, p - 1))}
                >
                  ‹
                </button>
                {pageNumbers.map((p) => (
                  <button
                    key={p}
                    type="button"
                    className={`bm-page-btn ${p === currentPage ? "active" : ""}`}
                    data-testid={`bm-page-num-${p}`}
                    aria-current={p === currentPage ? "page" : undefined}
                    onClick={() => setWfPage(p)}
                  >
                    {p}
                  </button>
                ))}
                <button
                  type="button"
                  className="bm-page-btn"
                  data-testid="bm-page-next"
                  aria-label="Next page"
                  disabled={currentPage >= totalPages}
                  onClick={() => setWfPage((p) => Math.min(totalPages, p + 1))}
                >
                  ›
                </button>
              </div>

              <div className="bm-page-size">
                <label htmlFor="bm-page-size-select">Per page:</label>
                <select
                  id="bm-page-size-select"
                  className="bm-select"
                  data-testid="bm-page-size-select"
                  value={wfPageSize}
                  onChange={(e) => handlePageSizeChange(Number(e.target.value))}
                >
                  {PAGE_SIZE_OPTIONS.map((sz) => (
                    <option key={sz} value={sz}>
                      {sz}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </>
        )}
      </section>

      {/* Selected Workflow -> Ground-Truth Cases */}
      {selectedWfId !== null && (
        <section className="bm-card" data-testid="part-a-level-2">
          <div className="bm-card-head">
            <div>
              <h3>
                Ground-Truth Cases for Workflow #{selectedWfId} ({wfCasesData?.workflow?.source_repo || "—"})
              </h3>
              <p className="bm-card-desc">
                Select a mutation case to inspect diffs, ground-truth spans, validation checks, and scanner outcomes.
              </p>
              <AIExplanationPanel
                explanationType="workflow"
                context={{ workflow_id: selectedWfId }}
                contextKey={`wf-a-${selectedWfId}`}
                buttonLabel="Explain Workflow with AI"
                compact
              />
            </div>
          </div>
          {loadingCases && <div>Loading ground-truth cases...</div>}
          {!loadingCases && wfCasesData?.cases && (
            <div className="bm-table-wrap">
              <table className="bm-table">
                <thead>
                  <tr>
                    <th>Case ID</th>
                    <th>Class</th>
                    <th>Operator</th>
                    <th>Status</th>
                    <th>Target Path</th>
                    <th>Lines</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {wfCasesData.cases.map((c: any) => (
                    <tr
                      key={c.case_id}
                      className={selectedCaseId === c.case_id ? "bm-row-selected" : undefined}
                    >
                      <td>
                        <strong>#{c.case_id}</strong>
                      </td>
                      <td>
                        <span className="bm-pill">{c.weakness_class}</span>
                      </td>
                      <td>
                        <span className="bm-pill bm-pill-muted">{c.operator_id}</span>
                      </td>
                      <td>
                        <span className="bm-pill bm-pill-muted">{c.review_status}</span>
                      </td>
                      <td>
                        <code className="text-wrap-safe">{c.target_path}</code>
                      </td>
                      <td className="mono">
                        L{c.line_start}..L{c.line_end}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => loadCaseDetail(c.case_id, "diff", tolerance)}
                        >
                          Inspect Case
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Selected Case -> On-Demand Inspection Tabs */}
      {selectedCaseId !== null && (
        <section className="bm-card" data-testid="part-a-level-3">
          <div className="bm-card-head">
            <div>
              <h3>Case #{selectedCaseId} Inspection</h3>
              <p className="bm-card-desc">
                Hardened, mutant, and safe-twin diffs alongside ground-truth records and scanner match outcomes.
              </p>
              <AIExplanationPanel
                explanationType="mutation"
                context={{ case_id: selectedCaseId }}
                contextKey={`mut-${selectedCaseId}`}
                buttonLabel="Explain Mutation Case with AI"
                compact
              />
            </div>
          </div>

          <nav className="nav-tabs" aria-label="Case detail tabs">
            <button
              type="button"
              className={`tab-btn ${caseTab === "diff" ? "active" : ""}`}
              onClick={() => loadCaseDetail(selectedCaseId, "diff")}
            >
              Diff
            </button>
            <button
              type="button"
              className={`tab-btn ${caseTab === "ground_truth" ? "active" : ""}`}
              onClick={() => loadCaseDetail(selectedCaseId, "ground_truth")}
            >
              Ground truth
            </button>
            <button
              type="button"
              className={`tab-btn ${caseTab === "validation" ? "active" : ""}`}
              onClick={() => loadCaseDetail(selectedCaseId, "validation")}
            >
              Validation
            </button>
            <button
              type="button"
              className={`tab-btn ${caseTab === "scanners" ? "active" : ""}`}
              onClick={() => loadCaseDetail(selectedCaseId, "scanners")}
            >
              Scanners
            </button>
            <button
              type="button"
              className={`tab-btn ${caseTab === "evaluation" ? "active" : ""}`}
              onClick={() => loadCaseDetail(selectedCaseId, "evaluation")}
            >
              How it was evaluated
            </button>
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
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <tbody>
                    <tr>
                      <th>Case ID</th>
                      <td>{caseDetail.case_id}</td>
                    </tr>
                    <tr>
                      <th>Weakness Class / Operator</th>
                      <td>
                        {caseDetail.weakness_class} / {caseDetail.operator_id}
                      </td>
                    </tr>
                    <tr>
                      <th>Expected File &amp; Lines</th>
                      <td>
                        <code className="text-wrap-safe">{caseDetail.expected_file}</code> (L
                        {caseDetail.line_start}..L{caseDetail.line_end})
                      </td>
                    </tr>
                    <tr>
                      <th>Target Path / Region</th>
                      <td>
                        <code className="text-wrap-safe">{caseDetail.target_path}</code> /{" "}
                        <code className="text-wrap-safe">{caseDetail.region}</code>
                      </td>
                    </tr>
                    <tr>
                      <th>Original Value</th>
                      <td>
                        <code className="text-wrap-safe">{caseDetail.original_value}</code>
                      </td>
                    </tr>
                    <tr>
                      <th>Mutated Value</th>
                      <td>
                        <code className="text-wrap-safe">{caseDetail.mutated_value}</code>
                      </td>
                    </tr>
                    <tr>
                      <th>Explanation</th>
                      <td className="text-wrap-safe">{caseDetail.explanation}</td>
                    </tr>
                    <tr>
                      <th>Review Status</th>
                      <td>{caseDetail.review_status}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {!loadingDetail && caseDetail?.tab === "validation" && (
            <div>
              <p>
                <strong>Valid:</strong> {String(caseDetail.validation?.valid)} |{" "}
                <strong>Step Range:</strong> {JSON.stringify(caseDetail.validation?.step_range ?? null)}
              </p>
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Check</th>
                      <th>Passed</th>
                      <th>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(caseDetail.validation?.checks || []).map((ck: any) => (
                      <tr key={ck.name}>
                        <td>{ck.name}</td>
                        <td>{String(ck.passed)}</td>
                        <td>{ck.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {!loadingDetail && caseDetail?.tab === "scanners" && (
            <div className="bm-table-wrap">
              <table className="bm-table">
                <thead>
                  <tr>
                    <th>Scanner</th>
                    <th>Capability</th>
                    <th>Mutant Status</th>
                    <th>Twin Status</th>
                    <th>Match Outcome</th>
                    <th className="bm-cell-num">Runtime (ms)</th>
                  </tr>
                </thead>
                <tbody>
                  {(caseDetail.scanners || []).map((sc: any) => (
                    <tr key={sc.scanner_id}>
                      <td>
                        <strong>{sc.scanner_name}</strong> ({sc.scanner_version})
                      </td>
                      <td>{sc.capability_level}</td>
                      <td>
                        <code>{sc.mutant_status || "—"}</code>
                      </td>
                      <td>
                        <code>{sc.twin_status || "—"}</code>
                      </td>
                      <td>
                        <strong>{sc.outcome}</strong>
                      </td>
                      <td className="bm-cell-num">{sc.mutant_runtime_ms ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {!loadingDetail && caseDetail?.tab === "evaluation" && (
            <div>
              <p>
                <strong>Matching Rule:</strong> <code>{caseDetail.formulas?.matching_rule_6_8}</code>
              </p>
              <p>
                <strong>Differential Twin Control:</strong>{" "}
                <code>{caseDetail.formulas?.differential_twin_control_6_9}</code>
              </p>
              <p>
                <strong>Case Inputs:</strong> class=<code>{caseDetail.case_inputs?.weakness_class}</code>, file=
                <code>{caseDetail.case_inputs?.expected_file}</code>, lines=
                <code>
                  L{caseDetail.case_inputs?.line_start}..L{caseDetail.case_inputs?.line_end}
                </code>
                , step_range=<code>{JSON.stringify(caseDetail.case_inputs?.step_range)}</code>
              </p>
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Scanner</th>
                      <th>Evaluable</th>
                      <th>Mutant Finding ID</th>
                      <th>Hardened Finding ID</th>
                      <th>Twin Finding ID</th>
                      <th>Outcome</th>
                      <th>Explain</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(caseDetail.scanner_outcomes || []).map((so: any) => (
                      <tr key={so.scanner_id}>
                        <td>{so.scanner_name}</td>
                        <td>{String(so.evaluable)}</td>
                        <td>
                          {so.matched_finding_id ? (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setModalFindingId(so.matched_finding_id)}
                            >
                              #{so.matched_finding_id}
                            </button>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>
                          {so.hardened_matching_finding_id ? (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setModalFindingId(so.hardened_matching_finding_id)}
                            >
                              #{so.hardened_matching_finding_id}
                            </button>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>
                          {so.twin_matching_finding_id ? (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setModalFindingId(so.twin_matching_finding_id)}
                            >
                              #{so.twin_matching_finding_id}
                            </button>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>
                          <strong>{so.outcome}</strong>
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-sm"
                            data-testid={`explain-outcome-btn-${so.scanner_id}`}
                            onClick={() => setSelectedOutcomeScannerId(so.scanner_id)}
                          >
                            Explain Outcome
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {selectedOutcomeScannerId !== null && (
                <AIExplanationPanel
                  explanationType="detection_miss"
                  context={{
                    case_id: selectedCaseId,
                    scanner_id: selectedOutcomeScannerId,
                    tolerance,
                  }}
                  contextKey={`dm-${selectedCaseId}-${selectedOutcomeScannerId}-${tolerance}`}
                  buttonLabel={`Explain Scanner #${selectedOutcomeScannerId} Outcome with AI`}
                  compact
                />
              )}
            </div>
          )}
        </section>
      )}

      {/* Per-Scanner & Per-Class Differential Detection Rate */}
      <section className="bm-card">
        <div className="bm-card-head">
          <div>
            <h3>Per-Scanner &amp; Per-Class Differential Detection Rate (Tolerance: {tolerance})</h3>
            <p className="bm-card-desc">
              Evaluable contexts only; unsupported vulnerability classes are excluded from each scanner&apos;s denominator.
            </p>
            {!loadingMetrics && metrics !== null && (
              <AIExplanationPanel
                explanationType="metrics"
                context={{
                  scope: "part_a",
                  experiment_id: metrics.experiment_id,
                  tolerance,
                }}
                contextKey={`metrics-a-${metrics.experiment_id}-${tolerance}`}
                buttonLabel="Explain Part A Metrics with AI"
                compact
              />
            )}
          </div>
        </div>
        {loadingMetrics && <div>Loading benchmark metrics...</div>}
        {!loadingMetrics && (
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Scanner</th>
                  <th>Class</th>
                  <th className="bm-cell-num">TP / Denominator</th>
                  <th className="bm-cell-num">Rate</th>
                  <th>Wilson 95% CI</th>
                  <th>Cluster Bootstrap 95% CI</th>
                  <th className="bm-cell-num">Excluded (Unsupported)</th>
                </tr>
              </thead>
              <tbody>
                {recallRows.map((r: any) => (
                  <tr key={`${r.scanner_name}-${r.weakness_class}`}>
                    <td>
                      <strong>{r.scanner_name}</strong>
                    </td>
                    <td>{r.weakness_class}</td>
                    <td className="bm-cell-num">
                      {r.tp} / {r.denominator}
                    </td>
                    <td className="bm-cell-num">
                      <strong>{r.recall !== null ? `${(r.recall * 100).toFixed(1)}%` : r.display}</strong>
                    </td>
                    <td className="mono">
                      [{r.wilson_95?.lower !== null ? (r.wilson_95.lower * 100).toFixed(1) : "—"}%,{" "}
                      {r.wilson_95?.upper !== null ? (r.wilson_95.upper * 100).toFixed(1) : "—"}%]
                    </td>
                    <td className="mono">
                      [
                      {r.cluster_bootstrap_95?.lower !== null
                        ? (r.cluster_bootstrap_95.lower * 100).toFixed(1)
                        : "—"}
                      %,{" "}
                      {r.cluster_bootstrap_95?.upper !== null
                        ? (r.cluster_bootstrap_95.upper * 100).toFixed(1)
                        : "—"}
                      %]
                    </td>
                    <td className="bm-cell-num">{r.excluded_unsupported}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <FindingModal findingId={modalFindingId} onClose={() => setModalFindingId(null)} />
    </div>
  );
}
