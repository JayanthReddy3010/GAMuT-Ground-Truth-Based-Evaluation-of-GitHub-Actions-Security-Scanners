import { useEffect, useState } from "react";

export default function V1VsV2Tab() {
  const [tolerance, setTolerance] = useState("overlap");
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`/api/v1/part-a/v1-vs-v2?tolerance=${encodeURIComponent(tolerance)}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`v1-vs-v2 HTTP ${r.status}`);
        setData(await r.json());
      })
      .catch((e) => setError(e?.message || "Failed to load v1 vs v2 comparison"));
  }, [tolerance]);

  if (error) return <div className="error-box">{error}</div>;
  if (!data) return <div className="card">Loading v1 vs v2 comparison...</div>;

  const vers = data.versions || {};
  const v1BaseMap = new Map<string, any>();
  const v1CorrMap = new Map<string, any>();
  const v2EMap = new Map<string, any>();
  const v2E2Map = new Map<string, any>();

  for (const r of vers.v1_baseline?.recall || []) v1BaseMap.set(`${r.scanner_name}::${r.weakness_class}`, r);
  for (const r of vers.v1_path_corrected?.recall || []) v1CorrMap.set(`${r.scanner_name}::${r.weakness_class}`, r);
  for (const r of vers.v2_e?.recall || []) v2EMap.set(`${r.scanner_name}::${r.weakness_class}`, r);
  for (const r of vers.v2_e2?.recall || []) v2E2Map.set(`${r.scanner_name}::${r.weakness_class}`, r);

  const keys = Array.from(new Set([...v1BaseMap.keys(), ...v2E2Map.keys()])).sort();
  const evaluableKeys = keys.filter((k) => v2E2Map.get(k)?.evaluable || v1BaseMap.get(k)?.evaluable);

  function fmt(r: any) {
    if (!r || !r.evaluable || r.recall === null || r.recall === undefined) return "N/A";
    const pct = (r.recall * 100).toFixed(1);
    const lo = r.wilson_95?.lower !== null && r.wilson_95?.lower !== undefined ? (r.wilson_95.lower * 100).toFixed(1) : "—";
    const hi = r.wilson_95?.upper !== null && r.wilson_95?.upper !== undefined ? (r.wilson_95.upper * 100).toFixed(1) : "—";
    return `${pct}% (${r.tp}/${r.denominator}) [${lo}%, ${hi}%]`;
  }

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
        <h2 style={{ margin: 0 }}>v1 vs v2 Benchmark Comparison</h2>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <label>Tolerance:</label>
          <select value={tolerance} onChange={(e) => setTolerance(e.target.value)}>
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2</option>
            <option value="lines_5">lines_5</option>
            <option value="whole_step">whole_step</option>
          </select>
        </div>
      </div>

      <div className="caption-banner" data-testid="v1-v2-note">
        {data.comparability_note}
      </div>

      <div className="kpi-grid">
        <div className="card"><div className="kpi-label">v1 Baseline</div><div className="kpi-val">{vers.v1_baseline ? `${new Set((vers.v1_baseline.recall || []).map((r: any) => r.scanner_name)).size} scanners` : "—"}</div></div>
        <div className="card"><div className="kpi-label">v1 Path-Corrected</div><div className="kpi-val">{vers.v1_path_corrected ? `${new Set((vers.v1_path_corrected.recall || []).map((r: any) => r.scanner_name)).size} scanners` : "—"}</div></div>
        <div className="card"><div className="kpi-label">v2 (E)</div><div className="kpi-val">{vers.v2_e ? `${new Set((vers.v2_e.recall || []).map((r: any) => r.scanner_name)).size} scanners` : "—"}</div></div>
        <div className="card"><div className="kpi-label">v2 (E.2 Authoritative)</div><div className="kpi-val">{vers.v2_e2 ? `${new Set((vers.v2_e2.recall || []).map((r: any) => r.scanner_name)).size} scanners` : "—"}</div></div>
      </div>

      <div className="card">
        <h3>Per-Scanner &amp; Per-Class Recall Comparison ({tolerance})</h3>
        <table>
          <thead>
            <tr>
              <th>Scanner :: Class</th>
              <th>v1 Baseline</th>
              <th>v1 Path-Corrected</th>
              <th>v2 (E)</th>
              <th>v2 (E.2)</th>
            </tr>
          </thead>
          <tbody>
            {evaluableKeys.map((k) => (
              <tr key={k}>
                <td><strong>{k}</strong></td>
                <td>{fmt(v1BaseMap.get(k))}</td>
                <td>{fmt(v1CorrMap.get(k))}</td>
                <td>{fmt(v2EMap.get(k))}</td>
                <td>{fmt(v2E2Map.get(k))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
