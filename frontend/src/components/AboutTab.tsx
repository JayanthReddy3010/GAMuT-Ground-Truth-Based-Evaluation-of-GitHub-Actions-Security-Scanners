import { useEffect, useState } from "react";

interface ReproManifest {
  scanners?: Array<{ name: string; version: string; image_digest?: string }>;
  experiment?: { id?: number; name?: string };
  protected_artifacts?: Record<string, string>;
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

  return (
    <div data-testid="about-project-page">
      <div className="card">
        <h2>About GAMuT</h2>
        <p>
          <strong>GAMuT</strong> is a controlled security-scanner evaluation and real-world workflow
          analysis platform for GitHub Actions. It measures static workflow security tools using
          reproducible, container-pinned executions and clearly separates controlled ground-truth
          recall from unlabelled real-world corpus telemetry.
        </p>
      </div>

      <div className="grid-2" style={{ marginTop: "14px" }}>
        <div className="card">
          <h3>Objectives &amp; Evaluation Process</h3>
          <ul>
            <li>
              <strong>Controlled Ground-Truth Benchmark:</strong> Deterministically hardens{" "}
              <code>57</code> permissive-licensed base workflows, injects <code>14</code> seeded
              weakness operators alongside near-identical safe twins (<code>300</code> accepted
              triplets), and evaluates differential detection across four tolerances (
              <code>overlap</code>, <code>lines_2</code>, <code>lines_5</code>, and{" "}
              <code>whole_step</code>) with Wilson and cluster-bootstrap 95% intervals.
            </li>
            <li>
              <strong>Real-World Corpus Analysis:</strong> Scans <code>650</code> eligible{" "}
              <code>MIT</code> / <code>Apache-2.0</code> open-source workflows at pinned commit
              SHAs to measure native finding volume, class coverage, pairwise Jaccard agreement, and
              execution reliability — <em>without</em> claiming ground-truth recall or accuracy.
            </li>
            <li>
              <strong>Interactive Lab &amp; Advisory AI Analysis:</strong> Provides safe YAML
              mutation previews, sandboxed workflow uploads, and optional AI-assisted narratives,
              structured SQL filters, and exploratory clustering with deterministic number checks.
            </li>
          </ul>
        </div>

        <div className="card">
          <h3>Technologies &amp; Pinned Scanners</h3>
          <ul>
            <li>
              <strong>Platform Stack:</strong> Python 3.13, FastAPI, SQLAlchemy 2.0, PostgreSQL 16,
              React 18, TypeScript, Vite, and offline Docker containers (<code>--network=none</code>).
            </li>
            <li>
              <strong>Eight Pinned Scanners:</strong> <code>actionlint 1.7.12</code>,{" "}
              <code>gitleaks 8.30.1</code>, <code>octoscan 0.1.7</code>,{" "}
              <code>poutine 1.1.6</code>, <code>scharf 1.4.2</code> (replacing retired{" "}
              <code>frizbee</code>), <code>scorecard 5.7.0</code>,{" "}
              <code>semgrep 1.188.0</code>, and <code>zizmor 1.33.1</code>.
            </li>
            <li>
              <strong>Pre-Registered Capability Table:</strong> <code>18</code> of{" "}
              <code>40</code> scanner-by-class cells are unsupported and excluded as{" "}
              <code>N/A</code> rather than counted as false negatives.
            </li>
          </ul>
        </div>
      </div>

      <div className="card" style={{ marginTop: "14px" }}>
        <h3>Honest Validation Methodology, Deviations &amp; Limitations</h3>
        <div className="caption-banner" style={{ marginBottom: "12px" }}>
          <strong>Important Interpretation Warning:</strong> AI-assisted advisory reviews are{" "}
          <em>never</em> human ground truth, human consensus, or human-validated precision.
        </div>
        <ul>
          <li>
            <strong>Controlled Benchmark Review Deviation:</strong> Independent human reviewers were
            unavailable. Case quality was examined via a two-model blinded AI-assisted advisory
            review plus single-author examination of <code>60</code> sampled cases; human
            inter-reviewer agreement (Cohen&apos;s kappa) was not established.
          </li>
          <li>
            <strong>Corpus Precision Limitation:</strong> Independent human finding labels remain{" "}
            <code>0</code> (<code>finding_label = 0</code>), so human-validated finding precision and
            kappa are not estimable. An owner-approved Gemini advisory sample evaluated{" "}
            <code>180</code> findings (<code>99</code> completed; <code>81</code> failed: 75 HTTP
            429, 5 HTTP 503, 1 timeout) and is strictly advisory.
          </li>
          <li>
            <strong>Corpus Coverage &amp; Unresolved References:</strong> <code>650</code> eligible
            workflows were retrieved from the <code>388</code>-repository reference catalogue (short
            of larger target counts due to unauthenticated GitHub rate limits on <code>320</code>{" "}
            repositories). <code>156</code> valid workflows have unresolved local action references,
            tagged explicitly so missing-context findings are transparent.
          </li>
          <li>
            <strong>Historical Span &amp; Trigger Disclosures:</strong> <code>25</code> historical
            privilege-trigger benchmark cases retain legacy multi-hunk spans (up to 49 lines) for
            baseline immutability; live database SQL trigger parity and upload audit migrations are
            verified in the isolated test database and await separate live-database deployment
            approval.
          </li>
          <li>
            <strong>Deferred &amp; Unverified Scope:</strong> Robustness variant evaluation, extra
            weakness classes, LLM baseline comparisons, and live repository monitoring are deferred.
          </li>
        </ul>
      </div>

      <div className="card" style={{ marginTop: "14px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
          <div>
            <h3>Reproducibility Manifest</h3>
            <p style={{ margin: 0, color: "var(--text-secondary)" }}>
              Live snapshot from <code>/api/v1/part-a/reproducibility-manifest</code>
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
        {manifestErr && <p className="error-text">{manifestErr}</p>}
        {manifest && showManifestRaw && (
          <pre className="yaml-lines" style={{ marginTop: "10px", padding: "10px", background: "var(--bg-code)", borderRadius: "var(--radius-md)" }}>
            {JSON.stringify(manifest, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
}
