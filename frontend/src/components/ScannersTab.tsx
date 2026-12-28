import { useEffect, useState } from "react";
import { useOptionalAIAssistant } from "../context/AIAssistantContext";
import type { Tolerance } from "../types/assistant";
import AIExplanationPanel from "./AIExplanationPanel";
import FindingModal from "./FindingModal";

const CLASSES = [
  "injection",
  "excessive_permissions",
  "unpinned_dependencies",
  "privileged_triggers",
  "secrets_exposure",
] as const;

const CLASS_COLORS: Record<string, string> = {
  injection: "#2563eb",
  excessive_permissions: "#0d9488",
  unpinned_dependencies: "#7c3aed",
  privileged_triggers: "#d97706",
  secrets_exposure: "#059669",
};

const PAGE_SIZE_OPTIONS = [10, 25, 50, 100] as const;

interface ScannersTabProps {
  onOpenCase: (caseId: number) => void;
}

export default function ScannersTab({ onOpenCase }: ScannersTabProps) {
  const [tolerance, setTolerance] = useState("overlap");
  const [selectedClasses, setSelectedClasses] = useState<string[]>(["injection"]);
  const [metrics, setMetrics] = useState<any>(null);
  const [caps, setCaps] = useState<any[]>([]);
  const [execStats, setExecStats] = useState<any[]>([]);
  const [loadingMain, setLoadingMain] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Disagreement explorer state (server-side paginated)
  const [scannerA, setScannerA] = useState("zizmor");
  const [scannerB, setScannerB] = useState("semgrep");
  const [disClass, setDisClass] = useState("");
  const [disPage, setDisPage] = useState(1);
  const [disPageSize, setDisPageSize] = useState<number>(10);
  const [disData, setDisData] = useState<any>(null);
  const [loadingDis, setLoadingDis] = useState(false);
  const [disError, setDisError] = useState<string | null>(null);
  const [modalFindingId, setModalFindingId] = useState<number | null>(null);
  const assistant = useOptionalAIAssistant();
  const updateCtx = assistant?.updateDashboardContext;

  useEffect(() => {
    if (!updateCtx) return;
    const validTol =
      tolerance === "exact" || tolerance === "lines_2" || tolerance === "overlap"
        ? (tolerance as Tolerance)
        : undefined;
    const scannerIds = Array.isArray(metrics?.scanners)
      ? (metrics.scanners
          .map((s: any) => s?.scanner_id)
          .filter((id: unknown): id is number => typeof id === "number")
          .slice(0, 8) as number[])
      : undefined;
    updateCtx({
      experimentId:
        typeof metrics?.experiment_id === "number" ? metrics.experiment_id : undefined,
      tolerance: validTol,
      scannerIds,
      activeFilters: {
        selectedClasses: selectedClasses.length > 0 ? selectedClasses : undefined,
        scannerA: scannerA || undefined,
        scannerB: scannerB || undefined,
        disClass: disClass || undefined,
      },
    });
  }, [
    updateCtx,
    metrics?.experiment_id,
    metrics?.scanners,
    tolerance,
    selectedClasses,
    scannerA,
    scannerB,
    disClass,
  ]);

  useEffect(() => {
    setError(null);
    setLoadingMain(true);
    Promise.all([
      fetch(`/api/v1/metrics/benchmark?tolerance=${encodeURIComponent(tolerance)}&replicates=1000`),
      fetch("/api/v1/corpus/capabilities"),
      fetch("/api/v1/part-a/scanner-execution-stats"),
    ])
      .then(async ([mRes, cRes, sRes]) => {
        if (!mRes.ok) throw new Error(`Benchmark metrics HTTP ${mRes.status}`);
        if (!cRes.ok) throw new Error(`Capabilities HTTP ${cRes.status}`);
        if (!sRes.ok) throw new Error(`Scanner execution stats HTTP ${sRes.status}`);
        setMetrics(await mRes.json());
        const cJson = await cRes.json();
        setCaps(cJson.scanners || []);
        const sJson = await sRes.json();
        setExecStats(sJson.by_scanner || []);
      })
      .catch((e) => setError(e?.message || "Failed to load scanner comparison"))
      .finally(() => setLoadingMain(false));
  }, [tolerance]);

  useEffect(() => {
    setDisError(null);
    setLoadingDis(true);
    const params = new URLSearchParams({
      scanner_a: scannerA,
      scanner_b: scannerB,
      tolerance,
      page: String(disPage),
      page_size: String(disPageSize),
    });
    if (disClass) params.set("class", disClass);
    fetch(`/api/v1/part-a/disagreements?${params.toString()}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`Disagreements HTTP ${r.status}`);
        setDisData(await r.json());
      })
      .catch((e) => setDisError(e?.message || "Failed to load disagreements"))
      .finally(() => setLoadingDis(false));
  }, [scannerA, scannerB, tolerance, disClass, disPage, disPageSize]);

  function toggleClassChip(cls: string) {
    setSelectedClasses((prev) =>
      prev.includes(cls) ? prev.filter((c) => c !== cls) : [...prev, cls]
    );
  }

  const allRecall: any[] = metrics?.recall || [];
  const scannerOrder =
    caps.length > 0 ? caps.map((c) => c.name) : Array.from(new Set(allRecall.map((r) => r.scanner_name)));
  const dotScanners = scannerOrder.filter((sName) =>
    allRecall.some(
      (r) =>
        r.scanner_name === sName &&
        r.evaluable &&
        selectedClasses.includes(r.weakness_class)
    )
  );

  const twinRows = (metrics?.twin_control || []).filter(
    (t: any) => (t.denominator ?? 0) > 0 || t.evaluable
  );
  const scannerNameById: Record<number, string> = Object.fromEntries(
    caps.map((c) => [c.id, c.name])
  );
  const jaccardRows = (metrics?.jaccard_overlap || [])
    .filter((j: any) => j.tolerance === tolerance)
    .sort((a: any, b: any) => (b.shared_evaluable_cases ?? 0) - (a.shared_evaluable_cases ?? 0));
  const execByScanner = execStats;
  const maxP95 = Math.max(
    100,
    ...execByScanner.map((e: any) => Number(e.runtime_ms?.p95 || e.runtime_ms?.max || 100))
  );
  const scannerNames = caps.map((c) => c.name);

  // Disagreement pagination math
  const disTotal = Number(disData?.total ?? 0);
  const disCurrentPage = Number(disData?.page ?? disPage);
  const disCurrentSize = Number(disData?.page_size ?? disPageSize);
  const disTotalPages = Math.max(1, Math.ceil(disTotal / Math.max(1, disCurrentSize)));
  const disStart = disTotal === 0 ? 0 : (disCurrentPage - 1) * disCurrentSize + 1;
  const disEnd = disTotal === 0 ? 0 : Math.min(disCurrentPage * disCurrentSize, disTotal);
  const disPageNums: number[] = [];
  for (let p = 1; p <= disTotalPages; p += 1) {
    disPageNums.push(p);
  }

  return (
    <div className="sc-root">
      {/* Header */}
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Scanner Comparison</h2>
          <p className="bm-subtitle">
            Compare scanner performance, detection coverage, and evaluation outcomes across vulnerability classes.
          </p>
        </div>
        <div className="bm-toolbar">
          <label htmlFor="sc-tol-select" style={{ fontSize: "0.86rem", fontWeight: 600 }}>
            Tolerance:
          </label>
          <select
            id="sc-tol-select"
            className="bm-select"
            value={tolerance}
            onChange={(e) => {
              setTolerance(e.target.value);
              setDisPage(1);
            }}
          >
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2 (±2)</option>
            <option value="lines_5">lines_5 (±5)</option>
            <option value="whole_step">whole_step</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="error-box" role="alert">
          {error}
        </div>
      )}

      {/* Pre-Registered Capability Matrix */}
      <section className="bm-card" data-testid="capability-heatmap">
        <div className="bm-card-head">
          <div>
            <h3>Pre-Registered Capability Matrix</h3>
            <p className="bm-card-desc">
              Documented scanner support across the five benchmark vulnerability classes. Unsupported classes are excluded from each scanner&apos;s evaluation denominator.
            </p>
          </div>
        </div>
        {loadingMain && caps.length === 0 ? (
          <div>Loading capability matrix...</div>
        ) : (
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Scanner</th>
                  {CLASSES.map((c) => (
                    <th key={c}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {caps.map((sc) => (
                  <tr key={sc.name}>
                    <td>
                      <strong>{sc.name}</strong> <span className="bm-wf-id">v{sc.version}</span>
                    </td>
                    {CLASSES.map((c) => {
                      const lvl = sc.capabilities?.[c] || "no";
                      const cls =
                        lvl === "yes" ? "sc-cap-yes" : lvl === "partial" ? "sc-cap-partial" : "sc-cap-no";
                      return (
                        <td key={c}>
                          <span className={`sc-cap-badge ${cls}`}>{lvl}</span>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Differential Detection Rate Dot Plot with Multi-Select Filter Chips */}
      <section className="bm-card" data-testid="recall-dot-plot">
        <div className="bm-card-head">
          <div>
            <h3>Differential Detection Rate &amp; 95% Wilson Confidence Intervals ({tolerance})</h3>
            <p className="bm-card-desc">
              Select one or more vulnerability classes below to compare evaluable detection rates and 95% Wilson score intervals.
            </p>
          </div>
        </div>

        <div className="sc-chip-bar" role="group" aria-label="Filter vulnerability classes for dot plot">
          {CLASSES.map((cls) => {
            const active = selectedClasses.includes(cls);
            return (
              <button
                key={cls}
                type="button"
                className={`sc-chip ${active ? "selected" : ""}`}
                data-testid={`sc-class-chip-${cls}`}
                aria-pressed={active}
                onClick={() => toggleClassChip(cls)}
              >
                <span className="sc-chip-dot" style={{ backgroundColor: CLASS_COLORS[cls] }} aria-hidden="true" />
                {cls}
              </button>
            );
          })}
          <div className="sc-chip-actions">
            <span className="muted" style={{ fontSize: "0.82rem" }} data-testid="sc-class-summary">
              {selectedClasses.length} of {CLASSES.length} classes selected
            </span>
            <button
              type="button"
              className="btn btn-sm"
              data-testid="sc-select-all-btn"
              disabled={selectedClasses.length === CLASSES.length}
              onClick={() => setSelectedClasses([...CLASSES])}
            >
              Select All
            </button>
            <button
              type="button"
              className="btn btn-sm"
              data-testid="sc-clear-all-btn"
              disabled={selectedClasses.length === 0}
              onClick={() => setSelectedClasses([])}
            >
              Clear All
            </button>
          </div>
        </div>

        {selectedClasses.length === 0 ? (
          <div className="empty-box">Select at least one vulnerability class to display the dot plot.</div>
        ) : dotScanners.length === 0 ? (
          <div className="empty-box">No evaluable scanners for the selected class filter.</div>
        ) : (
          <div>
            <div className="sc-chart-rows">
              {dotScanners.map((sName) => {
                const rowsForScanner = selectedClasses
                  .map((cls) =>
                    allRecall.find(
                      (r) => r.scanner_name === sName && r.weakness_class === cls && r.evaluable
                    )
                  )
                  .filter(Boolean);
                const count = rowsForScanner.length;
                const trackHeight = Math.max(30, count * 14 + 12);
                const summaryText =
                  count === 1 && rowsForScanner[0].recall != null
                    ? `${(rowsForScanner[0].recall * 100).toFixed(1)}% (${rowsForScanner[0].tp}/${rowsForScanner[0].denominator})`
                    : `${count} ${count === 1 ? "class" : "classes"}`;
                return (
                  <div key={sName} className="sc-chart-row">
                    <span className="sc-chart-label">{sName}</span>
                    <div className="sc-track" style={{ height: trackHeight }}>
                      {[25, 50, 75].map((pct) => (
                        <span key={pct} className="sc-gridline" style={{ left: `${pct}%` }} />
                      ))}
                      {rowsForScanner.map((r: any, idx: number) => {
                        if (r.recall === null || r.recall === undefined) return null;
                        const topPct = count === 1 ? 50 : ((idx + 0.5) / count) * 100;
                        const color = CLASS_COLORS[r.weakness_class] || "#2563eb";
                        const estPct = Math.max(0, Math.min(100, r.recall * 100));
                        const loPct = Math.max(0, Math.min(100, (r.wilson_95?.lower ?? r.recall) * 100));
                        const hiPct = Math.max(0, Math.min(100, (r.wilson_95?.upper ?? r.recall) * 100));
                        const tip = `${sName} | ${r.weakness_class}: ${estPct.toFixed(1)}% (${r.tp}/${r.denominator}), Wilson 95% CI [${loPct.toFixed(1)}%, ${hiPct.toFixed(1)}%]`;
                        return (
                          <div key={`${sName}-${r.weakness_class}`} title={tip}>
                            <span
                              className="sc-ci-bar"
                              style={{
                                top: `${topPct}%`,
                                left: `${loPct}%`,
                                width: `${Math.max(0.5, hiPct - loPct)}%`,
                                backgroundColor: color,
                              }}
                            />
                            <span
                              className="sc-dot"
                              data-testid={`sc-dot-${sName}-${r.weakness_class}`}
                              style={{
                                top: `${topPct}%`,
                                left: `${estPct}%`,
                                backgroundColor: color,
                              }}
                            />
                          </div>
                        );
                      })}
                    </div>
                    <span className="sc-chart-val">{summaryText}</span>
                  </div>
                );
              })}
            </div>

            <div className="sc-axis-row" aria-hidden="true">
              <span />
              <div className="sc-axis-labels">
                {[0, 25, 50, 75, 100].map((pct) => (
                  <span key={pct} className="sc-axis-tick" style={{ left: `${pct}%` }}>
                    {pct}%
                  </span>
                ))}
              </div>
              <span className="sc-chart-val" style={{ fontSize: "0.74rem" }}>
                Detection Rate (%)
              </span>
            </div>

            <div className="sc-legend">
              <span className="sc-legend-item">
                Markers show point estimates; horizontal bars show 95% Wilson confidence intervals.
              </span>
            </div>
          </div>
        )}
      </section>

      {/* Safe-Twin Non-Spurious Control */}
      <section className="bm-card">
        <div className="bm-card-head">
          <div>
            <h3>Safe-Twin Non-Spurious Control</h3>
            <p className="bm-card-desc">
              Class- and location-matched false-alarm checks on paired safe-twin workflows.
            </p>
          </div>
        </div>
        <div className="bm-table-wrap">
          <table className="bm-table">
            <thead>
              <tr>
                <th>Scanner</th>
                <th>Class</th>
                <th className="bm-cell-num">Spurious on Twin</th>
                <th className="bm-cell-num">Denominator</th>
                <th className="bm-cell-num">Non-Spurious Rate</th>
              </tr>
            </thead>
            <tbody>
              {twinRows.map((t: any) => {
                const spurious = t.spurious_on_twin ?? ((t.denominator ?? 0) - (t.passed ?? 0));
                const passRate =
                  t.pass_rate != null
                    ? `${(t.pass_rate * 100).toFixed(1)}%`
                    : t.denominator > 0
                    ? `${(((t.denominator - spurious) / t.denominator) * 100).toFixed(1)}%`
                    : "—";
                return (
                  <tr key={`${t.scanner_name}-${t.weakness_class}`}>
                    <td>
                      <strong>{t.scanner_name}</strong>
                    </td>
                    <td>
                      <span className="bm-pill">{t.weakness_class}</span>
                    </td>
                    <td className="bm-cell-num">{spurious}</td>
                    <td className="bm-cell-num">{t.denominator}</td>
                    <td className="bm-cell-num">
                      <strong>{passRate}</strong>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Scanner Disagreement Explorer (Server-Side Paginated) */}
      <section className="bm-card" data-testid="disagreement-explorer">
        <div className="bm-card-head">
          <div>
            <h3>Scanner Disagreement Explorer ({tolerance})</h3>
            <p className="bm-card-desc">
              Inspect accepted benchmark cases where two evaluable scanners produced different match outcomes.
            </p>
          </div>
        </div>

        <div className="bm-filters">
          <select
            className="bm-select"
            aria-label="Select first scanner"
            value={scannerA}
            onChange={(e) => {
              setScannerA(e.target.value);
              setDisPage(1);
            }}
          >
            {scannerNames.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
          <span className="muted" style={{ fontWeight: 600 }}>
            vs
          </span>
          <select
            className="bm-select"
            aria-label="Select second scanner"
            value={scannerB}
            onChange={(e) => {
              setScannerB(e.target.value);
              setDisPage(1);
            }}
          >
            {scannerNames.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
          <select
            className="bm-select"
            aria-label="Filter disagreements by weakness class"
            value={disClass}
            onChange={(e) => {
              setDisClass(e.target.value);
              setDisPage(1);
            }}
          >
            <option value="">All Classes</option>
            {CLASSES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <span className="muted" style={{ fontSize: "0.84rem" }}>
            Total Disagreements: <strong>{disTotal}</strong>
          </span>
        </div>

        {(() => {
          const idByName = new Map<string, number>();
          for (const r of metrics?.recall || []) {
            if (typeof r?.scanner_name === "string" && typeof r?.scanner_id === "number") {
              idByName.set(r.scanner_name, r.scanner_id);
            }
          }
          const sidA = idByName.get(scannerA);
          const sidB = idByName.get(scannerB);
          if (sidA && sidB && sidA !== sidB) {
            return (
              <AIExplanationPanel
                explanationType="comparison"
                context={{
                  scope: "part_a",
                  experiment_id: metrics?.experiment_id ?? null,
                  scanner_ids: [sidA, sidB],
                  tolerance,
                }}
                contextKey={`cmp-${metrics?.experiment_id ?? "latest"}-${sidA}-${sidB}-${tolerance}`}
                buttonLabel={`Compare ${scannerA} vs ${scannerB} with AI`}
                compact
              />
            );
          }
          return null;
        })()}

        {disError && (
          <div className="error-box" role="alert">
            {disError}
          </div>
        )}
        {loadingDis && <div style={{ padding: "12px 0" }}>Loading disagreements...</div>}
        {!loadingDis && (disData?.items || []).length === 0 ? (
          <div className="empty-box">No evaluable disagreements for this pair and filter.</div>
        ) : (
          !loadingDis && (
            <>
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Case</th>
                      <th>Workflow</th>
                      <th>Class / Op</th>
                      <th>{scannerA}</th>
                      <th>{scannerB}</th>
                      <th>Inspect</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(disData?.items || []).map((d: any) => (
                      <tr key={d.case_id}>
                        <td className="mono">
                          <strong>#{d.case_id}</strong>
                        </td>
                        <td>
                          <span
                            className="bm-wf-id bm-cell-trunc"
                            title={d.expected_file ? `Workflow #${d.workflow_id} — ${d.expected_file}` : `Workflow #${d.workflow_id}`}
                          >
                            #{d.workflow_id}
                          </span>
                        </td>
                        <td>
                          <span className="bm-pill">{d.weakness_class}</span>{" "}
                          <span className="bm-pill bm-pill-muted">{d.operator_id}</span>
                        </td>
                        <td>
                          <span className="bm-pill bm-pill-muted">{d.scanner_a_outcome}</span>{" "}
                          {d.scanner_a_finding_id && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setModalFindingId(d.scanner_a_finding_id)}
                            >
                              #{d.scanner_a_finding_id}
                            </button>
                          )}
                        </td>
                        <td>
                          <span className="bm-pill bm-pill-muted">{d.scanner_b_outcome}</span>{" "}
                          {d.scanner_b_finding_id && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setModalFindingId(d.scanner_b_finding_id)}
                            >
                              #{d.scanner_b_finding_id}
                            </button>
                          )}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => onOpenCase(d.case_id)}
                          >
                            Open Case
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bm-pagination" data-testid="sc-dis-pagination">
                <div className="bm-page-range" data-testid="sc-dis-range">
                  <strong>
                    {disStart}–{disEnd}
                  </strong>{" "}
                  of <strong>{disTotal}</strong>
                </div>

                <div className="bm-page-controls" role="navigation" aria-label="Disagreements pagination">
                  <button
                    type="button"
                    className="bm-page-btn"
                    data-testid="sc-dis-prev"
                    aria-label="Previous disagreements page"
                    disabled={disCurrentPage <= 1}
                    onClick={() => setDisPage((p) => Math.max(1, p - 1))}
                  >
                    ‹
                  </button>
                  {disPageNums.map((p) => (
                    <button
                      key={p}
                      type="button"
                      className={`bm-page-btn ${p === disCurrentPage ? "active" : ""}`}
                      aria-current={p === disCurrentPage ? "page" : undefined}
                      onClick={() => setDisPage(p)}
                    >
                      {p}
                    </button>
                  ))}
                  <button
                    type="button"
                    className="bm-page-btn"
                    data-testid="sc-dis-next"
                    aria-label="Next disagreements page"
                    disabled={disCurrentPage >= disTotalPages}
                    onClick={() => setDisPage((p) => Math.min(disTotalPages, p + 1))}
                  >
                    ›
                  </button>
                </div>

                <div className="bm-page-size">
                  <label htmlFor="sc-dis-size">Per page:</label>
                  <select
                    id="sc-dis-size"
                    className="bm-select"
                    data-testid="sc-dis-size"
                    value={disPageSize}
                    onChange={(e) => {
                      setDisPageSize(Number(e.target.value));
                      setDisPage(1);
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
          )
        )}
      </section>

      {/* Pairwise Jaccard Overlap */}
      <section className="bm-card">
        <div className="bm-card-head">
          <div>
            <h3>Pairwise Jaccard Overlap ({tolerance})</h3>
            <p className="bm-card-desc">
              Agreement ratio over shared evaluable cases between scanner pairs.
            </p>
          </div>
        </div>
        <div className="bm-table-wrap">
          <table className="bm-table">
            <thead>
              <tr>
                <th>Scanner A</th>
                <th>Scanner B</th>
                <th>Class</th>
                <th className="bm-cell-num">Intersection</th>
                <th className="bm-cell-num">Union</th>
                <th className="bm-cell-num">Jaccard</th>
              </tr>
            </thead>
            <tbody>
              {jaccardRows.slice(0, 28).map((j: any, idx: number) => {
                const nameA = j.scanner_a ?? scannerNameById[j.scanner_a_id] ?? String(j.scanner_a_id ?? "");
                const nameB = j.scanner_b ?? scannerNameById[j.scanner_b_id] ?? String(j.scanner_b_id ?? "");
                const inter = j.intersection ?? j.intersection_count ?? 0;
                const uni = j.union ?? j.union_count ?? 0;
                return (
                  <tr key={`${nameA}-${nameB}-${j.weakness_class ?? idx}`}>
                    <td>
                      <strong>{nameA}</strong>
                    </td>
                    <td>
                      <strong>{nameB}</strong>
                    </td>
                    <td>
                      <span className="bm-pill">{j.weakness_class ?? "—"}</span>
                    </td>
                    <td className="bm-cell-num">{inter}</td>
                    <td className="bm-cell-num">{uni}</td>
                    <td className="bm-cell-num mono">
                      {j.jaccard !== null && j.jaccard !== undefined ? Number(j.jaccard).toFixed(4) : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Execution Runtime Distribution (Separate Floating Card) */}
      <section className="bm-card" data-testid="runtime-boxplot">
        <div className="bm-card-head">
          <div>
            <h3>Execution Runtime Distribution (ms)</h3>
            <p className="bm-card-desc">
              Observed container execution runtimes (minimum, P25, median, P75, and P95) per scanner.
            </p>
          </div>
        </div>
        {execByScanner.length === 0 ? (
          <div className="empty-box">No execution runtime statistics available.</div>
        ) : (
          <div>
            <div className="sc-chart-rows">
              {execByScanner.map((e: any) => {
                const minV = Number(e.runtime_ms?.min || 0);
                const p25V = Number(e.runtime_ms?.p25 || 0);
                const medV = Number(e.runtime_ms?.median || 0);
                const p75V = Number(e.runtime_ms?.p75 || 0);
                const p95V = Number(e.runtime_ms?.p95 || 0);
                const toPct = (v: number) => Math.max(0, Math.min(100, (v / maxP95) * 100));
                const minP = toPct(minV);
                const p25P = toPct(p25V);
                const medP = toPct(medV);
                const p75P = toPct(p75V);
                const p95P = toPct(p95V);
                const tip = `${e.scanner_name} runtime: min ${minV} ms, P25 ${p25V} ms, median ${medV} ms, P75 ${p75V} ms, P95 ${p95V} ms`;
                return (
                  <div key={e.scanner_name} className="sc-chart-row" title={tip}>
                    <span className="sc-chart-label">{e.scanner_name}</span>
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

            <div className="sc-legend">
              <span className="sc-legend-item">Whisker: Minimum to P95</span>
              <span className="sc-legend-item">Box: IQR (P25–P75)</span>
              <span className="sc-legend-item">Bar: Median</span>
            </div>
          </div>
        )}
      </section>

      {/* Execution Status Breakdown (Separate Floating Card) */}
      <section className="bm-card" data-testid="status-bars">
        <div className="bm-card-head">
          <div>
            <h3>Execution Status Breakdown</h3>
            <p className="bm-card-desc">
              Terminal execution outcomes across all canonical benchmark runs per scanner.
            </p>
          </div>
        </div>
        {execByScanner.length === 0 ? (
          <div className="empty-box">No execution status breakdown available.</div>
        ) : (
          <div>
            <div className="sc-chart-rows">
              {execByScanner.map((e: any) => {
                const tot = Math.max(1, Number(e.total_executions || 1));
                const wf = Number(e.completed_with_findings || 0);
                const zf = Number(e.completed_zero_findings || 0);
                const err = Number((e.failed || 0) + (e.timed_out || 0));
                const w1 = (wf / tot) * 100;
                const w2 = (zf / tot) * 100;
                const w3 = (err / tot) * 100;
                const tip = `${e.scanner_name}: ${wf} with findings (${((wf / tot) * 100).toFixed(1)}%), ${zf} zero findings (${((zf / tot) * 100).toFixed(1)}%), ${err} failed/timed out`;
                return (
                  <div key={e.scanner_name} className="sc-chart-row" title={tip}>
                    <span className="sc-chart-label">{e.scanner_name}</span>
                    <div className="sc-status-track">
                      {wf > 0 && <div style={{ width: `${w1}%`, backgroundColor: "#059669" }} />}
                      {zf > 0 && <div style={{ width: `${w2}%`, backgroundColor: "#94a3b8" }} />}
                      {err > 0 && <div style={{ width: `${w3}%`, backgroundColor: "#dc2626" }} />}
                    </div>
                    <span className="sc-chart-val">
                      {wf} / {zf} / {err}
                    </span>
                  </div>
                );
              })}
            </div>
            <div className="sc-legend">
              <span className="sc-legend-item">
                <span className="sc-chip-dot" style={{ backgroundColor: "#059669" }} />
                Completed with findings
              </span>
              <span className="sc-legend-item">
                <span className="sc-chip-dot" style={{ backgroundColor: "#94a3b8" }} />
                Completed zero findings
              </span>
              <span className="sc-legend-item">
                <span className="sc-chip-dot" style={{ backgroundColor: "#dc2626" }} />
                Failed / timed out
              </span>
            </div>
          </div>
        )}
      </section>

      <FindingModal findingId={modalFindingId} onClose={() => setModalFindingId(null)} />
    </div>
  );
}
