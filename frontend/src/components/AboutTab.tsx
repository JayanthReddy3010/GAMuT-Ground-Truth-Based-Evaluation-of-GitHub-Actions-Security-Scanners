import { useEffect, useState } from "react";

interface ReproManifest {
  reproducibility_note?: string;
  scanners?: Array<{
    name: string;
    version: string;
    image_digest?: string;
    config_hash?: string;
    adapter_version?: string;
  }>;
  experiment?: { id?: number; source?: string; manifest_hash?: string; created_at?: string };
  alembic_revisions?: string[];
  artifact_hashes?: Record<string, any>;
  metric_configuration?: {
    tolerances?: string[];
    bootstrap_replicates?: number;
    bootstrap_seed?: number;
    wilson_z?: number;
  };
}

export default function AboutTab() {
  const [manifest, setManifest] = useState<ReproManifest | null>(null);
  const [manifestErr, setManifestErr] = useState<string | null>(null);
  const [showManifestRaw, setShowManifestRaw] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/v1/part-a/reproducibility-manifest")
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d) => {
        if (!cancelled) setManifest(d);
      })
      .catch((e) => {
        if (!cancelled) setManifestErr(e?.message || "Failed to load reproducibility manifest");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const scanners = manifest?.scanners || [];
  const metricCfg = manifest?.metric_configuration || {};
  const artifactHashes = manifest?.artifact_hashes || {};

  return (
    <div className="bm-root" data-testid="about-project-page">
      {/* A. Project Overview */}
      <div className="bm-header">
        <div>
          <h2 className="bm-title">About GAMuT</h2>
          <p className="bm-subtitle">
            GitHub Actions Mutation &amp; Tool-Evaluation Platform — reproducible security-scanner benchmarking and real-world workflow analysis.
          </p>
        </div>
      </div>

      <section className="bm-card" data-testid="about-overview-card">
        <div className="bm-card-head">
          <div>
            <h3>Project Overview</h3>
            <p className="bm-card-desc">
              Controlled ground-truth evaluation combined with observational real-world corpus scanning.
            </p>
          </div>
        </div>
        <p style={{ margin: "0 0 12px", lineHeight: 1.6 }}>
          <strong>GAMuT</strong> evaluates static security scanners targeting GitHub Actions workflows. Because native
          scanner alerts on open-source repositories lack exhaustive ground truth, GAMuT pairs deterministic AST
          weakness injection and near-identical safe-twin controls with container-pinned execution across eight
          static analysis tools, while keeping controlled benchmark recall strictly separated from real-world corpus
          observations.
        </p>

        <div className="bm-kpi-grid">
          <div className="bm-kpi-card">
            <div className="bm-kpi-label">Benchmark Workflows</div>
            <div className="bm-kpi-val">57</div>
            <div className="dq-kpi-sub">37 real MIT/Apache-2.0 · 20 synthetic</div>
          </div>
          <div className="bm-kpi-card">
            <div className="bm-kpi-label">Accepted Benchmark Cases</div>
            <div className="bm-kpi-val">300</div>
            <div className="dq-kpi-sub">14 operators · 5 weakness classes</div>
          </div>
          <div className="bm-kpi-card">
            <div className="bm-kpi-label">Corpus Eligible Workflows</div>
            <div className="bm-kpi-val">650</div>
            <div className="dq-kpi-sub">30 repos · 11 orgs · no ground truth</div>
          </div>
          <div className="bm-kpi-card">
            <div className="bm-kpi-label">Corpus Native Findings</div>
            <div className="bm-kpi-val">10,158</div>
            <div className="dq-kpi-sub">Across 8 pinned scanners</div>
          </div>
          <div className="bm-kpi-card">
            <div className="bm-kpi-label">Pinned Scanners</div>
            <div className="bm-kpi-val">{scanners.length || 8}</div>
            <div className="dq-kpi-sub">Offline Docker (--network=none)</div>
          </div>
        </div>
      </section>

      {/* B. Research Approach */}
      <section className="bm-card" data-testid="about-approach-card">
        <div className="bm-card-head">
          <div>
            <h3>Research Approach</h3>
            <p className="bm-card-desc">
              Three distinct tracks with strict methodological boundaries.
            </p>
          </div>
        </div>
        <div className="about-three-col">
          <div className="dq-version-box">
            <div className="dq-version-head">
              <strong>Controlled Ground-Truth Evaluation</strong>
              <span className="bm-pill">Benchmark</span>
            </div>
            <div className="dq-version-meta">
              Deterministically hardens 57 base workflows, injects 14 seeded weakness operators alongside
              near-identical safe twins (300 accepted triplets), and measures differential detection across four line/step
              tolerances.
            </div>
          </div>
          <div className="dq-version-box">
            <div className="dq-version-head">
              <strong>Real-World Corpus Observation</strong>
              <span className="bm-pill bm-pill-muted">No Ground Truth</span>
            </div>
            <div className="dq-version-meta">
              Scans 650 eligible MIT/Apache-2.0 workflows at pinned commit SHAs to measure native finding volume, class
              coverage, pairwise Jaccard agreement, and execution reliability without claiming recall or accuracy.
            </div>
          </div>
          <div className="dq-version-box">
            <div className="dq-version-head">
              <strong>AI-Assisted Advisory Analysis</strong>
              <span className="bm-pill bm-pill-muted">Advisory Only</span>
            </div>
            <div className="dq-version-meta">
              Provides optional narratives with a deterministic number checker, miss hypotheses, closed-schema filter
              drafts, exploratory clustering, and mapping drafts — never scoring or modifying ground truth.
            </div>
          </div>
        </div>
      </section>

      {/* C. Evaluation Methodology & E. System Architecture */}
      <div className="dq-two-col">
        <section className="bm-card" data-testid="about-methodology-card">
          <div className="bm-card-head">
            <div>
              <h3>Evaluation Methodology</h3>
              <p className="bm-card-desc">Controlled benchmark pipeline from workflow hardening to interval estimation.</p>
            </div>
          </div>
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Stage</th>
                  <th>Implementation</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>Weakness Classes</strong></td>
                  <td>5 classes: <code>injection</code>, <code>excessive_permissions</code>, <code>unpinned_dependencies</code>, <code>privileged_triggers</code>, <code>secrets_exposure</code>.</td>
                </tr>
                <tr>
                  <td><strong>Mutation &amp; Safe Twins</strong></td>
                  <td>14 deterministic AST operators create a vulnerable mutant and a paired non-vulnerable safe twin from each hardened base.</td>
                </tr>
                <tr>
                  <td><strong>Automated Validation</strong></td>
                  <td>14-category validator verifies safe YAML, GitHub schema, trigger context, exact diffs, and semantic predicates (300/300 PASS).</td>
                </tr>
                <tr>
                  <td><strong>Differential Matching</strong></td>
                  <td>Evaluates findings across <code>overlap</code>, <code>lines_2</code>, <code>lines_5</code>, and <code>whole_step</code> tolerances with unsupported cells excluded as N/A.</td>
                </tr>
                <tr>
                  <td><strong>Statistical Intervals</strong></td>
                  <td>Wilson 95% score intervals (z={metricCfg.wilson_z ?? 1.96}) and cluster-bootstrap ({metricCfg.bootstrap_replicates ?? 1000} replicates, seed {metricCfg.bootstrap_seed ?? 42}).</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section className="bm-card" data-testid="about-architecture-card">
          <div className="bm-card-head">
            <div>
              <h3>System Architecture &amp; Stack</h3>
              <p className="bm-card-desc">Implemented components and verified runtime stack.</p>
            </div>
          </div>
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Layer</th>
                  <th>Technology &amp; Role</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>Mutation &amp; Validation</strong></td>
                  <td>Python 3.13 deterministic AST/YAML mutators, safe-YAML parser, and JSON-schema validator.</td>
                </tr>
                <tr>
                  <td><strong>Scanner Sandbox</strong></td>
                  <td>Offline Docker containers (<code>--network=none</code>, read-only mounts, resource limits, pinned digests).</td>
                </tr>
                <tr>
                  <td><strong>Storage</strong></td>
                  <td>PostgreSQL 16 with SQLAlchemy 2.0 and Alembic migrations storing workflows, cases, executions, findings, and matches.</td>
                </tr>
                <tr>
                  <td><strong>Backend API</strong></td>
                  <td>FastAPI service exposing benchmark metrics, corpus explorer, lab workflows, and optional AI endpoints.</td>
                </tr>
                <tr>
                  <td><strong>Frontend</strong></td>
                  <td>React 18, TypeScript, and Vite 5 single-page dashboard with light/dark theme support.</td>
                </tr>
                <tr>
                  <td><strong>AI Service (Optional)</strong></td>
                  <td>Configurable Gemini / Ollama / OpenAI-compatible provider with secret redaction, rate limits, and audit logging.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {/* D. Scanner Ecosystem */}
      <section className="bm-card" data-testid="about-scanners-card">
        <div className="bm-card-head">
          <div>
            <h3>Scanner Ecosystem ({scanners.length || 8} Pinned Scanners)</h3>
            <p className="bm-card-desc">
              Container-pinned static analyzers; 18 of 40 scanner-by-class cells are unsupported in the capability matrix and excluded as N/A rather than counted as false negatives.
            </p>
          </div>
        </div>
        {scanners.length === 0 ? (
          <div className="empty-box">
            {manifestErr ? `Unable to load scanner manifest (${manifestErr}).` : "Loading pinned scanner metadata..."}
          </div>
        ) : (
          <div className="bm-table-wrap">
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
                {scanners.map((s) => (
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
        )}
      </section>

      {/* H. Research Limitations and Disclosures */}
      <section className="bm-card" data-testid="about-limitations-card">
        <div className="bm-card-head">
          <div>
            <h3>Research Limitations &amp; Honest Disclosures</h3>
            <p className="bm-card-desc">
              Methodological boundaries and pending validation requirements.
            </p>
          </div>
        </div>
        <div className="caption-banner" style={{ marginBottom: "12px" }}>
          <strong>Interpretation Boundary:</strong> AI-assisted advisory reviews are never human ground truth, human consensus, or human-validated precision.
        </div>
        <div className="bm-table-wrap">
          <table className="bm-table">
            <thead>
              <tr>
                <th>Area</th>
                <th>Status / Limitation</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Benchmark Human Review</strong></td>
                <td>Independent human reviewers were unavailable; 60 sampled cases underwent two-model blinded AI advisory review plus single-author examination. Human Cohen&apos;s kappa was not established.</td>
              </tr>
              <tr>
                <td><strong>Corpus Human Precision</strong></td>
                <td>Independent human finding labels remain <code>0</code>, so human-validated corpus precision and kappa are not estimable. An advisory Gemini sample covered 180 findings (99 completed, 81 failed).</td>
              </tr>
              <tr>
                <td><strong>Corpus Local Context</strong></td>
                <td>Of 650 eligible corpus workflows retrieved from the 388-repository catalogue, 159 workflows have unresolved local references or unsupported constructs flagged transparently.</td>
              </tr>
              <tr>
                <td><strong>Historical Trigger Spans</strong></td>
                <td>25 historical privilege-trigger benchmark cases retain legacy multi-hunk spans for baseline immutability; SQL trigger parity is verified in the isolated test database.</td>
              </tr>
              <tr>
                <td><strong>Deferred Scope</strong></td>
                <td>Robustness variant evaluation, additional weakness classes, LLM baseline comparisons, and continuous repository monitoring remain deferred.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      {/* I. Reproducibility & References */}
      <section className="bm-card" data-testid="about-repro-card">
        <div className="bm-card-head">
          <div>
            <h3>Reproducibility &amp; References</h3>
            <p className="bm-card-desc">
              Live snapshot from <code>/api/v1/part-a/reproducibility-manifest</code>
              {manifest?.experiment ? ` · Experiment #${manifest.experiment.id} (${manifest.experiment.source})` : ""}.
            </p>
          </div>
          {manifest && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setShowManifestRaw((v) => !v)}
              data-testid="toggle-repro-manifest-btn"
            >
              {showManifestRaw ? "Hide Raw Manifest" : "Inspect Manifest JSON"}
            </button>
          )}
        </div>
        {manifestErr && <div className="error-box">{manifestErr}</div>}
        {manifest?.reproducibility_note && (
          <p className="muted" style={{ margin: "0 0 10px", fontSize: "0.84rem" }}>
            {manifest.reproducibility_note}
          </p>
        )}
        {Object.keys(artifactHashes).length > 0 && (
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Artifact</th>
                  <th>Recorded SHA-256</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(artifactHashes)
                  .filter(([, val]) => typeof val === "string")
                  .map(([name, sha]) => (
                    <tr key={name}>
                      <td>
                        <span className="bm-wf-id">{name}</span>
                      </td>
                      <td>
                        <span className="bm-wf-id bm-cell-trunc" title={String(sha)}>
                          {String(sha)}
                        </span>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
        {manifest && showManifestRaw && (
          <pre
            className="yaml-lines"
            style={{
              marginTop: "12px",
              padding: "12px",
              background: "var(--bm-subsurface)",
              border: "1px solid var(--bm-border)",
              borderRadius: "10px",
            }}
          >
            {JSON.stringify(manifest, null, 2)}
          </pre>
        )}
      </section>
    </div>
  );
}
