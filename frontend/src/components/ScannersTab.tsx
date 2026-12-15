import { useEffect, useState } from "react";
import FindingModal from "./FindingModal";

const CLASSES = [
  "injection",
  "excessive_permissions",
  "unpinned_dependencies",
  "privileged_triggers",
  "secrets_exposure",
];

interface ScannersTabProps {
  onOpenCase: (caseId: number) => void;
}

export default function ScannersTab({ onOpenCase }: ScannersTabProps) {
  const [tolerance, setTolerance] = useState("overlap");
  const [selectedClass, setSelectedClass] = useState("injection");
  const [metrics, setMetrics] = useState<any>(null);
  const [caps, setCaps] = useState<any[]>([]);
  const [execStats, setExecStats] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Disagreement explorer state
  const [scannerA, setScannerA] = useState("zizmor");
  const [scannerB, setScannerB] = useState("semgrep");
  const [disClass, setDisClass] = useState("");
  const [disData, setDisData] = useState<any>(null);
  const [disError, setDisError] = useState<string | null>(null);
  const [modalFindingId, setModalFindingId] = useState<number | null>(null);

  useEffect(() => {
    setError(null);
    Promise.all([
      fetch(`/api/v1/metrics/benchmark?tolerance=${encodeURIComponent(tolerance)}&replicates=1000`),
      fetch("/api/v1/corpus/capabilities"),
      fetch("/api/v1/part-a/scanner-execution-stats"),
    ])
      .then(async ([mRes, cRes, sRes]) => {
        if (!mRes.ok) throw new Error(`Part A metrics HTTP ${mRes.status}`);
        if (!cRes.ok) throw new Error(`Capabilities HTTP ${cRes.status}`);
        if (!sRes.ok) throw new Error(`Scanner execution stats HTTP ${sRes.status}`);
        setMetrics(await mRes.json());
        const cJson = await cRes.json();
        setCaps(cJson.scanners || []);
        const sJson = await sRes.json();
        setExecStats(sJson.by_scanner || []);
      })
      .catch((e) => setError(e?.message || "Failed to load scanner comparison"));
  }, [tolerance]);

  useEffect(() => {
    setDisError(null);
    const params = new URLSearchParams({
      scanner_a: scannerA,
      scanner_b: scannerB,
      tolerance,
      page: "1",
      page_size: "15",
    });
    if (disClass) params.set("class", disClass);
    fetch(`/api/v1/part-a/disagreements?${params.toString()}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`Disagreements HTTP ${r.status}`);
        setDisData(await r.json());
      })
      .catch((e) => setDisError(e?.message || "Failed to load disagreements"));
  }, [scannerA, scannerB, tolerance, disClass]);

  const classRecall = (metrics?.recall || []).filter(
    (r: any) => r.weakness_class === selectedClass && r.evaluable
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
  const maxP95 = Math.max(100, ...execByScanner.map((e: any) => Number(e.runtime_ms?.max || e.runtime_ms?.p95 || 100)));
  const scannerNames = caps.map((c) => c.name);

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "12px" }}>
        <h2 style={{ margin: 0 }}>Scanners Comparison (No Ranking / No Combined Score)</h2>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <label>Tolerance:</label>
          <select value={tolerance} onChange={(e) => setTolerance(e.target.value)}>
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2</option>
            <option value="lines_5">lines_5</option>
            <option value="whole_step">whole_step</option>
          </select>
          <label>Dot-Plot Class:</label>
          <select value={selectedClass} onChange={(e) => setSelectedClass(e.target.value)}>
            {CLASSES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      {/* 1. Frozen Capability Heatmap */}
      <div className="card" data-testid="capability-heatmap">
        <h3>1. Frozen Capability Heatmap (Pre-Registered)</h3>
        <table>
          <thead><tr><th>Scanner</th>{CLASSES.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>
            {caps.map((sc) => (
              <tr key={sc.name}>
                <td><strong>{sc.name}</strong> ({sc.version})</td>
                {CLASSES.map((c) => {
                  const lvl = sc.capabilities?.[c] || "no";
                  const bg =
                    lvl === "yes"
                      ? "var(--status-ok-bg)"
                      : lvl === "partial"
                      ? "var(--status-warn-bg)"
                      : "var(--bg-surface-subtle)";
                  const fg =
                    lvl === "yes"
                      ? "var(--status-ok-text)"
                      : lvl === "partial"
                      ? "var(--status-warn-text)"
                      : "var(--text-muted)";
                  return <td key={c} style={{ background: bg, color: fg, fontWeight: 600 }}>{lvl}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* 2. Part A Recall Dot Plot with 95% Wilson CIs */}
      <div className="card" data-testid="recall-dot-plot">
        <h3>2. Part A Recall Dot Plot with 95% Wilson CIs ({selectedClass}, {tolerance})</h3>
        {classRecall.length === 0 ? (
          <div className="empty-box">No evaluable scanners for {selectedClass}.</div>
        ) : (
          <svg width="100%" height={classRecall.length * 36 + 30} viewBox={`0 0 640 ${classRecall.length * 36 + 30}`}>
            {[0, 0.25, 0.5, 0.75, 1.0].map((tick) => {
              const x = 160 + tick * 420;
              return (
                <g key={tick}>
                  <line x1={x} y1={10} x2={x} y2={classRecall.length * 36 + 10} stroke="var(--border-subtle)" />
                  <text x={x} y={classRecall.length * 36 + 25} fontSize="11" textAnchor="middle" fill="var(--text-secondary)">
                    {Math.round(tick * 100)}%
                  </text>
                </g>
              );
            })}
            {classRecall.map((r: any, idx: number) => {
              const y = 26 + idx * 36;
              if (r.recall === null || r.recall === undefined) {
                return (
                  <g key={r.scanner_name}>
                    <text x={10} y={y + 4} fontSize="12" fontWeight="600" fill="var(--text-primary)">{r.scanner_name}</text>
                    <text x={165} y={y + 4} fontSize="11" fill="var(--text-muted)">N/A (not evaluable)</text>
                  </g>
                );
              }
              const est = 160 + r.recall * 420;
              const lo = 160 + (r.wilson_95?.lower ?? r.recall) * 420;
              const hi = 160 + (r.wilson_95?.upper ?? r.recall) * 420;
              return (
                <g key={r.scanner_name}>
                  <text x={10} y={y + 4} fontSize="12" fontWeight="600" fill="var(--text-primary)">{r.scanner_name}</text>
                  <line x1={lo} y1={y} x2={hi} y2={y} stroke="var(--accent)" strokeWidth="2.5" />
                  <circle cx={est} cy={y} r="5" fill="var(--accent)" />
                  <text x={590} y={y + 4} fontSize="11" fill="var(--text-secondary)">{r.tp}/{r.denominator}</text>
                </g>
              );
            })}
          </svg>
        )}
      </div>

      {/* 3. Twin Control */}
      <div className="card">
        <h3>3. Part A Safe-Twin Control (Spurious Detections on Clean Twins)</h3>
        <table>
          <thead><tr><th>Scanner</th><th>Class</th><th>Spurious on Twin</th><th>Denominator</th><th>Pass Rate</th></tr></thead>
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
                  <td>{t.scanner_name}</td>
                  <td>{t.weakness_class}</td>
                  <td>{spurious}</td>
                  <td>{t.denominator}</td>
                  <td>{passRate}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* 4. Part A Pairwise Jaccard Overlap & Disagreement Explorer */}
      <div className="card" data-testid="disagreement-explorer">
        <h3>4. Part A Scanner-Disagreement Explorer &amp; Pairwise Jaccard ({tolerance})</h3>
        <div className="filters-row">
          <select value={scannerA} onChange={(e) => setScannerA(e.target.value)}>
            {scannerNames.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <span>vs</span>
          <select value={scannerB} onChange={(e) => setScannerB(e.target.value)}>
            {scannerNames.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <select value={disClass} onChange={(e) => setDisClass(e.target.value)}>
            <option value="">All Classes</option>
            {CLASSES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <span>Total Disagreements: <strong>{disData?.total ?? 0}</strong></span>
        </div>
        {disError && <div className="error-box">{disError}</div>}
        {(disData?.items || []).length === 0 ? (
          <div className="empty-box">No evaluable disagreements for this pair and filter.</div>
        ) : (
          <table>
            <thead>
              <tr><th>Case</th><th>Class / Op</th><th>{scannerA}</th><th>{scannerB}</th><th>Inspect</th></tr>
            </thead>
            <tbody>
              {(disData?.items || []).map((d: any) => (
                <tr key={d.case_id}>
                  <td>#{d.case_id}</td>
                  <td>{d.weakness_class} ({d.operator_id})</td>
                  <td>
                    <code>{d.scanner_a_outcome}</code>{" "}
                    {d.scanner_a_finding_id && (
                      <button className="btn" onClick={() => setModalFindingId(d.scanner_a_finding_id)}>#{d.scanner_a_finding_id}</button>
                    )}
                  </td>
                  <td>
                    <code>{d.scanner_b_outcome}</code>{" "}
                    {d.scanner_b_finding_id && (
                      <button className="btn" onClick={() => setModalFindingId(d.scanner_b_finding_id)}>#{d.scanner_b_finding_id}</button>
                    )}
                  </td>
                  <td><button className="btn btn-primary" onClick={() => onOpenCase(d.case_id)}>Open Case</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        <h4 style={{ marginTop: "16px" }}>Pairwise Jaccard Overlap ({tolerance})</h4>
        <table>
          <thead><tr><th>Scanner A</th><th>Scanner B</th><th>Class</th><th>Intersection</th><th>Union</th><th>Jaccard</th></tr></thead>
          <tbody>
            {jaccardRows.slice(0, 28).map((j: any, idx: number) => {
              const nameA = j.scanner_a ?? scannerNameById[j.scanner_a_id] ?? String(j.scanner_a_id ?? "");
              const nameB = j.scanner_b ?? scannerNameById[j.scanner_b_id] ?? String(j.scanner_b_id ?? "");
              const inter = j.intersection ?? j.intersection_count ?? 0;
              const uni = j.union ?? j.union_count ?? 0;
              return (
                <tr key={`${nameA}-${nameB}-${j.weakness_class ?? idx}`}>
                  <td>{nameA}</td>
                  <td>{nameB}</td>
                  <td>{j.weakness_class ?? "—"}</td>
                  <td>{inter}</td>
                  <td>{uni}</td>
                  <td>{j.jaccard !== null && j.jaccard !== undefined ? Number(j.jaccard).toFixed(4) : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* 5. Runtime Box Plot & Execution Status Stacked Bars */}
      <div className="card" data-testid="runtime-boxplot">
        <h3>5. Part A Runtime Box Plot (ms) &amp; Execution Status Bars</h3>
        {execByScanner.length > 0 && (
          <>
            <svg width="100%" height={execByScanner.length * 34 + 30} viewBox={`0 0 640 ${execByScanner.length * 34 + 30}`}>
              {execByScanner.map((e: any, idx: number) => {
                const y = 22 + idx * 34;
                const scale = (v: number) => 130 + Math.min(1, v / maxP95) * 430;
                const minX = scale(Number(e.runtime_ms?.min || 0));
                const p25X = scale(Number(e.runtime_ms?.p25 || 0));
                const medX = scale(Number(e.runtime_ms?.median || 0));
                const p75X = scale(Number(e.runtime_ms?.p75 || 0));
                const p95X = scale(Number(e.runtime_ms?.p95 || 0));
                return (
                  <g key={e.scanner_name}>
                    <text x={10} y={y + 4} fontSize="12" fontWeight="600" fill="var(--text-primary)">{e.scanner_name}</text>
                    <line x1={minX} y1={y} x2={p95X} y2={y} stroke="var(--text-muted)" strokeWidth="1.5" />
                    <rect x={p25X} y={y - 7} width={Math.max(2, p75X - p25X)} height="14" fill="var(--accent-soft)" stroke="var(--accent)" />
                    <line x1={medX} y1={y - 7} x2={medX} y2={y + 7} stroke="var(--accent)" strokeWidth="2.5" />
                    <text x={570} y={y + 4} fontSize="11" fill="var(--text-secondary)">{e.runtime_ms?.median ?? 0}ms</text>
                  </g>
                );
              })}
            </svg>

            <h4 style={{ marginTop: "14px" }}>Execution Status Stacked Bars</h4>
            <svg width="100%" height={execByScanner.length * 28 + 20} viewBox={`0 0 640 ${execByScanner.length * 28 + 20}`} data-testid="status-bars">
              {execByScanner.map((e: any, idx: number) => {
                const y = 18 + idx * 28;
                const tot = Math.max(1, Number(e.total_executions || 1));
                const wf = Number(e.completed_with_findings || 0);
                const zf = Number(e.completed_zero_findings || 0);
                const err = Number((e.failed || 0) + (e.timed_out || 0));
                const w1 = (wf / tot) * 430;
                const w2 = (zf / tot) * 430;
                const w3 = (err / tot) * 430;
                return (
                  <g key={e.scanner_name}>
                    <text x={10} y={y + 4} fontSize="12" fontWeight="600" fill="var(--text-primary)">{e.scanner_name}</text>
                    <rect x={130} y={y - 7} width={w1} height="14" fill="#16a34a" />
                    <rect x={130 + w1} y={y - 7} width={w2} height="14" fill="var(--text-muted)" />
                    <rect x={130 + w1 + w2} y={y - 7} width={w3} height="14" fill="#dc2626" />
                    <text x={570} y={y + 4} fontSize="11" fill="var(--text-secondary)">{wf}/{zf}/{err}</text>
                  </g>
                );
              })}
            </svg>
          </>
        )}
      </div>

      <FindingModal findingId={modalFindingId} onClose={() => setModalFindingId(null)} />
    </div>
  );
}
