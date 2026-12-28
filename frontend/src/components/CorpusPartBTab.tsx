import { useEffect, useState } from "react";
import { useOptionalAIAssistant } from "../context/AIAssistantContext";
import AIExplanationPanel from "./AIExplanationPanel";
import { YamlSourceViewer } from "./YamlCompareViewer";

type SubTab = "overview" | "explorer" | "detail" | "comparison" | "sampling";

const MANDATORY_CAPTION = "Native scanner findings. No ground truth. Not a measure of accuracy.";
const PAGE_SIZE_OPTIONS = [10, 15, 25, 50] as const;

function buildPageWindow(current: number, totalPages: number): number[] {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, i) => i + 1);
  }
  const pages = new Set<number>([1, totalPages, current - 1, current, current + 1]);
  return Array.from(pages)
    .filter((p) => p >= 1 && p <= totalPages)
    .sort((a, b) => a - b);
}

export default function CorpusPartBTab() {
  const [subTab, setSubTab] = useState<SubTab>("overview");
  const [overview, setOverview] = useState<any>(null);
  const [loadingOverview, setLoadingOverview] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Explorer state (server-side paginated)
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(15);
  const [search, setSearch] = useState("");
  const [orgFilter, setOrgFilter] = useState("");
  const [triggerFilter, setTriggerFilter] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [licenceFilter, setLicenceFilter] = useState("");
  const [dedupFilter, setDedupFilter] = useState("");
  const [explorerData, setExplorerData] = useState<any>(null);
  const [loadingExplorer, setLoadingExplorer] = useState(false);

  // Detail state
  const [selectedWfId, setSelectedWfId] = useState<number | null>(null);
  const [wfDetail, setWfDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailScannerFilter, setDetailScannerFilter] = useState("");

  // Finding-label sample state
  const [sampleQueue, setSampleQueue] = useState<any>(null);
  const [sampleSummary, setSampleSummary] = useState<any>(null);
  const [loadingSample, setLoadingSample] = useState(false);
  const [sampleReviewer, setSampleReviewer] = useState<"R1" | "R2" | "R3">("R1");
  const [samplePage, setSamplePage] = useState(1);
  const [faReason, setFaReason] = useState("not_exploitable_in_context");
  const [submittingFindingId, setSubmittingFindingId] = useState<number | null>(null);
  const [labelFeedback, setLabelFeedback] = useState<string | null>(null);
  const assistant = useOptionalAIAssistant();
  const updateCtx = assistant?.updateDashboardContext;

  useEffect(() => {
    if (!updateCtx) return;
    updateCtx({
      experimentId:
        typeof overview?.experiment_id === "number" ? overview.experiment_id : undefined,
      workflowId: selectedWfId ?? undefined,
      activeTab: subTab,
      activeFilters: {
        search: search || undefined,
        org: orgFilter || undefined,
        trigger: triggerFilter || undefined,
        weaknessClass: classFilter || undefined,
        licence: licenceFilter || undefined,
        dedup: dedupFilter || undefined,
      },
    });
  }, [
    updateCtx,
    overview?.experiment_id,
    selectedWfId,
    subTab,
    search,
    orgFilter,
    triggerFilter,
    classFilter,
    licenceFilter,
    dedupFilter,
  ]);

  async function loadOverview() {
    setLoadingOverview(true);
    setErrorMsg(null);
    try {
      const ovRes = await fetch("/api/v1/corpus/overview");
      if (!ovRes.ok) throw new Error(`Overview HTTP ${ovRes.status}`);
      setOverview(await ovRes.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load corpus overview");
    } finally {
      setLoadingOverview(false);
    }
  }

  async function loadExplorer(
    targetPage = page,
    targetSize = pageSize,
    overrides?: {
      search?: string;
      org?: string;
      trigger?: string;
      weaknessClass?: string;
      licence?: string;
      dedupStatus?: string;
    },
  ) {
    setLoadingExplorer(true);
    setErrorMsg(null);
    try {
      const s = overrides?.search !== undefined ? overrides.search : search;
      const o = overrides?.org !== undefined ? overrides.org : orgFilter;
      const t = overrides?.trigger !== undefined ? overrides.trigger : triggerFilter;
      const wc = overrides?.weaknessClass !== undefined ? overrides.weaknessClass : classFilter;
      const lic = overrides?.licence !== undefined ? overrides.licence : licenceFilter;
      const ds = overrides?.dedupStatus !== undefined ? overrides.dedupStatus : dedupFilter;

      const params = new URLSearchParams({
        page: String(targetPage),
        page_size: String(targetSize),
      });
      if (s) params.set("search", s);
      if (o) params.set("org", o);
      if (t) params.set("trigger", t);
      if (wc) params.set("weakness_class", wc);
      if (lic) params.set("licence", lic);
      if (ds) params.set("dedup_status", ds);
      const res = await fetch(`/api/v1/corpus/workflows?${params.toString()}`);
      if (!res.ok) throw new Error(`Explorer HTTP ${res.status}`);
      setExplorerData(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load workflows");
    } finally {
      setLoadingExplorer(false);
    }
  }

  function resetExplorerFilters() {
    setSearch("");
    setOrgFilter("");
    setTriggerFilter("");
    setClassFilter("");
    setLicenceFilter("");
    setDedupFilter("");
    if (page !== 1) {
      setPage(1);
    } else {
      loadExplorer(1, pageSize, {
        search: "",
        org: "",
        trigger: "",
        weaknessClass: "",
        licence: "",
        dedupStatus: "",
      });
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

  async function submitSampleLabel(
    findingId: number,
    label: "true_positive" | "false_alarm" | "unclear",
    sampleId?: string | null,
  ) {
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
    if (subTab === "explorer") loadExplorer(page, pageSize);
    if (subTab === "sampling") loadSampling(samplePage, sampleReviewer);
  }, [subTab, page, pageSize, samplePage, sampleReviewer]);

  const ov = overview?.corpus_overview;
  const scannersObj = overview?.scanners || {};
  const scannerNames = Object.keys(scannersObj).sort();
  const totalNativeFindings = scannerNames.reduce(
    (acc, name) => acc + Number(scannersObj[name]?.finding_count || 0),
    0,
  );
  const maxFindings = Math.max(
    1,
    ...scannerNames.map((name) => Number(scannersObj[name]?.finding_count || 0)),
  );
  const maxP95 = Math.max(
    100,
    ...scannerNames.map((name) => Number(scannersObj[name]?.runtime_ms?.p95 || scannersObj[name]?.runtime_ms?.max || 100)),
  );

  // Explorer pagination math
  const expTotal = Number(explorerData?.total ?? 0);
  const expPage = Number(explorerData?.page ?? page);
  const expSize = Number(explorerData?.page_size ?? pageSize);
  const expTotalPages = Math.max(1, Math.ceil(expTotal / Math.max(1, expSize)));
  const expStart = expTotal === 0 ? 0 : (expPage - 1) * expSize + 1;
  const expEnd = expTotal === 0 ? 0 : Math.min(expPage * expSize, expTotal);
  const expPageNums = buildPageWindow(expPage, expTotalPages);

  // Sampling queue pagination math
  const sampleTotal = Number(sampleQueue?.total ?? 0);
  const sampleLimit = Number(sampleQueue?.limit ?? 20);
  const sampleTotalPages = Math.max(1, Math.ceil(sampleTotal / Math.max(1, sampleLimit)));
  const sampleStart = sampleTotal === 0 ? 0 : (samplePage - 1) * sampleLimit + 1;
  const sampleEnd = sampleTotal === 0 ? 0 : Math.min(samplePage * sampleLimit, sampleTotal);

  return (
    <div className="bm-root" data-testid="corpus-page">
      {/* Header */}
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Real-World Corpus</h2>
          <p className="bm-subtitle">
            Explore real-world GitHub Actions workflows, scanner findings, coverage, and execution characteristics across the collected corpus.
          </p>
        </div>
        <div className="bm-toolbar">
          <a
            className="btn btn-sm"
            href="/api/v1/corpus/exports/json"
            download="corpus_metrics.json"
            data-testid="corpus-export-json"
          >
            Export JSON
          </a>
          <a
            className="btn btn-sm"
            href="/api/v1/corpus/exports/csv"
            download="corpus_summary.csv"
            data-testid="corpus-export-csv"
          >
            Export CSV
          </a>
        </div>
      </div>

      <div className="caption-banner" data-testid="part-b-caption">
        <strong>Evaluation Scope:</strong> {overview?.caption || MANDATORY_CAPTION}
      </div>

      <nav className="nav-tabs" aria-label="Corpus sections">
        <button
          type="button"
          className={`tab-btn ${subTab === "overview" ? "active" : ""}`}
          onClick={() => setSubTab("overview")}
          data-testid="corpus-tab-overview"
        >
          Corpus Overview
        </button>
        <button
          type="button"
          className={`tab-btn ${subTab === "explorer" ? "active" : ""}`}
          onClick={() => setSubTab("explorer")}
          data-testid="corpus-tab-explorer"
        >
          Workflow Explorer
        </button>
        <button
          type="button"
          className={`tab-btn ${subTab === "detail" ? "active" : ""}`}
          onClick={() => setSubTab("detail")}
          disabled={!selectedWfId}
          data-testid="corpus-tab-detail"
        >
          Workflow Detail {selectedWfId ? `(#${selectedWfId})` : ""}
        </button>
        <button
          type="button"
          className={`tab-btn ${subTab === "comparison" ? "active" : ""}`}
          onClick={() => setSubTab("comparison")}
          data-testid="corpus-tab-comparison"
        >
          Agreement &amp; Runtime
        </button>
        <button
          type="button"
          className={`tab-btn ${subTab === "sampling" ? "active" : ""}`}
          onClick={() => setSubTab("sampling")}
          data-testid="corpus-tab-sampling"
        >
          Finding-Label Sample
        </button>
      </nav>

      {errorMsg && (
        <div className="error-box" role="alert">
          {errorMsg}
        </div>
      )}

      {subTab === "overview" && (
        <section className="dq-section" data-testid="corpus-section-overview">
          {loadingOverview && !ov && <div className="bm-card">Loading corpus overview...</div>}
          {ov && (
            <>
              <AIExplanationPanel
                explanationType="metrics"
                context={{
                  scope: "part_b",
                  experiment_id: overview?.experiment_id ?? null,
                }}
                contextKey={`metrics-b-${overview?.experiment_id ?? "latest"}`}
                buttonLabel="Explain Part B Corpus Metrics with AI"
                compact
              />
              <div className="bm-kpi-grid">
                <div className="bm-kpi-card">
                  <div className="bm-kpi-label">Collected Workflows</div>
                  <div className="bm-kpi-val" data-testid="kpi-total">
                    {ov.total_workflows}
                  </div>
                  <div className="dq-kpi-sub">
                    {ov.unique_workflows} unique · {ov.duplicate_workflows} duplicates
                  </div>
                </div>
                <div className="bm-kpi-card">
                  <div className="bm-kpi-label">Eligible Workflows</div>
                  <div className="bm-kpi-val" data-testid="kpi-eligible">
                    {ov.eligible_workflows ?? ov.unique_workflows}
                  </div>
                  <div className="dq-kpi-sub">
                    {ov.excluded_workflows ?? 0} excluded ({ov.invalid_yaml_workflows ?? 0} invalid YAML)
                  </div>
                </div>
                <div className="bm-kpi-card">
                  <div className="bm-kpi-label">Repositories &amp; Orgs</div>
                  <div className="bm-kpi-val" data-testid="kpi-repos">
                    {ov.repository_count ?? "—"}
                  </div>
                  <div className="dq-kpi-sub">
                    Across {ov.organisation_count ?? "—"} organizations
                  </div>
                </div>
                <div className="bm-kpi-card">
                  <div className="bm-kpi-label">Unresolved Local Refs</div>
                  <div className="bm-kpi-val" data-testid="kpi-unresolved">
                    {ov.unresolved_local_refs_workflows ?? 0}
                  </div>
                  <div className="dq-kpi-sub">
                    Incomplete repo context ({ov.unsupported_workflows ?? 0} unsupported flags)
                  </div>
                </div>
                <div className="bm-kpi-card">
                  <div className="bm-kpi-label">Total Native Findings</div>
                  <div className="bm-kpi-val" data-testid="kpi-findings">
                    {totalNativeFindings.toLocaleString()}
                  </div>
                  <div className="dq-kpi-sub">
                    Across {scannerNames.length} scanners (unverified)
                  </div>
                </div>
              </div>

              <div className="bm-card">
                <div className="bm-card-head">
                  <div>
                    <h3>Scanner Execution Reliability &amp; Native Findings</h3>
                    <p className="bm-card-desc">
                      Canonical execution outcomes, finding density per 100 eligible workflows, and runtime percentiles.
                    </p>
                  </div>
                </div>
                {scannerNames.length === 0 ? (
                  <div className="empty-box">No scanner records available.</div>
                ) : (
                  <div className="bm-table-wrap">
                    <table className="bm-table">
                      <thead>
                        <tr>
                          <th>Scanner</th>
                          <th>Version</th>
                          <th className="bm-cell-num">Attempted</th>
                          <th className="bm-cell-num">Completed</th>
                          <th className="bm-cell-num">Failed</th>
                          <th className="bm-cell-num">Timed Out</th>
                          <th className="bm-cell-num">Success Rate</th>
                          <th className="bm-cell-num">Native Findings</th>
                          <th className="bm-cell-num">Density / 100 WFs</th>
                          <th className="bm-cell-num">Median (ms)</th>
                          <th className="bm-cell-num">p95 (ms)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {scannerNames.map((name) => {
                          const s = scannersObj[name];
                          const st = s.status_counts || {};
                          return (
                            <tr key={name}>
                              <td>
                                <strong>{name}</strong>
                              </td>
                              <td>
                                <span className="bm-wf-id">v{s.version}</span>
                              </td>
                              <td className="bm-cell-num">{s.attempted}</td>
                              <td className="bm-cell-num">{s.completed}</td>
                              <td className="bm-cell-num">{st.failed ?? 0}</td>
                              <td className="bm-cell-num">{st.timed_out ?? 0}</td>
                              <td className="bm-cell-num">
                                {s.success_rate !== null
                                  ? `${(s.success_rate * 100).toFixed(1)}% (${s.completed}/${s.attempted})`
                                  : "—"}
                              </td>
                              <td className="bm-cell-num">
                                <strong>{s.finding_count}</strong>
                              </td>
                              <td className="bm-cell-num">{s.finding_density_per_100_workflows ?? "—"}</td>
                              <td className="bm-cell-num">{s.runtime_ms?.median ?? "—"}</td>
                              <td className="bm-cell-num">{s.runtime_ms?.p95 ?? "—"}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {scannerNames.length > 0 && (
                <div className="bm-card" data-testid="corpus-findings-chart">
                  <div className="bm-card-head">
                    <div>
                      <h3>Native Findings &amp; Execution Status by Scanner</h3>
                      <p className="bm-card-desc">
                        Finding counts (not recall or accuracy) alongside terminal execution outcomes across {ov.eligible_workflows ?? ov.unique_workflows} eligible workflows.
                      </p>
                    </div>
                  </div>
                  <div className="sc-chart-rows">
                    {scannerNames.map((name) => {
                      const s = scannersObj[name];
                      const cnt = Number(s.finding_count || 0);
                      const pct = Math.max(0, Math.min(100, (cnt / maxFindings) * 100));
                      const st = s.status_counts || {};
                      const wf = Number(st.completed_with_findings || 0);
                      const zf = Number(st.completed_zero_findings || 0);
                      const err = Number((st.failed || 0) + (st.timed_out || 0));
                      const tot = Math.max(1, wf + zf + err);
                      const tip = `${name}: ${cnt} native findings; ${wf} runs with findings, ${zf} zero findings, ${err} failed/timed out`;
                      return (
                        <div key={name} className="sc-chart-row dq-dist-row" title={tip}>
                          <span className="sc-chart-label">{name}</span>
                          <div className="dq-bar-pair">
                            <div className="dq-bar-track">
                              <div className="dq-bar-fill dq-bar-v2" style={{ width: `${pct}%` }} />
                            </div>
                            <div className="sc-status-track" style={{ height: "10px" }}>
                              {wf > 0 && <div style={{ width: `${(wf / tot) * 100}%`, backgroundColor: "#059669" }} />}
                              {zf > 0 && <div style={{ width: `${(zf / tot) * 100}%`, backgroundColor: "#94a3b8" }} />}
                              {err > 0 && <div style={{ width: `${(err / tot) * 100}%`, backgroundColor: "#dc2626" }} />}
                            </div>
                          </div>
                          <span className="sc-chart-val">
                            {cnt} findings ({wf}/{zf}/{err})
                          </span>
                        </div>
                      );
                    })}
                  </div>
                  <div className="sc-legend">
                    <span className="sc-legend-item">
                      <span className="sc-chip-dot dq-swatch-v2" />
                      Native finding volume
                    </span>
                    <span className="sc-legend-item">
                      <span className="sc-chip-dot" style={{ backgroundColor: "#059669" }} />
                      With findings
                    </span>
                    <span className="sc-legend-item">
                      <span className="sc-chip-dot" style={{ backgroundColor: "#94a3b8" }} />
                      Zero findings
                    </span>
                    <span className="sc-legend-item">
                      <span className="sc-chip-dot" style={{ backgroundColor: "#dc2626" }} />
                      Failed / timed out
                    </span>
                  </div>
                </div>
              )}

              <div className="bm-card" data-testid="corpus-limitations-card">
                <div className="bm-card-head">
                  <div>
                    <h3>Corpus Limitations &amp; Interpretation Context</h3>
                    <p className="bm-card-desc">
                      Methodological boundaries observed across the collected corpus.
                    </p>
                  </div>
                </div>
                <div className="bm-table-wrap">
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>Condition</th>
                        <th className="bm-cell-num">Observed Count</th>
                        <th>Interpretation Guidance</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td>
                          <strong>Unresolved Local References</strong>
                        </td>
                        <td className="bm-cell-num">{ov.unresolved_local_refs_workflows ?? 0} workflows</td>
                        <td>
                          Workflows reference local actions, scripts, or reusable templates outside the standalone YAML file; scanner results may be incomplete.
                        </td>
                      </tr>
                      <tr>
                        <td>
                          <strong>Invalid YAML / Schema Failures</strong>
                        </td>
                        <td className="bm-cell-num">{ov.invalid_yaml_workflows ?? 0} workflows</td>
                        <td>
                          Excluded from scanner execution because the file failed safe YAML or GitHub Actions schema validation.
                        </td>
                      </tr>
                      <tr>
                        <td>
                          <strong>Absence of Exhaustive Ground Truth</strong>
                        </td>
                        <td className="bm-cell-num">{totalNativeFindings.toLocaleString()} native findings</td>
                        <td>
                          Native finding counts reflect scanner output volume and agreement, not recall, precision, or confirmed exploitability.
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </section>
      )}

      {subTab === "explorer" && (
        <section className="bm-card" data-testid="corpus-section-explorer">
          <div className="bm-card-head">
            <div>
              <h3>Workflow Explorer</h3>
              <p className="bm-card-desc">
                Server-side paginated real-world workflows with repository provenance, context status, and native finding counts.
              </p>
            </div>
          </div>

          <div className="bm-filters">
            <input
              className="bm-input"
              aria-label="Search repository or path"
              placeholder="Search repo or path..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <input
              className="bm-input"
              aria-label="Filter by organization"
              placeholder="Org..."
              value={orgFilter}
              onChange={(e) => setOrgFilter(e.target.value)}
            />
            <input
              className="bm-input"
              aria-label="Filter by trigger"
              placeholder="Trigger (e.g. pull_request)"
              value={triggerFilter}
              onChange={(e) => setTriggerFilter(e.target.value)}
            />
            <select
              className="bm-select"
              aria-label="Filter by weakness class"
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
            >
              <option value="">All Weakness Classes</option>
              <option value="injection">injection</option>
              <option value="excessive_permissions">excessive_permissions</option>
              <option value="unpinned_dependencies">unpinned_dependencies</option>
              <option value="privileged_triggers">privileged_triggers</option>
              <option value="secrets_exposure">secrets_exposure</option>
            </select>
            <input
              className="bm-input"
              aria-label="Filter by licence"
              placeholder="Licence (e.g. MIT)"
              value={licenceFilter}
              onChange={(e) => setLicenceFilter(e.target.value)}
            />
            <select
              className="bm-select"
              aria-label="Filter by status"
              value={dedupFilter}
              onChange={(e) => setDedupFilter(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="unique">unique</option>
              <option value="duplicate">duplicate</option>
              <option value="invalid">invalid</option>
            </select>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              data-testid="corpus-apply-filters"
              onClick={() => {
                if (page !== 1) setPage(1);
                else loadExplorer(1, pageSize);
              }}
            >
              Apply Filters
            </button>
            <button
              type="button"
              className="btn btn-sm"
              data-testid="corpus-reset-filters"
              onClick={resetExplorerFilters}
            >
              Reset
            </button>
          </div>

          {loadingExplorer && <div style={{ padding: "12px 0" }}>Loading workflows...</div>}
          {!loadingExplorer && explorerData?.items?.length === 0 && (
            <div className="empty-box">No corpus workflows match the current filters.</div>
          )}
          {!loadingExplorer && explorerData?.items?.length > 0 && (
            <>
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Repository</th>
                      <th>Path</th>
                      <th>Licence</th>
                      <th>Triggers</th>
                      <th className="bm-cell-num">Jobs</th>
                      <th>Status</th>
                      <th>Context</th>
                      <th className="bm-cell-num">Findings</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {explorerData.items.map((w: any) => {
                      const isInvalid = w.valid === false || w.dedup_status === "invalid";
                      const hasUnresolved = Boolean(w.has_unresolved_local_refs);
                      return (
                        <tr
                          key={w.id}
                          className={selectedWfId === w.id ? "bm-row-selected" : undefined}
                        >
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
                            <span className="bm-pill bm-pill-muted">{w.licence || "—"}</span>
                          </td>
                          <td>
                            <span className="bm-cell-trunc" title={(w.triggers || []).join(", ")}>
                              {(w.triggers || []).join(", ") || "—"}
                            </span>
                          </td>
                          <td className="bm-cell-num">{w.job_count}</td>
                          <td>
                            <span className="bm-pill bm-pill-muted">{w.dedup_status}</span>
                          </td>
                          <td data-testid={`wf-context-${w.id}`}>
                            {isInvalid ? (
                              <span className="sc-cap-badge sc-cap-no">
                                Invalid YAML{hasUnresolved ? "; unresolved refs" : ""}
                              </span>
                            ) : hasUnresolved ? (
                              <span className="sc-cap-badge sc-cap-partial">
                                Unresolved local refs
                              </span>
                            ) : (
                              <span className="sc-cap-badge sc-cap-yes">Complete context</span>
                            )}
                          </td>
                          <td className="bm-cell-num">
                            <strong>{w.native_finding_count}</strong>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => openWorkflowDetail(w.id)}
                            >
                              Inspect
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="bm-pagination" data-testid="corpus-pagination">
                <div className="bm-page-range" data-testid="corpus-page-range">
                  <strong>
                    {expStart}–{expEnd}
                  </strong>{" "}
                  of <strong>{expTotal}</strong>
                </div>
                <div className="bm-page-controls" role="navigation" aria-label="Corpus workflow pagination">
                  <button
                    type="button"
                    className="bm-page-btn"
                    data-testid="corpus-prev-btn"
                    aria-label="Previous page"
                    disabled={expPage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    ‹
                  </button>
                  {expPageNums.map((p, idx) => (
                    <span key={p} style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}>
                      {idx > 0 && p - expPageNums[idx - 1] > 1 && <span className="muted">…</span>}
                      <button
                        type="button"
                        className={`bm-page-btn ${p === expPage ? "active" : ""}`}
                        aria-current={p === expPage ? "page" : undefined}
                        onClick={() => setPage(p)}
                      >
                        {p}
                      </button>
                    </span>
                  ))}
                  <button
                    type="button"
                    className="bm-page-btn"
                    data-testid="corpus-next-btn"
                    aria-label="Next page"
                    disabled={expPage >= expTotalPages}
                    onClick={() => setPage((p) => Math.min(expTotalPages, p + 1))}
                  >
                    ›
                  </button>
                </div>
                <div className="bm-page-size">
                  <label htmlFor="corpus-page-size">Per page:</label>
                  <select
                    id="corpus-page-size"
                    className="bm-select"
                    data-testid="corpus-page-size"
                    value={pageSize}
                    onChange={(e) => {
                      setPageSize(Number(e.target.value));
                      setPage(1);
                    }}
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
      )}

      {subTab === "detail" && (
        <section className="dq-section" data-testid="corpus-section-detail">
          {loadingDetail && <div className="bm-card">Loading workflow detail...</div>}
          {!loadingDetail && wfDetail && (
            <>
              <div className="bm-card">
                <div className="bm-card-head">
                  <div>
                    <h3>
                      Workflow <span className="bm-wf-id">#{wfDetail.workflow.id}</span> — {wfDetail.workflow.source_repo}
                    </h3>
                    <p className="bm-card-desc">
                      Path: <code>{wfDetail.workflow.path}</code> · Licence: <strong>{wfDetail.workflow.licence}</strong> · Commit:{" "}
                      <span className="bm-wf-id" title={wfDetail.workflow.commit_sha || "N/A"}>
                        {wfDetail.workflow.commit_sha ? wfDetail.workflow.commit_sha.slice(0, 12) : "N/A"}
                      </span>
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setSubTab("explorer")}
                  >
                    Back to Explorer
                  </button>
                </div>
                <AIExplanationPanel
                  explanationType="workflow"
                  context={{ workflow_id: wfDetail.workflow.id }}
                  contextKey={`wf-b-${wfDetail.workflow.id}`}
                  buttonLabel="Explain Corpus Workflow with AI"
                  compact
                />

                <div className="dq-mini-stats" style={{ marginBottom: "12px" }}>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">File SHA-256</span>
                    <span className="bm-wf-id bm-cell-trunc" title={wfDetail.workflow.file_hash}>
                      {wfDetail.workflow.file_hash}
                    </span>
                  </div>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">Normalised SHA-256</span>
                    <span className="bm-wf-id bm-cell-trunc" title={wfDetail.workflow.normalised_hash}>
                      {wfDetail.workflow.normalised_hash}
                    </span>
                  </div>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">Executions</span>
                    <strong>{(wfDetail.executions || []).length}</strong>
                  </div>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">Native Findings</span>
                    <strong>{(wfDetail.native_findings || []).length}</strong>
                  </div>
                </div>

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
                        <strong>Invalid Workflow (Not Scanned):</strong> Failed YAML/schema validation ({execCount} scanner executions).
                        {invalidReason && <div><strong>Validation reason:</strong> {invalidReason}</div>}
                        {unsupported.length > 0 && <div><strong>Unsupported constructs:</strong> {unsupported.join(", ")}</div>}
                        {localDeps.length > 0 && (
                          <div>
                            <strong>Unresolved local references:</strong>{" "}
                            {localDeps.map((d, idx) => (
                              <span key={d}>
                                {idx > 0 ? ", " : ""}
                                <code>{d}</code>
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  }
                  if (hasUnresolved || unsupported.length > 0) {
                    return (
                      <div className="caption-banner" data-testid="wf-detail-context-warning">
                        <strong>Incomplete Repository Context ({execCount} scanner executions):</strong> Scanner results for workflows with unresolved local dependencies may be affected by missing repository context. Native findings are unverified.
                        {unsupported.length > 0 && <div><strong>Unsupported constructs:</strong> {unsupported.join(", ")}</div>}
                        {localDeps.length > 0 && (
                          <div>
                            <strong>Unresolved local references:</strong>{" "}
                            {localDeps.map((d, idx) => (
                              <span key={d}>
                                {idx > 0 ? ", " : ""}
                                <code>{d}</code>
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  }
                  return (
                    <div className="caption-banner banner-ok" data-testid="wf-detail-context-ok">
                      <strong>Complete Repository Context ({execCount} scanner executions):</strong> No unresolved local references or unsupported constructs recorded.
                    </div>
                  );
                })()}
              </div>

              <div className="bm-card">
                <div className="bm-card-head">
                  <div>
                    <h3>Scanner Executions &amp; Raw Evidence References</h3>
                  </div>
                </div>
                {(wfDetail.executions || []).length === 0 ? (
                  <div className="empty-box">No scanner executions recorded for this workflow.</div>
                ) : (
                  <div className="bm-table-wrap">
                    <table className="bm-table">
                      <thead>
                        <tr>
                          <th>Scanner</th>
                          <th>Version</th>
                          <th>Status</th>
                          <th className="bm-cell-num">Runtime (ms)</th>
                          <th className="bm-cell-num">Exit Code</th>
                          <th>Raw Evidence Hash</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(wfDetail.executions || []).map((ex: any) => (
                          <tr key={ex.execution_id}>
                            <td>
                              <strong>{ex.scanner}</strong>
                            </td>
                            <td>
                              <span className="bm-wf-id">v{ex.scanner_version}</span>
                            </td>
                            <td>
                              <span className="bm-pill bm-pill-muted">{ex.status}</span>
                            </td>
                            <td className="bm-cell-num">{ex.runtime_ms ?? "—"}</td>
                            <td className="bm-cell-num">{ex.exit_code ?? "—"}</td>
                            <td>
                              <span className="bm-wf-id" title={ex.raw_output_hash || "—"}>
                                {ex.raw_output_hash ? `${ex.raw_output_hash.slice(0, 16)}…` : "—"}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="bm-card">
                <div className="bm-card-head">
                  <div>
                    <h3>Native Findings (Unverified)</h3>
                    <p className="bm-card-desc">Raw scanner outputs; not confirmed vulnerabilities.</p>
                  </div>
                  <select
                    className="bm-select"
                    aria-label="Filter workflow findings by scanner"
                    value={detailScannerFilter}
                    onChange={(e) => setDetailScannerFilter(e.target.value)}
                  >
                    <option value="">All Scanners</option>
                    {Array.from(new Set((wfDetail.native_findings || []).map((f: any) => f.scanner))).map((sc: any) => (
                      <option key={sc} value={sc}>
                        {sc}
                      </option>
                    ))}
                  </select>
                </div>
                {wfDetail.native_findings.length === 0 ? (
                  <div className="empty-box">No native findings recorded for this workflow.</div>
                ) : (
                  <div className="bm-table-wrap">
                    <table className="bm-table">
                      <thead>
                        <tr>
                          <th>Scanner</th>
                          <th>Rule</th>
                          <th>Class</th>
                          <th>Lines</th>
                          <th>Severity</th>
                          <th>Message</th>
                          <th>Evidence Ref</th>
                        </tr>
                      </thead>
                      <tbody>
                        {wfDetail.native_findings
                          .filter((f: any) => !detailScannerFilter || f.scanner === detailScannerFilter)
                          .map((f: any) => (
                            <tr key={f.id}>
                              <td>
                                <strong>{f.scanner}</strong> <span className="bm-wf-id">v{f.scanner_version}</span>
                              </td>
                              <td>
                                <code>{f.rule_id}</code>
                              </td>
                              <td>
                                <span className="bm-pill">{f.mapped_class || "unmapped"}</span>
                              </td>
                              <td className="mono">
                                {f.line_start ?? "—"}..{f.line_end ?? "—"}
                              </td>
                              <td>
                                <span className="bm-pill bm-pill-muted">{f.severity}</span>
                              </td>
                              <td>{f.message}</td>
                              <td>
                                <span className="bm-wf-id" title={f.raw_output_hash || "—"}>
                                  {f.raw_output_hash ? `${f.raw_output_hash.slice(0, 12)}…` : "—"}
                                </span>
                              </td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="bm-card">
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
        <section className="dq-section" data-testid="corpus-section-comparison">
          <div className="bm-card">
            <div className="bm-card-head">
              <div>
                <h3>Pairwise Scanner Jaccard Agreement</h3>
                <p className="bm-card-desc">
                  Workflow-level and class-level agreement across corpus scanners (no ranking and no ground truth).
                </p>
              </div>
            </div>
            {(overview?.pairwise_workflow_jaccard || []).length === 0 ? (
              <div className="empty-box">No pairwise comparisons available.</div>
            ) : (
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Scanner A</th>
                      <th>Scanner B</th>
                      <th className="bm-cell-num">Intersection / Union</th>
                      <th className="bm-cell-num">Workflow Jaccard</th>
                      <th className="bm-cell-num">Class Jaccard</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(overview?.pairwise_workflow_jaccard || []).map((row: any, idx: number) => {
                      const cl = (overview?.pairwise_class_jaccard || [])[idx];
                      return (
                        <tr key={`${row.scanner_a}-${row.scanner_b}`}>
                          <td>
                            <strong>{row.scanner_a}</strong>
                          </td>
                          <td>
                            <strong>{row.scanner_b}</strong>
                          </td>
                          <td className="bm-cell-num">
                            {row.intersection} / {row.union}
                          </td>
                          <td className="bm-cell-num mono">
                            {row.jaccard !== null ? row.jaccard.toFixed(4) : "—"}
                          </td>
                          <td className="bm-cell-num mono">
                            {cl?.jaccard !== null && cl?.jaccard !== undefined ? cl.jaccard.toFixed(4) : "—"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="bm-card" data-testid="corpus-runtime-boxplot">
            <div className="bm-card-head">
              <div>
                <h3>Execution Runtime Distribution (ms)</h3>
                <p className="bm-card-desc">
                  Observed corpus container runtimes (minimum, P25, median, P75, P95, and maximum) per scanner.
                </p>
              </div>
            </div>
            {scannerNames.length === 0 ? (
              <div className="empty-box">No runtime statistics available.</div>
            ) : (
              <>
                <div className="sc-chart-rows">
                  {scannerNames.map((name) => {
                    const rt = scannersObj[name]?.runtime_ms || {};
                    const minV = Number(rt.min || 0);
                    const p25V = Number(rt.p25 || 0);
                    const medV = Number(rt.median || 0);
                    const p75V = Number(rt.p75 || 0);
                    const p95V = Number(rt.p95 || 0);
                    const toPct = (v: number) => Math.max(0, Math.min(100, (v / maxP95) * 100));
                    const minP = toPct(minV);
                    const p25P = toPct(p25V);
                    const medP = toPct(medV);
                    const p75P = toPct(p75V);
                    const p95P = toPct(p95V);
                    const tip = `${name} runtime: min ${minV} ms, P25 ${p25V} ms, median ${medV} ms, P75 ${p75V} ms, P95 ${p95V} ms`;
                    return (
                      <div key={name} className="sc-chart-row" title={tip}>
                        <span className="sc-chart-label">{name}</span>
                        <div className="sc-track">
                          {[25, 50, 75].map((pct) => (
                            <span key={pct} className="sc-gridline" style={{ left: `${pct}%` }} />
                          ))}
                          <span
                            className="sc-box-whisker"
                            style={{ left: `${minP}%`, width: `${Math.max(0.5, p95P - minP)}%` }}
                          />
                          <span
                            className="sc-box-iqr"
                            style={{ left: `${p25P}%`, width: `${Math.max(1, p75P - p25P)}%` }}
                          />
                          <span className="sc-box-median" style={{ left: `${medP}%` }} />
                        </div>
                        <span className="sc-chart-val">
                          {medV} ms (P95: {p95V})
                        </span>
                      </div>
                    );
                  })}
                </div>
                <div className="sc-axis-row" aria-hidden="true">
                  <span />
                  <div className="sc-axis-labels">
                    {[0, 0.25, 0.5, 0.75, 1].map((frac) => (
                      <span key={frac} className="sc-axis-tick" style={{ left: `${frac * 100}%` }}>
                        {Math.round(frac * maxP95)} ms
                      </span>
                    ))}
                  </div>
                  <span className="sc-chart-val" style={{ fontSize: "0.74rem" }}>
                    Median (P95)
                  </span>
                </div>
                <div className="sc-legend" style={{ marginBottom: "14px" }}>
                  <span className="sc-legend-item">Whisker: Minimum to P95</span>
                  <span className="sc-legend-item">Box: IQR (P25–P75)</span>
                  <span className="sc-legend-item">Bar: Median</span>
                </div>

                <div className="bm-table-wrap">
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>Scanner</th>
                        <th className="bm-cell-num">Min</th>
                        <th className="bm-cell-num">p25</th>
                        <th className="bm-cell-num">Median</th>
                        <th className="bm-cell-num">p75</th>
                        <th className="bm-cell-num">p95</th>
                        <th className="bm-cell-num">Max</th>
                      </tr>
                    </thead>
                    <tbody>
                      {scannerNames.map((name) => {
                        const rt = scannersObj[name]?.runtime_ms || {};
                        return (
                          <tr key={name}>
                            <td>
                              <strong>{name}</strong>
                            </td>
                            <td className="bm-cell-num">{rt.min ?? "—"}</td>
                            <td className="bm-cell-num">{rt.p25 ?? "—"}</td>
                            <td className="bm-cell-num">
                              <strong>{rt.median ?? "—"}</strong>
                            </td>
                            <td className="bm-cell-num">{rt.p75 ?? "—"}</td>
                            <td className="bm-cell-num">{rt.p95 ?? "—"}</td>
                            <td className="bm-cell-num">{rt.max ?? "—"}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </section>
      )}

      {subTab === "sampling" && (
        <section className="dq-section" data-testid="corpus-section-sampling">
          <div className="bm-card">
            <div className="bm-card-head">
              <div>
                <h3>Finding-Label Sample Summary</h3>
                <p className="bm-card-desc">
                  Sample-based estimate of finding precision (not recall) for blinded human reviewer labeling.
                </p>
              </div>
            </div>

            <div className="bm-filters">
              <label style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "0.84rem" }}>
                <strong>Reviewer:</strong>
                <select
                  className="bm-select"
                  value={sampleReviewer}
                  onChange={(e) => {
                    setSamplePage(1);
                    setSampleReviewer(e.target.value as "R1" | "R2" | "R3");
                  }}
                >
                  <option value="R1">R1</option>
                  <option value="R2">R2</option>
                  <option value="R3">R3 (Adjudicator)</option>
                </select>
              </label>
              <label style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "0.84rem" }}>
                <strong>False-Alarm Reason:</strong>
                <select className="bm-select" value={faReason} onChange={(e) => setFaReason(e.target.value)}>
                  <option value="not_exploitable_in_context">not_exploitable_in_context</option>
                  <option value="informational_or_lint">informational_or_lint</option>
                  <option value="wrong_location">wrong_location</option>
                  <option value="duplicate">duplicate</option>
                  <option value="other">other</option>
                </select>
              </label>
            </div>

            {labelFeedback && <div className="caption-banner banner-ok">{labelFeedback}</div>}
            {loadingSample && <div style={{ padding: "10px 0" }}>Loading sample queue...</div>}
            {!loadingSample && sampleSummary && (
              <>
                <div className="dq-mini-stats" style={{ marginBottom: "12px" }}>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">Sampled Items</span>
                    <strong>{sampleSummary.total_sampled_items}</strong>
                  </div>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">R1 / R2 Completed</span>
                    <strong>
                      {sampleSummary.r1_completed ?? 0} / {sampleSummary.r2_completed ?? 0}
                    </strong>
                  </div>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">Cohen&apos;s Kappa (All)</span>
                    <strong>{sampleSummary.agreement_kappa_all ?? "Pending"}</strong>
                  </div>
                  <div className="dq-mini-stat">
                    <span className="dq-mini-label">Human Labels Present</span>
                    <strong>{sampleSummary.human_labels_present ? "Yes" : "No (0 submitted)"}</strong>
                  </div>
                </div>

                {!sampleSummary.two_reviewer_complete && (
                  <div className="empty-box" style={{ marginBottom: "10px" }}>
                    Agreement &amp; Final Precision Lock: Cohen&apos;s kappa ({sampleSummary.r1_completed ?? 0}/
                    {sampleSummary.total_sampled_items} R1, {sampleSummary.r2_completed ?? 0}/
                    {sampleSummary.total_sampled_items} R2) remains locked until both R1 and R2 complete all sampled items.
                  </div>
                )}

                {!sampleSummary.human_labels_present ? (
                  <div className="empty-box">
                    Precision estimates are withheld until genuine human finding labels are submitted.
                  </div>
                ) : (
                  <div className="bm-table-wrap">
                    <table className="bm-table">
                      <thead>
                        <tr>
                          <th>Scanner</th>
                          <th className="bm-cell-num">Labelled / Sampled</th>
                          <th className="bm-cell-num">TP / FP / Unclear</th>
                          <th className="bm-cell-num">Precision (excl. unclear)</th>
                          <th>Wilson 95% CI</th>
                          <th>Unclear Bounds</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(sampleSummary.by_scanner || {}).map(([scName, b]: [string, any]) => (
                          <tr key={scName}>
                            <td>
                              <strong>{scName}</strong>
                            </td>
                            <td className="bm-cell-num">
                              {b.labelled} / {b.sampled}
                            </td>
                            <td className="bm-cell-num">
                              {b.true_positive} / {b.false_alarm} / {b.unclear}
                            </td>
                            <td className="bm-cell-num">
                              {b.precision_excluding_unclear !== null
                                ? `${(b.precision_excluding_unclear * 100).toFixed(1)}%`
                                : "—"}
                            </td>
                            <td className="mono">
                              {b.precision_wilson_95ci?.[0] !== null
                                ? `[${(b.precision_wilson_95ci[0] * 100).toFixed(1)}%, ${(b.precision_wilson_95ci[1] * 100).toFixed(1)}%]`
                                : "—"}
                            </td>
                            <td className="mono">
                              {b.precision_lower_bound_unclear_as_fa !== null
                                ? `[${(b.precision_lower_bound_unclear_as_fa * 100).toFixed(1)}%, ${(b.precision_upper_bound_unclear_as_tp * 100).toFixed(1)}%]`
                                : "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </div>

          <div className="bm-card">
            <div className="bm-card-head">
              <div>
                <h3>Blinded Sample Queue ({sampleReviewer})</h3>
                <p className="bm-card-desc">
                  Inspect context excerpts and record reviewer assessments.
                </p>
              </div>
            </div>
            {!loadingSample && (sampleQueue?.items || []).length === 0 ? (
              <div className="empty-box">No finding-label sample generated yet.</div>
            ) : (
              <>
                <div className="bm-table-wrap">
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th className="bm-cell-num">Rank</th>
                        <th>Finding ID</th>
                        <th>Class</th>
                        <th>Rule</th>
                        <th className="bm-cell-num">Lines</th>
                        <th>Message &amp; Context</th>
                        <th>{sampleReviewer} Label</th>
                        <th>Submit Label</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(sampleQueue?.items || []).map((it: any) => (
                        <tr key={it.finding_id}>
                          <td className="bm-cell-num">{it.presentation_rank}</td>
                          <td>
                            <span className="bm-wf-id">#{it.finding_id}</span>
                          </td>
                          <td>
                            <span className="bm-pill">{it.weakness_class || "unmapped"}</span>
                          </td>
                          <td>
                            <code>{it.rule_id}</code>
                          </td>
                          <td className="bm-cell-num mono">{it.line_start ?? "—"}</td>
                          <td style={{ minWidth: "260px", maxWidth: "420px", wordBreak: "break-word" }}>
                            <div>{it.message}</div>
                            {it.context_excerpt && (
                              <pre
                                style={{
                                  fontSize: "11px",
                                  margin: "4px 0 0",
                                  whiteSpace: "pre-wrap",
                                  wordBreak: "break-word",
                                  maxHeight: "140px",
                                  overflowY: "auto",
                                }}
                              >
                                {it.context_excerpt}
                              </pre>
                            )}
                          </td>
                          <td>
                            <span className="bm-pill bm-pill-muted">
                              {it.latest_label ? `${it.latest_label.label} (rev ${it.latest_label.revision})` : "unlabelled"}
                            </span>
                          </td>
                          <td>
                            <div style={{ display: "flex", gap: "4px", flexWrap: "wrap" }}>
                              <button
                                type="button"
                                className="btn btn-sm"
                                disabled={submittingFindingId === it.finding_id}
                                onClick={() => submitSampleLabel(it.finding_id, "true_positive", it.sample_id)}
                              >
                                TP
                              </button>
                              <button
                                type="button"
                                className="btn btn-sm"
                                disabled={submittingFindingId === it.finding_id}
                                onClick={() => submitSampleLabel(it.finding_id, "false_alarm", it.sample_id)}
                              >
                                FA
                              </button>
                              <button
                                type="button"
                                className="btn btn-sm"
                                disabled={submittingFindingId === it.finding_id}
                                onClick={() => submitSampleLabel(it.finding_id, "unclear", it.sample_id)}
                              >
                                Unclear
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="bm-pagination">
                  <div className="bm-page-range">
                    <strong>
                      {sampleStart}–{sampleEnd}
                    </strong>{" "}
                    of <strong>{sampleTotal}</strong>
                  </div>
                  <div className="bm-page-controls" role="navigation" aria-label="Sample queue pagination">
                    <button
                      type="button"
                      className="bm-page-btn"
                      aria-label="Previous sample page"
                      disabled={samplePage <= 1}
                      onClick={() => setSamplePage((p) => Math.max(1, p - 1))}
                    >
                      ‹
                    </button>
                    <span className="muted" style={{ padding: "0 6px", fontSize: "0.82rem" }}>
                      Page {samplePage} of {sampleTotalPages}
                    </span>
                    <button
                      type="button"
                      className="bm-page-btn"
                      aria-label="Next sample page"
                      disabled={samplePage >= sampleTotalPages}
                      onClick={() => setSamplePage((p) => Math.min(sampleTotalPages, p + 1))}
                    >
                      ›
                    </button>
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
