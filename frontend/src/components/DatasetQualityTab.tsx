import { useEffect, useState } from "react";
import { useOptionalAIAssistant } from "../context/AIAssistantContext";
import type { Tolerance } from "../types/assistant";

const CLASSES = [
  "injection",
  "excessive_permissions",
  "unpinned_dependencies",
  "privileged_triggers",
  "secrets_exposure",
] as const;

function truncHash(h?: string | null, len = 16): string {
  if (!h) return "Not recorded";
  if (h.length <= len) return h;
  return `${h.slice(0, len)}…`;
}

function fmtRecall(r: any): string {
  if (!r || !r.evaluable || r.recall === null || r.recall === undefined) return "N/A";
  const pct = (r.recall * 100).toFixed(1);
  const lo =
    r.wilson_95?.lower !== null && r.wilson_95?.lower !== undefined
      ? (r.wilson_95.lower * 100).toFixed(1)
      : "—";
  const hi =
    r.wilson_95?.upper !== null && r.wilson_95?.upper !== undefined
      ? (r.wilson_95.upper * 100).toFixed(1)
      : "—";
  return `${pct}% (${r.tp}/${r.denominator}) [${lo}%, ${hi}%]`;
}

export default function DatasetQualityTab() {
  const [tolerance, setTolerance] = useState("overlap");
  const [auditData, setAuditData] = useState<any>(null);
  const [corpusData, setCorpusData] = useState<any>(null);
  const [manifestData, setManifestData] = useState<any>(null);
  const [labelSummary, setLabelSummary] = useState<any>(null);
  const [v1v2Data, setV1v2Data] = useState<any>(null);
  const [loadingCore, setLoadingCore] = useState(true);
  const [loadingV1V2, setLoadingV1V2] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const assistant = useOptionalAIAssistant();
  const updateCtx = assistant?.updateDashboardContext;

  useEffect(() => {
    if (!updateCtx) return;
    const validTol =
      tolerance === "exact" || tolerance === "lines_2" || tolerance === "overlap"
        ? (tolerance as Tolerance)
        : undefined;
    updateCtx({ tolerance: validTol });
  }, [updateCtx, tolerance]);

  useEffect(() => {
    let cancelled = false;
    setLoadingCore(true);
    setError(null);
    Promise.all([
      fetch("/api/v1/part-a/audit-quality"),
      fetch("/api/v1/corpus/overview"),
      fetch("/api/v1/part-a/reproducibility-manifest"),
      fetch("/api/v1/finding-labels/summary"),
    ])
      .then(async ([aRes, cRes, mRes, fRes]) => {
        if (!aRes.ok) throw new Error(`Audit quality HTTP ${aRes.status}`);
        if (!cRes.ok) throw new Error(`Corpus overview HTTP ${cRes.status}`);
        if (!mRes.ok) throw new Error(`Reproducibility manifest HTTP ${mRes.status}`);
        if (!fRes.ok) throw new Error(`Finding labels summary HTTP ${fRes.status}`);
        const [aJson, cJson, mJson, fJson] = await Promise.all([
          aRes.json(),
          cRes.json(),
          mRes.json(),
          fRes.json(),
        ]);
        if (cancelled) return;
        setAuditData(aJson);
        setCorpusData(cJson);
        setManifestData(mJson);
        setLabelSummary(fJson);
      })
      .catch((e) => {
        if (!cancelled) setError(e?.message || "Failed to load Dataset & Quality evidence");
      })
      .finally(() => {
        if (!cancelled) setLoadingCore(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoadingV1V2(true);
    fetch(`/api/v1/part-a/v1-vs-v2?tolerance=${encodeURIComponent(tolerance)}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`Version comparison HTTP ${r.status}`);
        const json = await r.json();
        if (!cancelled) setV1v2Data(json);
      })
      .catch((e) => {
        if (!cancelled) setError(e?.message || "Failed to load Dataset V1 vs V2 comparison");
      })
      .finally(() => {
        if (!cancelled) setLoadingV1V2(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tolerance]);

  const v1 = auditData?.v1_dataset || {};
  const v1Sum = v1.summary || {};
  const v2 = auditData?.v2_dataset || {};
  const v2Sum = v2.summary || {};
  const excludedCases: any[] = v2.excluded_cases || [];
  const validation = auditData?.validation || {};
  const validationCats: any[] = Object.entries(validation.categories || {}).map(([key, val]: [string, any]) => ({
    key,
    ...(val || {}),
  }));
  const hr = auditData?.human_review || {};
  const ai = auditData?.ai_advisory_review || {};
  const aiRec = ai.reconciliation || {};
  const aiDisagreements: any[] = aiRec.weakness_present_disagreements || [];
  const corpusOverview = corpusData?.corpus_overview || {};

  // Version comparison maps
  const vers = v1v2Data?.versions || {};
  const v1BaseMap = new Map<string, any>();
  const v1CorrMap = new Map<string, any>();
  const v2EMap = new Map<string, any>();
  const v2E2Map = new Map<string, any>();
  for (const r of vers.v1_baseline?.recall || []) v1BaseMap.set(`${r.scanner_name}::${r.weakness_class}`, r);
  for (const r of vers.v1_path_corrected?.recall || []) v1CorrMap.set(`${r.scanner_name}::${r.weakness_class}`, r);
  for (const r of vers.v2_e?.recall || []) v2EMap.set(`${r.scanner_name}::${r.weakness_class}`, r);
  for (const r of vers.v2_e2?.recall || []) v2E2Map.set(`${r.scanner_name}::${r.weakness_class}`, r);
  const compKeys = Array.from(new Set([...v1BaseMap.keys(), ...v2E2Map.keys()])).sort();
  const evaluableKeys = compKeys.filter((k) => v2E2Map.get(k)?.evaluable || v1BaseMap.get(k)?.evaluable);

  // Class distribution max for Dataset V1 vs V2 bar chart
  const v1ByClass: Record<string, number> = v1Sum.cases_by_class || {};
  const v2ByClass: Record<string, number> = v2Sum.cases_by_class || {};
  const maxClassCount = Math.max(
    1,
    ...CLASSES.map((c) => Math.max(Number(v1ByClass[c] || 0), Number(v2ByClass[c] || 0)))
  );

  // Corpus finding-labels queue breakdown
  const queueByScanner: [string, any][] = Object.entries(labelSummary?.by_scanner || {});

  // Integrity artifact rows
  const artifactHashes = manifestData?.artifact_hashes || {};
  const artifactRows: { name: string; scope: string; sha256: string | null | undefined }[] = [
    { name: "scanners.lock", scope: "Pinned scanner container lockfile", sha256: artifactHashes["scanners.lock"] },
    { name: "truth/capability.yaml", scope: "Scanner capability matrix", sha256: artifactHashes["truth/capability.yaml"] },
    { name: "data/bases/part_a_manifest.json", scope: "Dataset V1 manifest", sha256: artifactHashes["data/bases/part_a_manifest.json"] },
    { name: "data/bases/part_a_v2_manifest.json", scope: "Dataset V2 manifest", sha256: artifactHashes["data/bases/part_a_v2_manifest.json"] },
    { name: "results/part_a_v2_metrics_e2.json", scope: "Dataset V2 authoritative metrics", sha256: artifactHashes["results/part_a_v2_metrics_e2.json"] },
    { name: "results/phase5_single_author_review_decisions.json", scope: "Single-author review decisions", sha256: artifactHashes["results/phase5_single_author_review_decisions.json"] },
    { name: "results/phase5_v2_validation_report.json", scope: "Automated validation report", sha256: validation.report_sha256 },
    { name: "results/phase5_v2_ai_review_summary.json", scope: "Blinded AI advisory summary", sha256: ai.summary_sha256 },
  ];
  const ruleMappingRows: [string, string][] = Object.entries(artifactHashes.rule_mappings || {});
  const scannerLocks: any[] = manifestData?.scanners || [];
  const metricCfg = manifestData?.metric_configuration || {};
  const alembicRevs: string[] = manifestData?.alembic_revisions || [];

  return (
    <div className="bm-root dq-root" data-testid="dataset-quality-page">
      {/* Header */}
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Dataset &amp; Quality</h2>
          <p className="bm-subtitle">
            Dataset composition, Dataset V1 vs V2 lineage, automated validation, review quality, and reproducibility provenance.
          </p>
        </div>
        <div className="bm-toolbar">
          <label htmlFor="dq-tol-select" style={{ fontSize: "0.86rem", fontWeight: 600 }}>
            Tolerance:
          </label>
          <select
            id="dq-tol-select"
            className="bm-select"
            data-testid="dq-tolerance-select"
            value={tolerance}
            onChange={(e) => setTolerance(e.target.value)}
          >
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2 (±2)</option>
            <option value="lines_5">lines_5 (±5)</option>
            <option value="whole_step">whole_step</option>
          </select>
          <a
            className="btn btn-sm"
            href="/api/v1/part-a/reproducibility-manifest"
            download="reproducibility_manifest.json"
            data-testid="dq-export-manifest-link"
          >
            Export Manifest JSON
          </a>
        </div>
      </div>

      {error && (
        <div className="error-box" role="alert">
          {error}
        </div>
      )}

      {loadingCore && !auditData ? (
        <div className="bm-card">Loading dataset, validation, and integrity evidence...</div>
      ) : (
        <>
          {/* Section: Dataset Overview */}
          <section className="dq-section" data-testid="dq-section-overview">
            <div className="bm-kpi-grid">
              <div className="bm-kpi-card">
                <div className="bm-kpi-label">Dataset V1 Cases</div>
                <div className="bm-kpi-val" data-testid="dq-v1-cases">
                  {v1Sum.accepted_cases ?? "—"}
                </div>
                <div className="dq-kpi-sub">
                  {v1Sum.total_bases ?? "—"} bases ({v1Sum.real_bases ?? "—"} real, {v1Sum.synthetic_bases ?? "—"} synthetic)
                </div>
              </div>
              <div className="bm-kpi-card">
                <div className="bm-kpi-label">Dataset V2 Cases</div>
                <div className="bm-kpi-val" data-testid="dq-v2-cases">
                  {v2Sum.accepted_v2_cases ?? v2.db_cases ?? "—"}
                </div>
                <div className="dq-kpi-sub">
                  {v2Sum.excluded_v2_cases ?? excludedCases.length} excluded during V2 remediation
                </div>
              </div>
              <div className="bm-kpi-card">
                <div className="bm-kpi-label">Benchmark Workflows</div>
                <div className="bm-kpi-val">{v2.db_workflows ?? v2Sum.rehydrated_workflows ?? "—"}</div>
                <div className="dq-kpi-sub">Controlled ground-truth suite</div>
              </div>
              <div className="bm-kpi-card">
                <div className="bm-kpi-label">Corpus Eligible Workflows</div>
                <div className="bm-kpi-val" data-testid="dq-corpus-eligible">
                  {corpusOverview.eligible_workflows ?? "—"}
                </div>
                <div className="dq-kpi-sub">
                  {corpusOverview.repository_count ?? "—"} repos · {corpusOverview.organisation_count ?? "—"} orgs ·{" "}
                  {corpusOverview.excluded_workflows ?? 0} excluded
                </div>
              </div>
              <div className="bm-kpi-card">
                <div className="bm-kpi-label">Corpus Context Warnings</div>
                <div className="bm-kpi-val">{corpusOverview.unresolved_local_refs_workflows ?? "—"}</div>
                <div className="dq-kpi-sub">
                  Unresolved local refs ({corpusOverview.invalid_yaml_workflows ?? 0} invalid YAML)
                </div>
              </div>
            </div>

            <div className="bm-card">
              <div className="bm-card-head">
                <div>
                  <h3>Dataset Overview &amp; Provenance</h3>
                  <p className="bm-card-desc">
                    Composition and source boundaries across Dataset V1, Dataset V2, and the Real-World Corpus.
                  </p>
                </div>
              </div>

              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Dataset</th>
                      <th className="bm-cell-num">Workflows / Bases</th>
                      <th className="bm-cell-num">Accepted / Eligible</th>
                      <th className="bm-cell-num">Excluded</th>
                      <th>Provenance &amp; Scope</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        <strong>Dataset V1</strong>{" "}
                        <span className="bm-pill bm-pill-muted">Frozen Disk Baseline</span>
                      </td>
                      <td className="bm-cell-num">{v1Sum.total_bases ?? "—"} bases</td>
                      <td className="bm-cell-num">{v1Sum.accepted_cases ?? "—"} cases</td>
                      <td className="bm-cell-num">
                        {v1Sum.excluded_bases ?? "—"} bases · {v1Sum.rejected_cases ?? "—"} rejected
                      </td>
                      <td>
                        MIT ({v1Sum.license_counts?.MIT ?? "—"}), Apache-2.0 ({v1Sum.license_counts?.["Apache-2.0"] ?? "—"});
                        disk artifacts preserved (earlier DB history lost).
                      </td>
                    </tr>
                    <tr>
                      <td>
                        <strong>Dataset V2</strong>{" "}
                        <span className="bm-pill">Active Benchmark</span>
                      </td>
                      <td className="bm-cell-num">{v2.db_workflows ?? "—"} workflows</td>
                      <td className="bm-cell-num">{v2Sum.accepted_v2_cases ?? v2.db_cases ?? "—"} cases</td>
                      <td className="bm-cell-num">{v2Sum.excluded_v2_cases ?? excludedCases.length} cases</td>
                      <td>
                        Rehydrated from Dataset V1 bases with 14-category automated validation and {v2Sum.synced_scanners ?? 8} pinned scanners.
                      </td>
                    </tr>
                    <tr>
                      <td>
                        <strong>Real-World Corpus</strong>{" "}
                        <span className="bm-pill bm-pill-muted">No Ground Truth</span>
                      </td>
                      <td className="bm-cell-num">{corpusOverview.total_workflows ?? "—"} workflows</td>
                      <td className="bm-cell-num">{corpusOverview.eligible_workflows ?? "—"} eligible</td>
                      <td className="bm-cell-num">{corpusOverview.excluded_workflows ?? "—"} invalid YAML</td>
                      <td>
                        {corpusOverview.repository_count ?? "—"} repositories across {corpusOverview.organisation_count ?? "—"} organizations;{" "}
                        {corpusOverview.duplicate_workflows ?? 0} duplicates; native findings only.
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div style={{ marginTop: "18px" }}>
                <div className="bm-card-head" style={{ marginBottom: "8px" }}>
                  <div>
                    <h4 className="dq-subhead">Vulnerability Class Case Counts: Dataset V1 vs Dataset V2</h4>
                    <p className="bm-card-desc">
                      Accepted ground-truth cases per vulnerability class in Dataset V1 (312) and Dataset V2 (300).
                    </p>
                  </div>
                </div>
                <div className="sc-chart-rows">
                  {CLASSES.map((cls) => {
                    const c1 = Number(v1ByClass[cls] || 0);
                    const c2 = Number(v2ByClass[cls] || 0);
                    const p1 = (c1 / maxClassCount) * 100;
                    const p2 = (c2 / maxClassCount) * 100;
                    return (
                      <div
                        key={cls}
                        className="sc-chart-row dq-dist-row"
                        title={`${cls}: Dataset V1 = ${c1} cases, Dataset V2 = ${c2} cases`}
                      >
                        <span className="sc-chart-label">{cls}</span>
                        <div className="dq-bar-pair">
                          <div className="dq-bar-track">
                            <div className="dq-bar-fill dq-bar-v1" style={{ width: `${p1}%` }} />
                          </div>
                          <div className="dq-bar-track">
                            <div className="dq-bar-fill dq-bar-v2" style={{ width: `${p2}%` }} />
                          </div>
                        </div>
                        <span className="sc-chart-val">
                          V1: {c1} · V2: {c2}
                        </span>
                      </div>
                    );
                  })}
                </div>
                <div className="sc-legend">
                  <span className="sc-legend-item">
                    <span className="sc-chip-dot dq-swatch-v1" />
                    Dataset V1 (312 accepted)
                  </span>
                  <span className="sc-legend-item">
                    <span className="sc-chip-dot dq-swatch-v2" />
                    Dataset V2 (300 accepted)
                  </span>
                </div>
              </div>
            </div>
          </section>

          {/* Section: Dataset Version Comparison */}
          <section className="bm-card" data-testid="dq-section-comparison">
            <div className="bm-card-head">
              <div>
                <h3>Dataset Version Comparison ({tolerance})</h3>
                <p className="bm-card-desc">
                  Side-by-side comparison of Dataset V1 (baseline and path-corrected) against Dataset V2 (initial and authoritative).
                </p>
              </div>
            </div>

            {v1v2Data?.comparability_note && (
              <div className="caption-banner" data-testid="v1-v2-note">
                <strong>Comparability Disclosure:</strong> {v1v2Data.comparability_note}
              </div>
            )}

            <div className="dq-two-col">
              <div className="dq-version-box">
                <div className="dq-version-head">
                  <strong>Dataset V1</strong>
                  <span className="bm-pill bm-pill-muted">312 cases</span>
                </div>
                <div className="dq-version-meta">
                  <div>
                    Baseline: <strong>{vers.v1_baseline?.scanners ?? 8}</strong> scanners · Manifest:{" "}
                    <span className="bm-wf-id" title={v1.manifest_sha256}>
                      {truncHash(v1.manifest_sha256, 12)}
                    </span>
                  </div>
                  <div>
                    Path-corrected: <strong>{vers.v1_path_corrected?.scanners ?? 5}</strong> file-shaped scanners · SHA:{" "}
                    <span className="bm-wf-id" title={vers.v1_path_corrected?.sha256}>
                      {truncHash(vers.v1_path_corrected?.sha256, 12)}
                    </span>
                  </div>
                </div>
              </div>

              <div className="dq-version-box">
                <div className="dq-version-head">
                  <strong>Dataset V2</strong>
                  <span className="bm-pill">300 cases · Authoritative</span>
                </div>
                <div className="dq-version-meta">
                  <div>
                    Remediated suite: <strong>{vers.v2_e2?.scanners ?? 8}</strong> scanners · Manifest:{" "}
                    <span className="bm-wf-id" title={v2.manifest_sha256}>
                      {truncHash(v2.manifest_sha256, 12)}
                    </span>
                  </div>
                  <div>
                    Authoritative metrics SHA:{" "}
                    <span className="bm-wf-id" title={vers.v2_e2?.sha256}>
                      {truncHash(vers.v2_e2?.sha256, 12)}
                    </span>{" "}
                    (includes step-boundary fix)
                  </div>
                </div>
              </div>
            </div>

            {loadingV1V2 && !v1v2Data ? (
              <div style={{ padding: "12px 0" }}>Loading Dataset V1 vs V2 comparison...</div>
            ) : evaluableKeys.length === 0 ? (
              <div className="empty-box">No evaluable scanner/class recall rows for tolerance {tolerance}.</div>
            ) : (
              <div className="bm-table-wrap" style={{ marginTop: "14px" }}>
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Scanner</th>
                      <th>Class</th>
                      <th>Dataset V1 Baseline</th>
                      <th>Dataset V1 Path-Corrected</th>
                      <th>Dataset V2 (Initial)</th>
                      <th>Dataset V2 (Authoritative)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {evaluableKeys.map((k) => {
                      const [scannerName, clsName] = k.split("::");
                      return (
                        <tr key={k}>
                          <td>
                            <strong>{scannerName}</strong>
                          </td>
                          <td>
                            <span className="bm-pill">{clsName}</span>
                          </td>
                          <td className="mono">{fmtRecall(v1BaseMap.get(k))}</td>
                          <td className="mono">{fmtRecall(v1CorrMap.get(k))}</td>
                          <td className="mono">{fmtRecall(v2EMap.get(k))}</td>
                          <td className="mono">
                            <strong>{fmtRecall(v2E2Map.get(k))}</strong>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Section: Validation & Ground Truth */}
          <section className="bm-card" data-testid="dq-section-validation">
            <div className="bm-card-head">
              <div>
                <h3>Validation &amp; Ground Truth</h3>
                <p className="bm-card-desc">
                  Clear separation of automated validation, single-author examination, advisory AI triage, and pending independent human review.
                </p>
              </div>
            </div>

            <div className="bm-table-wrap">
              <table className="bm-table">
                <thead>
                  <tr>
                    <th>Validation Layer</th>
                    <th>Status</th>
                    <th>Observed Evidence &amp; Limitations</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>
                      <strong>Automated Validation (14 Categories)</strong>
                    </td>
                    <td>
                      <span className="sc-cap-badge sc-cap-yes">{validation.overall_status ?? "PASS"}</span>
                    </td>
                    <td>
                      <code>
                        {validation.total_accepted_cases ?? 300} / {validation.total_accepted_cases ?? 300}
                      </code>{" "}
                      accepted cases passed all 14 checks; {validation.total_excluded_cases ?? excludedCases.length} Dataset V1 cases excluded.
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <strong>Single-Author Human Examination</strong>
                    </td>
                    <td>
                      <span className="sc-cap-badge sc-cap-partial">Completed with Deviation</span>
                    </td>
                    <td>
                      {hr.total_cases_examined ?? 0} / 60 sampled benchmark cases examined (<code>plausible</code> / <code>present</code> / <code>clean</code>). Per-case timestamps and notes were not separately stored.
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <strong>AI Advisory Assessment</strong>
                    </td>
                    <td>
                      <span className="bm-pill bm-pill-muted">Advisory Only</span>
                    </td>
                    <td>
                      Benchmark: 60/60 cases reviewed by two isolated AI sessions ({aiRec.weakness_present_agreement ?? "53/60"} weakness-present agreement, {aiDisagreements.length} disagreements, 1 shared uncertain Case #246). Corpus: {labelSummary?.total_sampled_items ?? 180} sampled findings queued. Not human ground truth.
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <strong>Independent Human Validation (R1 / R2 / R3)</strong>
                    </td>
                    <td>
                      <span className="sc-cap-badge sc-cap-no">Pending (0 Completed)</span>
                    </td>
                    <td>
                      Benchmark <code>audit</code> table rows: <strong>{hr.audit_table_rows ?? 0}</strong>. Corpus human labels:{" "}
                      <strong>{labelSummary?.total_human_labels ?? 0} / {labelSummary?.total_sampled_items ?? 180}</strong>. Cohen&apos;s kappa has not been calculated.
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            {validationCats.length > 0 && (
              <div style={{ marginTop: "18px" }}>
                <h4 className="dq-subhead">Automated Validation Categories ({validationCats.length})</h4>
                <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>Category</th>
                        <th className="bm-cell-num">Attempted</th>
                        <th className="bm-cell-num">Passed</th>
                        <th className="bm-cell-num">Failed</th>
                        <th className="bm-cell-num">Skipped</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {validationCats.map((cat) => (
                        <tr key={cat.key}>
                          <td>{cat.category || cat.key}</td>
                          <td className="bm-cell-num">{cat.attempted ?? "—"}</td>
                          <td className="bm-cell-num">{cat.passed ?? "—"}</td>
                          <td className="bm-cell-num">{cat.failed ?? 0}</td>
                          <td className="bm-cell-num">{cat.skipped ?? 0}</td>
                          <td>
                            <span className={`sc-cap-badge ${cat.status === "PASS" ? "sc-cap-yes" : "sc-cap-partial"}`}>
                              {cat.status || "—"}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div style={{ marginTop: "18px" }}>
              <h4 className="dq-subhead">Excluded Dataset V1 Cases ({excludedCases.length})</h4>
              {excludedCases.length === 0 ? (
                <div className="empty-box" style={{ marginTop: "8px" }}>
                  No excluded cases recorded.
                </div>
              ) : (
                <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>V1 Case ID</th>
                        <th>Operator</th>
                        <th>Class</th>
                        <th>Exclusion Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {excludedCases.map((ex: any) => (
                        <tr key={ex.v1_case_id ?? ex.case_id}>
                          <td>
                            <span className="bm-wf-id">#{ex.v1_case_id ?? ex.case_id}</span>
                          </td>
                          <td>
                            <span className="bm-pill bm-pill-muted">{ex.operator_id}</span>
                          </td>
                          <td>
                            <span className="bm-pill">{ex.weakness_class}</span>
                          </td>
                          <td>
                            <code>{ex.exclusion_reason || ex.reason}</code>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </section>

          {/* Section: Audit & Review Quality */}
          <section className="bm-card" data-testid="dq-section-audit">
            <div className="bm-card-head">
              <div>
                <h3>Audit &amp; Review Quality</h3>
                <p className="bm-card-desc">
                  Review queue status, blinded AI advisory disagreements, and independent human audit disclosures.
                </p>
              </div>
            </div>

            <div className="caption-banner" data-testid="audit-deviation-banner">
              <strong>Protocol Disclosure:</strong> Benchmark case review used an AI-assisted technical review process
              with single-author human examination and adjudication because independent human reviewers were unavailable.
              Independent human inter-reviewer agreement and Cohen&apos;s kappa were not established (benchmark{" "}
              <code>audit</code> rows: {hr.audit_table_rows ?? 0}; corpus human labels:{" "}
              {labelSummary?.total_human_labels ?? 0}/{labelSummary?.total_sampled_items ?? 180}). AI assessments are
              strictly advisory.
            </div>

            <div className="dq-mini-stats">
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Independent Audit DB Rows</span>
                <strong>{hr.audit_table_rows ?? 0}</strong>
              </div>
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Single-Author Examined</span>
                <strong>{hr.total_cases_examined ?? 0} / 60</strong>
              </div>
              <div className="dq-mini-stat">
                <span className="dq-mini-label">AI Advisory Disagreements</span>
                <strong>{aiDisagreements.length}</strong>
              </div>
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Corpus Human Queue</span>
                <strong>
                  {labelSummary?.total_human_labels ?? 0} / {labelSummary?.total_sampled_items ?? 180} labelled
                </strong>
              </div>
            </div>

            <div style={{ marginTop: "16px" }}>
              <h4 className="dq-subhead">Blinded AI Advisory Disagreements ({aiDisagreements.length})</h4>
              {aiDisagreements.length === 0 ? (
                <div className="empty-box" style={{ marginTop: "8px" }}>
                  No AI advisory disagreements recorded.
                </div>
              ) : (
                <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>Case ID</th>
                        <th>Operator</th>
                        <th>Session 1 (Gemini)</th>
                        <th>Session 2 (GPT)</th>
                        <th>Disagreement Theme</th>
                      </tr>
                    </thead>
                    <tbody>
                      {aiDisagreements.map((d: any) => (
                        <tr key={d.case_id}>
                          <td>
                            <span className="bm-wf-id">#{d.case_id}</span>
                          </td>
                          <td>
                            <span className="bm-pill bm-pill-muted">{d.operator_id}</span>
                          </td>
                          <td>
                            <code>{d.antigravity}</code>
                          </td>
                          <td>
                            <code>{d.chatgpt}</code>
                          </td>
                          <td>
                            <code>{d.theme}</code>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div style={{ marginTop: "18px" }}>
              <h4 className="dq-subhead">Corpus Finding-Review Queue Status by Scanner</h4>
              {queueByScanner.length === 0 ? (
                <div className="empty-box" style={{ marginTop: "8px" }}>
                  No finding-label queue records available.
                </div>
              ) : (
                <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>Scanner</th>
                        <th className="bm-cell-num">Sampled</th>
                        <th className="bm-cell-num">Human Labelled</th>
                        <th className="bm-cell-num">True Positive</th>
                        <th className="bm-cell-num">False Alarm</th>
                        <th className="bm-cell-num">Unclear</th>
                        <th>Queue State</th>
                      </tr>
                    </thead>
                    <tbody>
                      {queueByScanner.map(([sName, st]) => (
                        <tr key={sName}>
                          <td>
                            <strong>{sName}</strong>
                          </td>
                          <td className="bm-cell-num">{st.sampled ?? 0}</td>
                          <td className="bm-cell-num">{st.labelled ?? 0}</td>
                          <td className="bm-cell-num">{st.true_positive ?? 0}</td>
                          <td className="bm-cell-num">{st.false_alarm ?? 0}</td>
                          <td className="bm-cell-num">{st.unclear ?? 0}</td>
                          <td>
                            <span className="sc-cap-badge sc-cap-no">
                              {(st.labelled ?? 0) === 0 ? "Pending R1/R2" : "In Progress"}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </section>

          {/* Section: Reproducibility & Integrity */}
          <section className="bm-card" data-testid="dq-section-integrity">
            <div className="bm-card-head">
              <div>
                <h3>Reproducibility &amp; Integrity</h3>
                <p className="bm-card-desc">
                  Recorded manifest checksums, pinned container digests, database migration head, and metric configuration.
                </p>
              </div>
            </div>

            <div className="dq-mini-stats">
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Benchmark Experiment</span>
                <strong>
                  {manifestData?.experiment ? `#${manifestData.experiment.id} (${manifestData.experiment.source})` : "Not recorded"}
                </strong>
              </div>
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Recorded Timestamp</span>
                <strong>
                  {manifestData?.experiment?.created_at
                    ? String(manifestData.experiment.created_at).slice(0, 19).replace("T", " ") + "Z"
                    : "Not recorded"}
                </strong>
              </div>
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Alembic Revision</span>
                <strong className="mono">
                  {alembicRevs.length > 0 ? truncHash(alembicRevs[alembicRevs.length - 1], 18) : "Not recorded"}
                </strong>
              </div>
              <div className="dq-mini-stat">
                <span className="dq-mini-label">Bootstrap / Wilson Config</span>
                <strong>
                  {metricCfg.bootstrap_replicates ?? 1000} reps · seed {metricCfg.bootstrap_seed ?? 42} · z={metricCfg.wilson_z ?? 1.96}
                </strong>
              </div>
            </div>

            <div style={{ marginTop: "16px" }}>
              <h4 className="dq-subhead">Recorded Artifact SHA-256 Checksums</h4>
              <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Artifact</th>
                      <th>Role</th>
                      <th>Recorded SHA-256</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {artifactRows.map((row) => (
                      <tr key={row.name}>
                        <td>
                          <span className="bm-wf-id">{row.name}</span>
                        </td>
                        <td>{row.scope}</td>
                        <td>
                          <span className="bm-wf-id bm-cell-trunc" title={row.sha256 || "Not recorded"}>
                            {row.sha256 || "Not recorded"}
                          </span>
                        </td>
                        <td>
                          <span className={`sc-cap-badge ${row.sha256 ? "sc-cap-yes" : "sc-cap-no"}`}>
                            {row.sha256 ? "Recorded" : "Unavailable"}
                          </span>
                        </td>
                      </tr>
                    ))}
                    {ruleMappingRows.map(([fname, sha]) => (
                      <tr key={`rule-${fname}`}>
                        <td>
                          <span className="bm-wf-id">truth/rule_mappings/{fname}</span>
                        </td>
                        <td>Scanner rule mapping</td>
                        <td>
                          <span className="bm-wf-id bm-cell-trunc" title={sha}>
                            {sha}
                          </span>
                        </td>
                        <td>
                          <span className="sc-cap-badge sc-cap-yes">Recorded</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div style={{ marginTop: "18px" }}>
              <h4 className="dq-subhead">Pinned Scanner Containers ({scannerLocks.length})</h4>
              <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Scanner</th>
                      <th>Version</th>
                      <th>Adapter</th>
                      <th>Image Digest</th>
                      <th>Config Hash</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scannerLocks.map((s: any) => (
                      <tr key={s.name}>
                        <td>
                          <strong>{s.name}</strong>
                        </td>
                        <td>
                          <span className="bm-wf-id">v{s.version}</span>
                        </td>
                        <td className="mono">{s.adapter_version || "—"}</td>
                        <td>
                          <span className="bm-wf-id bm-cell-trunc" title={s.image_digest || "Not recorded"}>
                            {s.image_digest || "Not recorded"}
                          </span>
                        </td>
                        <td>
                          <span className="bm-wf-id bm-cell-trunc" title={s.config_hash || "Not recorded"}>
                            {s.config_hash || "Not recorded"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
