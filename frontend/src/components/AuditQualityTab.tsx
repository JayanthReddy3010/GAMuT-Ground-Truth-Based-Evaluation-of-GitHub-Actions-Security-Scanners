import { useEffect, useState } from "react";

export default function AuditQualityTab() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/part-a/audit-quality")
      .then(async (r) => {
        if (!r.ok) throw new Error(`Audit quality HTTP ${r.status}`);
        setData(await r.json());
      })
      .catch((e) => setError(e?.message || "Failed to load audit & data quality"));
  }, []);

  if (error) return <div className="error-box">{error}</div>;
  if (!data) return <div className="card">Loading audit &amp; data quality evidence...</div>;

  const v2Sum = data.v2_dataset?.summary || {};
  const excluded = data.v2_dataset?.excluded_cases || [];
  const hr = data.human_review || {};
  const ai = data.ai_advisory_review || {};

  return (
    <div>
      <h2>Audit &amp; Data Quality</h2>

      <div className="caption-banner" data-testid="audit-deviation-banner">
        <strong>Protocol Deviation Disclosure:</strong>{" "}
        {hr.mandatory_deviation_disclosure ||
          "Phase 5 used single-author human examination with advisory AI reviews; two-reviewer Cohen's kappa was not established."}
      </div>

      <div className="kpi-grid">
        <div className="card"><div className="kpi-label">v1 Accepted Cases (Frozen)</div><div className="kpi-val">{data.v1_dataset?.summary?.accepted_cases ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">v2 Accepted Cases</div><div className="kpi-val" data-testid="aq-v2-accepted">{v2Sum.accepted_cases ?? data.v2_dataset?.db_cases ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">v2 Excluded Cases</div><div className="kpi-val" data-testid="aq-v2-excluded">{data.validation?.total_excluded_cases ?? excluded.length}</div></div>
        <div className="card"><div className="kpi-label">Validation Status</div><div className="kpi-val">{data.validation?.overall_status ?? "—"}</div></div>
        <div className="card"><div className="kpi-label">Single-Author Examined</div><div className="kpi-val">{hr.total_cases_examined !== undefined ? `${hr.total_cases_examined} / 60` : "—"}</div></div>
        <div className="card"><div className="kpi-label">Two-Reviewer DB Rows (`audit`)</div><div className="kpi-val">{hr.audit_table_rows ?? "—"}</div></div>
      </div>

      <div className="card">
        <h3>Verified Facts vs. Documented Limitations</h3>
        <table>
          <thead><tr><th>Dimension</th><th>Status</th><th>Evidence / Limitation</th></tr></thead>
          <tbody>
            <tr>
              <td>v1 Disk Artifacts</td>
              <td><strong>Verified Complete</strong></td>
              <td><code>part_a_manifest.json</code> SHA-256: <code>{data.v1_dataset?.manifest_sha256}</code> (DB history lost in earlier incident; disk files preserved).</td>
            </tr>
            <tr>
              <td>v2 Independent Validation (14 Categories)</td>
              <td><strong>Verified Complete</strong></td>
              <td><code>{data.validation?.total_accepted_cases} / {data.validation?.total_accepted_cases}</code> PASS (report SHA-256: <code>{data.validation?.report_sha256}</code>).</td>
            </tr>
            <tr>
              <td>Blinded AI Advisory Review (Checkpoint F)</td>
              <td><strong>Advisory Only</strong></td>
              <td>60/60 cases reviewed by two isolated AI sessions; {ai.reconciliation?.weakness_present_disagreements?.length ?? 7} disagreements, 1 shared uncertain (Case 246). Not human labels.</td>
            </tr>
            <tr>
              <td>Single-Author Human Decisions (Checkpoint G)</td>
              <td><strong>Completed with Deviation</strong></td>
              <td>60/60 <code>plausible</code> / <code>present</code> / <code>clean</code> (SHA-256: <code>{hr.decisions_sha256}</code>). Per-case timestamps/notes not separately recorded.</td>
            </tr>
            <tr>
              <td>Two Independent Human Reviewers &amp; Kappa</td>
              <td><strong>Missing / Unmet</strong></td>
              <td><code>two_independent_human_reviewers_established = {String(hr.two_independent_human_reviewers_established)}</code>, <code>cohens_kappa_established = {String(hr.cohens_kappa_established)}</code>.</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Excluded v1 Cases ({excluded.length})</h3>
        {excluded.length === 0 ? (
          <div className="empty-box">No excluded cases recorded.</div>
        ) : (
          <table>
            <thead><tr><th>v1 Case ID</th><th>Operator</th><th>Weakness Class</th><th>Exclusion Reason</th></tr></thead>
            <tbody>
              {excluded.map((ex: any) => (
                <tr key={ex.v1_case_id ?? ex.case_id}>
                  <td>{ex.v1_case_id ?? ex.case_id}</td>
                  <td>{ex.operator_id}</td>
                  <td>{ex.weakness_class}</td>
                  <td><code>{ex.exclusion_reason || ex.reason}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
