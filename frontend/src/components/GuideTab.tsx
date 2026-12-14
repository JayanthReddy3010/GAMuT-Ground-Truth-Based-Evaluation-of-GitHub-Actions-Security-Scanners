import { useEffect, useState } from "react";

interface GuideTabProps {
  onOpenExampleCase: (caseId: number) => void;
}

const GLOSSARY: { term: string; def: string }[] = [
  { term: "Hardened Base", def: "Permissively licensed or synthetic workflow cleaned of pre-existing weaknesses before controlled mutation." },
  { term: "Mutant", def: "Workflow with a single, independently validated weakness seeded by one of the 14 mutation operators." },
  { term: "Safe Twin", def: "Control workflow that removes the seeded weakness at the target region without introducing a new weakness of the same class." },
  { term: "Differential Twin Control", def: "A case counts as correct_detection only if the scanner matches the mutant and does NOT match either the hardened base or safe twin." },
  { term: "Wilson 95% CI", def: "Score confidence interval for binomial recall proportions, avoiding boundary collapse near 0% or 100%." },
  { term: "Cluster Bootstrap", def: "Resampling by base workflow_id (B=1,000, seed=42) to account for correlation among mutants from the same workflow." },
  { term: "Tolerance", def: "Line-matching window: overlap (exact region), lines_2 (±2), lines_5 (±5), or whole_step (enclosing YAML step)." },
];

const STATUS_LEGEND: { status: string; meaning: string }[] = [
  { status: "completed_with_findings", meaning: "Scanner finished cleanly and reported ≥1 finding." },
  { status: "completed_zero_findings", meaning: "Scanner finished cleanly with 0 findings (only valid when exit code & output shape confirm success)." },
  { status: "unsupported", meaning: "Scanner capability for this weakness class is 'no' in the frozen capability table." },
  { status: "skipped", meaning: "Skipped intentionally (e.g. unresolved dependency or policy exclusion)." },
  { status: "failed", meaning: "Scanner crashed, returned error exit code, or produced malformed output — never treated as zero findings." },
  { status: "timed_out", meaning: "Scanner exceeded its hard timeout limit." },
  { status: "incomplete", meaning: "Worker interrupted before completion; eligible for safe recovery." },
];

export default function GuideTab({ onOpenExampleCase }: GuideTabProps) {
  const [summary, setSummary] = useState<any>(null);
  const [caps, setCaps] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      fetch("/api/v1/part-a/guide-summary"),
      fetch("/api/v1/corpus/capabilities"),
    ])
      .then(async ([gRes, cRes]) => {
        if (!gRes.ok) throw new Error(`Guide summary HTTP ${gRes.status}`);
        if (!cRes.ok) throw new Error(`Capabilities HTTP ${cRes.status}`);
        setSummary(await gRes.json());
        const cJson = await cRes.json();
        setCaps(cJson.scanners || []);
      })
      .catch((e) => setError(e?.message || "Failed to load guide data"));
  }, []);

  return (
    <div>
      <h2>Guide — How GAMuT Evaluates GitHub Actions Scanners</h2>
      {error && <div className="error-box">{error}</div>}

      <div className="card" data-testid="guide-story">
        <h3>What GAMuT Is</h3>
        <p>
          GAMuT is a controlled, ground-truth benchmark and corpus comparison platform that evaluates eight pinned GitHub Actions security scanners using hardened bases, single-weakness mutants, and safe-twin controls.
        </p>
      </div>

      <div className="card">
        <h3>Five-Step Pipeline: Pick → Break → Scan → Match → Score</h3>
        <div className="kpi-grid">
          <div className="card"><strong>1. Pick</strong><div style={{ fontSize: "0.86rem", marginTop: "4px" }}>Select permissively licensed real &amp; synthetic base workflows, deduplicated by normalised YAML hash.</div></div>
          <div className="card"><strong>2. Break</strong><div style={{ fontSize: "0.86rem", marginTop: "4px" }}>Apply 14 deterministic operators to produce a mutant and a clean safe twin, verified by independent validators.</div></div>
          <div className="card"><strong>3. Scan</strong><div style={{ fontSize: "0.86rem", marginTop: "4px" }}>Run 8 pinned Docker scanners offline with read-only mounts and preserve hashed raw outputs.</div></div>
          <div className="card"><strong>4. Match</strong><div style={{ fontSize: "0.86rem", marginTop: "4px" }}>Match findings by class, normalised path, and line tolerance, enforcing differential twin control.</div></div>
          <div className="card"><strong>5. Score</strong><div style={{ fontSize: "0.86rem", marginTop: "4px" }}>Report per-class recall with Wilson &amp; cluster-bootstrap CIs, twin control, Jaccard overlap, and reliability.</div></div>
        </div>
      </div>

      <div className="card">
        <h3>Guided Tour on Stored Experiment</h3>
        {summary?.experiment ? (
          <div>
            <p>
              <strong>Stored Experiment #{summary.experiment.id}</strong> (created{" "}
              <code>{summary.experiment.created_at}</code>, manifest{" "}
              <code>{summary.experiment.manifest_hash.slice(0, 12)}...</code>):{" "}
              <strong>{summary.workflow_count}</strong> base workflows,{" "}
              <strong>{summary.accepted_case_count}</strong> accepted Part A v2 cases,{" "}
              <strong>{summary.scanner_versions?.length || 0}</strong> pinned scanners.
            </p>
            {summary.example_case_id && (
              <button
                className="btn btn-primary"
                data-testid="guided-tour-example-btn"
                onClick={() => onOpenExampleCase(summary.example_case_id)}
              >
                Example: Inspect Stored Case #{summary.example_case_id} in Part A
              </button>
            )}
          </div>
        ) : (
          <div className="empty-box">No stored benchmark experiment found.</div>
        )}
      </div>

      <div className="card">
        <h3>Glossary</h3>
        <table>
          <thead><tr><th>Term</th><th>Definition</th></tr></thead>
          <tbody>
            {GLOSSARY.map((g) => (
              <tr key={g.term}><td title={g.def}><strong>{g.term}</strong></td><td>{g.def}</td></tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Execution Status Legend</h3>
        <table>
          <thead><tr><th>Status</th><th>Meaning</th></tr></thead>
          <tbody>
            {STATUS_LEGEND.map((s) => (
              <tr key={s.status}><td><code>{s.status}</code></td><td>{s.meaning}</td></tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Frozen Scanner Capability Table</h3>
        <table>
          <thead><tr><th>Scanner</th><th>Version</th><th>injection</th><th>excessive_permissions</th><th>unpinned_dependencies</th><th>privileged_triggers</th><th>secrets_exposure</th></tr></thead>
          <tbody>
            {caps.map((sc) => (
              <tr key={sc.name}>
                <td><strong>{sc.name}</strong></td>
                <td>{sc.version}</td>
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

      <div className="card">
        <h3>Limitations &amp; Threats to Validity (§22)</h3>
        <ul>
          <li>Seeded weaknesses are controlled mutations, not naturally occurring vulnerabilities.</li>
          <li>Results apply only to the pinned scanner versions and default configurations in <code>scanners.lock</code>.</li>
          <li>Mutants derived from the same base workflow are correlated (addressed via cluster bootstrap).</li>
          <li>Phase 5 ground-truth audit used single-author human examination with advisory AI reviews; two-reviewer Cohen&apos;s kappa was not established.</li>
          <li>External reusable workflow callees (e.g. Case 108 / 122 / 246) are not fetched or analysed (§25.3).</li>
          <li>Part B corpus scans report native findings without ground truth and never represent accuracy or recall.</li>
        </ul>
      </div>
    </div>
  );
}
