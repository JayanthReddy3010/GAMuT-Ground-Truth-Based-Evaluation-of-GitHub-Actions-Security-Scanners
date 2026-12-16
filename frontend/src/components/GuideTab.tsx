import { useEffect, useMemo, useState } from "react";

interface GuideTabProps {
  onOpenExampleCase: (caseId: number) => void;
}

interface GuideSummaryResponse {
  experiment: {
    id: number;
    name: string;
    status: string;
  };
  workflow_count: number;
  accepted_case_count: number;
  scanner_versions: Record<string, string>;
  example_case_id: number;
}

interface CapabilityScannerItem {
  name: string;
  version: string;
  image_digest: string | null;
  config_hash: string | null;
  capabilities: Record<string, string>;
}

interface CapabilitiesResponse {
  scanners: CapabilityScannerItem[];
}

interface BenchmarkRecallCell {
  scanner_id: number;
  scanner?: string;
  weakness_class?: string;
  vulnerability_class?: string;
  evaluable: boolean;
  tp: number;
  denominator: number;
  recall: number | null;
}

interface ScannerListItem {
  id: number;
  name: string;
  version?: string;
}

interface BenchmarkMetricsResponse {
  execution?: {
    completed?: number;
  };
  recall?: BenchmarkRecallCell[];
}

interface CorpusOverviewResponse {
  experiment_id: number;
  corpus_overview: {
    total_workflows: number;
    eligible_workflows: number;
    excluded_workflows: number;
    unresolved_local_refs_workflows: number;
    repository_count: number;
  };
  scanners:
    | Array<{
        scanner?: string;
        finding_count: number;
      }>
    | Record<string, { finding_count: number }>;
}

const VULN_CLASSES: Array<{ key: string; label: string }> = [
  { key: "injection", label: "Injection" },
  { key: "excessive_permissions", label: "Excessive Permissions" },
  { key: "unpinned_dependencies", label: "Unpinned Dependencies" },
  { key: "privileged_triggers", label: "Privileged Triggers" },
  { key: "secrets_exposure", label: "Secrets Exposure" },
];

const SCANNER_DESCRIPTIONS: Record<string, string> = {
  actionlint: "Static linter for GitHub Actions workflow syntax, expressions, and shellcheck integration.",
  gitleaks: "Secret detector scanning workflow files for hardcoded credentials, API keys, and tokens.",
  octoscan: "Security analyzer focused on GitHub Actions expression injection and dangerous workflow triggers.",
  poutine: "Supply-chain security scanner targeting unpinned actions, injection, and build-pipeline weaknesses.",
  scharf: "CI/CD workflow security rule engine detecting risky permissions, triggers, and injection patterns.",
  scorecard: "OpenSSF Scorecard checks covering token permissions, pinned dependencies, and dangerous workflows.",
  semgrep: "Pattern-based static analysis engine running pinned YAML rules for CI/CD misconfigurations.",
  zizmor: "Dedicated GitHub Actions security auditor covering permissions, triggers, injection, and pinning.",
};

const GLOSSARY: Array<{ term: string; meaning: string }> = [
  {
    term: "Mutated Benchmark Case",
    meaning:
      "A single controlled vulnerability injection (or safe-twin control) derived from a clean baseline workflow with exact ground-truth line spans.",
  },
  {
    term: "Evaluable Recall",
    meaning:
      "Detection rate computed strictly over vulnerability classes a scanner officially supports, paired with Wilson and cluster-bootstrap 95% confidence intervals.",
  },
  {
    term: "Safe Twin",
    meaning:
      "A non-vulnerable counterpart matched to a vulnerable case to measure false-positive resistance on benign workflow patterns.",
  },
  {
    term: "Unresolved Local Reference",
    meaning:
      "A real-world corpus workflow referencing a local action or reusable workflow outside the single-file snapshot.",
  },
  {
    term: "Jaccard Agreement",
    meaning:
      "Pairwise overlap ratio of workflows flagged by two scanners on the real-world corpus, measuring alert agreement without ground truth.",
  },
  {
    term: "Advisory AI Triage",
    meaning:
      "Optional LLM-assisted explanation, clustering, and filter drafting strictly separated from deterministic benchmark scoring.",
  },
];

const STATUS_LEGEND: Array<{ status: string; meaning: string }> = [
  { status: "completed", meaning: "Scanner finished cleanly (exit code 0 or expected findings exit code) and output was parsed." },
  { status: "completed_empty", meaning: "Scanner finished cleanly with zero findings reported for that workflow." },
  { status: "unsupported", meaning: "Scanner skipped or excluded for a class outside its documented capability scope." },
  { status: "timed_out", meaning: "Container exceeded its configured wall-clock execution budget and was terminated." },
  { status: "failed", meaning: "Container exited unexpectedly or returned unparseable output." },
];

export default function GuideTab({ onOpenExampleCase }: GuideTabProps) {
  const [summary, setSummary] = useState<GuideSummaryResponse | null>(null);
  const [capabilities, setCapabilities] = useState<CapabilitiesResponse | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkMetricsResponse | null>(null);
  const [corpus, setCorpus] = useState<CorpusOverviewResponse | null>(null);
  const [scannerRecords, setScannerRecords] = useState<ScannerListItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError(null);

    Promise.allSettled([
      fetch("/api/v1/part-a/guide-summary").then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))),
      fetch("/api/v1/corpus/capabilities").then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))),
      fetch("/api/v1/metrics/benchmark?tolerance=overlap&replicates=200").then((r) =>
        r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))
      ),
      fetch("/api/v1/corpus/overview").then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))),
      fetch("/api/v1/scanners?limit=50").then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))),
    ]).then(([sumRes, capRes, benchRes, corpRes, scanRes]) => {
      if (!active) return;
      if (sumRes.status === "fulfilled") setSummary(sumRes.value);
      if (capRes.status === "fulfilled") setCapabilities(capRes.value);
      if (benchRes.status === "fulfilled") setBenchmark(benchRes.value);
      if (corpRes.status === "fulfilled") setCorpus(corpRes.value);
      if (scanRes.status === "fulfilled") {
        const scanItems = Array.isArray(scanRes.value) ? scanRes.value : scanRes.value?.items;
        if (Array.isArray(scanItems)) {
          setScannerRecords(scanItems);
        }
      }

      if (
        sumRes.status === "rejected" &&
        capRes.status === "rejected" &&
        benchRes.status === "rejected" &&
        corpRes.status === "rejected"
      ) {
        setLoadError("Unable to reach the GAMuT backend API. Start the FastAPI server to load live metrics.");
      }
      setLoading(false);
    });

    return () => {
      active = false;
    };
  }, []);

  const corpusTotalFindings = useMemo(() => {
    if (!corpus?.scanners) return null;
    const items = Array.isArray(corpus.scanners)
      ? corpus.scanners
      : Object.values(corpus.scanners);
    return items.reduce((acc, s) => acc + (Number(s?.finding_count) || 0), 0);
  }, [corpus]);

  const scannerNameById = useMemo(() => {
    const map = new Map<number, string>();
    for (const s of scannerRecords) {
      if (typeof s.id === "number" && s.name) {
        map.set(s.id, s.name);
      }
    }
    return map;
  }, [scannerRecords]);

  const scannerRecallSummary = useMemo(() => {
    const cells = benchmark?.recall ?? [];
    const byScanner = new Map<string, { tp: number; denom: number }>();
    for (const c of cells) {
      if (!c.evaluable || c.denominator <= 0) continue;
      const name = c.scanner || scannerNameById.get(c.scanner_id) || `scanner-${c.scanner_id}`;
      const cur = byScanner.get(name) ?? { tp: 0, denom: 0 };
      cur.tp += c.tp;
      cur.denom += c.denominator;
      byScanner.set(name, cur);
    }
    return Array.from(byScanner.entries())
      .map(([scanner, { tp, denom }]) => ({
        scanner,
        tp,
        denom,
        pct: denom > 0 ? Math.round((tp / denom) * 1000) / 10 : 0,
      }))
      .sort((a, b) => b.pct - a.pct);
  }, [benchmark, scannerNameById]);

  const scannerList = useMemo<CapabilityScannerItem[]>(() => {
    if (capabilities?.scanners?.length) return capabilities.scanners;
    if (summary?.scanner_versions) {
      return Object.entries(summary.scanner_versions).map(([name, version]) => ({
        name,
        version,
        image_digest: null,
        config_hash: null,
        capabilities: {},
      }));
    }
    return [];
  }, [capabilities, summary]);

  const exampleCaseId = summary?.example_case_id ?? 49;

  return (
    <div className="ov-root" data-testid="guide-story">
      {/* Page Header Row (Single CTA, zero duplicate theme toggle) */}
      <section className="ov-page-header" aria-label="Project Identity">
        <div className="ov-hero-brand">
          <svg
            width={38}
            height={38}
            viewBox="0 0 36 36"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
            className="ov-brand-svg"
          >
            <rect x="2" y="2" width="32" height="32" rx="8" fill="#0f1d35" />
            <path
              d="M18 7.5L26 11.2V17.4C26 22.7 22.6 26.9 18 28.5C13.4 26.9 10 22.7 10 17.4V11.2L18 7.5Z"
              stroke="#38bdf8"
              strokeWidth="2.1"
              strokeLinejoin="round"
            />
            <path
              d="M14.5 18.2L17 20.6L21.8 15.6"
              stroke="#34d399"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <div>
            <h2 className="ov-hero-title">GAMuT — GitHub Actions Mutation Testing</h2>
            <p className="ov-hero-subtitle">
              Workflow Security Evaluation &amp; Static Analyzer Benchmarking Platform
            </p>
          </div>
        </div>
        <div className="ov-hero-actions">
          <button
            type="button"
            className="ov-cta-btn"
            data-testid="guided-tour-example-btn"
            onClick={() => onOpenExampleCase(exampleCaseId)}
          >
            Inspect Example Case #{exampleCaseId}
          </button>
        </div>
      </section>

      <section className="ov-summary-strip" aria-label="Platform Summary">
        <p className="ov-hero-desc">
          GAMuT evaluates static security scanners for GitHub Actions workflows by combining controlled
          ground-truth mutation benchmarking with reproducible scanning across a licence-verified open-source
          corpus. All scanners run offline inside pinned Docker containers with full provenance and execution auditing.
        </p>
        {loadError && (
          <p className="status-warning" role="alert" style={{ marginTop: 10, marginBottom: 0 }}>
            {loadError}
          </p>
        )}
      </section>

      {/* 4-Column Meridian-Style KPI Cards */}
      <section aria-label="Key Project Metrics">
        <div className="ov-kpi-grid">
          <article className="ov-kpi-card">
            <div className="ov-kpi-top">
              <span className="ov-kpi-label">Controlled Benchmark</span>
              <span className="ov-kpi-icon" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M9 11l3 3L22 4" />
                  <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
                </svg>
              </span>
            </div>
            <div className="ov-kpi-value">
              {summary ? summary.accepted_case_count.toLocaleString() : "—"}
              <span className="ov-kpi-unit">cases</span>
            </div>
            <div className="ov-kpi-foot">
              <span className="ov-kpi-pill">
                {summary ? `${summary.workflow_count} baseline workflows` : loading ? "Syncing" : "Unavailable"}
              </span>
              <span className="ov-kpi-desc">Verified ground-truth spans</span>
            </div>
          </article>

          <article className="ov-kpi-card">
            <div className="ov-kpi-top">
              <span className="ov-kpi-label">Benchmark Executions</span>
              <span className="ov-kpi-icon" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="4" width="18" height="16" rx="2" />
                  <path d="M7 10h10M7 14h6" />
                </svg>
              </span>
            </div>
            <div className="ov-kpi-value">
              {benchmark?.execution?.completed != null ? benchmark.execution.completed.toLocaleString() : "—"}
              <span className="ov-kpi-unit">runs</span>
            </div>
            <div className="ov-kpi-foot">
              <span className="ov-kpi-pill">{scannerList.length || 8} pinned scanners</span>
              <span className="ov-kpi-desc">Offline container isolation</span>
            </div>
          </article>

          <article className="ov-kpi-card">
            <div className="ov-kpi-top">
              <span className="ov-kpi-label">Real-World Corpus</span>
              <span className="ov-kpi-icon" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <ellipse cx="12" cy="5" rx="9" ry="3" />
                  <path d="M3 5v14c0 1.66 4.03 3 9 3s9-1.34 9-3V5" />
                  <path d="M3 12c0 1.66 4.03 3 9 3s9-1.34 9-3" />
                </svg>
              </span>
            </div>
            <div className="ov-kpi-value">
              {corpus?.corpus_overview ? corpus.corpus_overview.eligible_workflows.toLocaleString() : "—"}
              <span className="ov-kpi-unit">
                / {corpus?.corpus_overview ? corpus.corpus_overview.total_workflows.toLocaleString() : "—"}
              </span>
            </div>
            <div className="ov-kpi-foot">
              <span className="ov-kpi-pill">
                {corpus?.corpus_overview ? `${corpus.corpus_overview.repository_count} repositories` : "—"}
              </span>
              <span className="ov-kpi-desc">
                {corpus?.corpus_overview?.unresolved_local_refs_workflows ?? "—"} unresolved local refs
              </span>
            </div>
            {corpus?.corpus_overview && corpus.corpus_overview.total_workflows > 0 && (
              <div className="ov-kpi-progress" aria-hidden="true">
                <div
                  className="ov-kpi-progress-fill"
                  style={{
                    width: `${Math.min(
                      100,
                      Math.round((corpus.corpus_overview.eligible_workflows / corpus.corpus_overview.total_workflows) * 100)
                    )}%`,
                  }}
                />
              </div>
            )}
          </article>

          <article className="ov-kpi-card">
            <div className="ov-kpi-top">
              <span className="ov-kpi-label">Corpus Native Findings</span>
              <span className="ov-kpi-icon" aria-hidden="true">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                </svg>
              </span>
            </div>
            <div className="ov-kpi-value">
              {corpusTotalFindings != null ? corpusTotalFindings.toLocaleString() : "—"}
              <span className="ov-kpi-unit">alerts</span>
            </div>
            <div className="ov-kpi-foot">
              <span className="ov-kpi-pill">SARIF / JSON</span>
              <span className="ov-kpi-desc">Provenance-linked outputs</span>
            </div>
          </article>
        </div>
      </section>

      {/* Meridian-Style Two-Column Analytical Split */}
      <section className="ov-split-grid" aria-label="Recall and Methodology Split">
        <div className="ov-section-card">
          <div className="ov-section-head">
            <h3>Controlled Benchmark Evaluable Recall</h3>
            <span className="ov-section-tag">Overlap Tolerance</span>
          </div>
          <p className="muted" style={{ margin: "0 0 12px", fontSize: "0.8rem" }}>
            Aggregated strictly across each scanner&apos;s supported vulnerability classes. Unsupported classes are
            excluded from the denominator rather than penalized as false negatives.
          </p>
          {scannerRecallSummary.length > 0 ? (
            <div>
              {scannerRecallSummary.map((row) => (
                <div key={row.scanner} className="ov-bar-row">
                  <span style={{ fontWeight: 600, color: "var(--ov-navy)" }}>{row.scanner}</span>
                  <div className="ov-bar-track" aria-label={`${row.scanner} evaluable recall ${row.pct}%`}>
                    <div className="ov-bar-fill" style={{ width: `${Math.min(100, Math.max(0, row.pct))}%` }} />
                  </div>
                  <span className="mono" style={{ textAlign: "right", fontSize: "0.78rem" }}>
                    {row.pct.toFixed(1)}% ({row.tp}/{row.denom})
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted" style={{ margin: 0, fontSize: "0.84rem" }}>
              {loading ? "Loading benchmark recall metrics..." : "Benchmark recall metrics unavailable."}
            </p>
          )}
        </div>

        <div className="ov-section-card">
          <div className="ov-section-head">
            <h3>Why GAMuT Exists &amp; Methodology</h3>
            <span className="ov-section-tag">Evaluation Rigor</span>
          </div>
          <div className="ov-stack-list">
            <div className="ov-arch-item">
              <h4>Controlled Mutation Ground Truth</h4>
              <p>
                Clean baseline workflows receive targeted vulnerability injections and safe-twin controls, producing
                exact line spans with Wilson 95% and cluster-bootstrap confidence intervals.
              </p>
            </div>
            <div className="ov-arch-item">
              <h4>Real-World Signal &amp; Agreement</h4>
              <p>
                Pinned scanners execute on open-source workflows to measure alert volume, execution reliability, and
                pairwise Jaccard overlap without fabricating unverified precision or F1.
              </p>
            </div>
            <div className="ov-arch-item">
              <h4>Interactive Lab &amp; Advisory Triage</h4>
              <p>
                Supports isolated custom workflow edits, queued worker execution, and optional advisory AI explanations
                strictly separated from deterministic scoring.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Pinned Security Scanners */}
      <section className="ov-section-card" aria-label="Security Scanner Overview">
        <div className="ov-section-head">
          <h3>Pinned Security Scanners ({scannerList.length || 8})</h3>
          <span className="ov-section-tag">Offline Docker Containers (--network=none)</span>
        </div>

        <div className="ov-scanner-grid">
          {scannerList.map((sc) => (
            <article key={sc.name} className="ov-scanner-card">
              <div className="ov-scanner-top">
                <span className="ov-scanner-name">{sc.name}</span>
                <span className="ov-version-pill">v{sc.version}</span>
              </div>
              <p className="ov-kpi-desc" style={{ margin: 0 }}>
                {SCANNER_DESCRIPTIONS[sc.name] ?? "Static security analyzer for GitHub Actions workflows."}
              </p>
              <div className="ov-badge-row">
                {VULN_CLASSES.map((vc) => {
                  const status = sc.capabilities?.[vc.key];
                  if (status === "yes") {
                    return (
                      <span key={vc.key} className="ov-badge-yes" title={`${vc.label}: supported`}>
                        {vc.label}
                      </span>
                    );
                  }
                  if (status === "partial") {
                    return (
                      <span key={vc.key} className="ov-badge-partial" title={`${vc.label}: partial support`}>
                        {vc.label} (Partial)
                      </span>
                    );
                  }
                  return null;
                })}
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* Vulnerability Class Capability Matrix (Enterprise Table) */}
      {scannerList.length > 0 && (
        <section className="ov-section-card" aria-label="Vulnerability Class Capability Matrix">
          <div className="ov-section-head">
            <h3>Vulnerability Class Capability Matrix</h3>
            <span className="ov-section-tag">Supported Evaluation Scope</span>
          </div>
          <div className="ov-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Scanner</th>
                  {VULN_CLASSES.map((vc) => (
                    <th key={vc.key}>{vc.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {scannerList.map((sc) => (
                  <tr key={sc.name}>
                    <td>
                      <strong>{sc.name}</strong> <span className="muted mono">v{sc.version}</span>
                    </td>
                    {VULN_CLASSES.map((vc) => {
                      const val = sc.capabilities?.[vc.key] ?? "no";
                      const cls =
                        val === "yes" ? "ov-cap-yes" : val === "partial" ? "ov-cap-partial" : "ov-cap-no";
                      return (
                        <td key={vc.key} className={cls}>
                          {val === "yes" ? "Supported" : val === "partial" ? "Partial" : "Unsupported"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Project Architecture & Technology Stack */}
      <section className="ov-section-card" aria-label="Project Architecture and Technologies">
        <div className="ov-section-head">
          <h3>Architecture &amp; Technology Stack</h3>
          <span className="ov-section-tag">Reproducible Engineering</span>
        </div>
        <div className="ov-arch-grid">
          <div className="ov-arch-item">
            <h4>Backend API &amp; Evaluation Engine</h4>
            <p>Python 3.13, FastAPI, Pydantic v2, and deterministic SARIF/JSON normalization pipelines.</p>
          </div>
          <div className="ov-arch-item">
            <h4>Relational Storage &amp; Migrations</h4>
            <p>PostgreSQL 16 with SQLAlchemy 2.0, Alembic migrations, and immutable ground-truth tracking.</p>
          </div>
          <div className="ov-arch-item">
            <h4>Frontend Dashboard</h4>
            <p>React 18.3, TypeScript 5.6, and Vite 5.4 with dual light/dark enterprise themes.</p>
          </div>
          <div className="ov-arch-item">
            <h4>Isolated Scanner Sandbox</h4>
            <p>Pinned Docker images executed with network disabled (--network=none) and read-only workflow mounts.</p>
          </div>
          <div className="ov-arch-item">
            <h4>Background Job Execution</h4>
            <p>PostgreSQL SKIP LOCKED job queue with automatic background worker dispatch and status tracking.</p>
          </div>
          <div className="ov-arch-item">
            <h4>Verification &amp; Quality Gates</h4>
            <p>Pytest test suites, Ruff linting, TypeScript type-checking, and Playwright end-to-end browser tests.</p>
          </div>
        </div>
      </section>

      {/* Limitations, Transparency, Glossary & Status Legend */}
      <section className="ov-section-card" aria-label="About This Project">
        <div className="ov-section-head">
          <h3>Limitations &amp; Methodological Transparency</h3>
          <span className="ov-section-tag">Research Disclosures</span>
        </div>
        <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.6, fontSize: "0.85rem", color: "var(--text-secondary)" }}>
          <li>
            <strong>Purpose:</strong> Measure static security scanner effectiveness on GitHub Actions workflows using
            reproducible mutations and pinned container execution.
          </li>
          <li>
            <strong>Ground-Truth Integrity:</strong> Benchmark metrics are computed only over accepted cases with
            verified mutation spans and explicit scanner capability boundaries.
          </li>
          <li>
            <strong>No Fabricated Precision/F1:</strong> Because real-world corpus workflows lack exhaustive ground-truth
            negative labels, precision and F1 are intentionally withheld on corpus views.
          </li>
          <li>
            <strong>Advisory Review Separation:</strong> AI-assisted triage and sampled finding reviews are stored as
            advisory metadata and never alter deterministic scanner recall metrics.
          </li>
          <li>
            <strong>No Human Inter-Rater Kappa:</strong> Independent multi-reviewer human Cohen&apos;s kappa was not
            conducted on the real-world corpus; advisory AI triage is disclosed transparently.
          </li>
          <li>
            <strong>Historical Span Disclosure:</strong> Twenty-five early trigger-mutation cases retain legacy
            multi-hunk line spans from initial data generation and are documented alongside current metrics.
          </li>
          <li>
            <strong>Context Boundaries:</strong> Corpus workflows referencing external local actions or reusable
            workflows are flagged explicitly as unresolved local references.
          </li>
          <li>
            <strong>Offline Reproducibility:</strong> All eight scanner containers execute offline with pinned digests,
            preventing drift from upstream rule updates during evaluation runs.
          </li>
          <li>
            <strong>Deferred Scope:</strong> Automated formatting-robustness stress suites and continuous live
            repository monitoring remain deferred beyond the current release.
          </li>
          <li>
            <strong>Interactive Exploration:</strong> Use the navigation tabs to inspect individual benchmark cases,
            scanner comparisons, corpus alerts, custom lab uploads, and advisory AI insights.
          </li>
        </ul>

        <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 8 }}>
          <details>
            <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: "0.88rem", color: "var(--ov-navy)" }}>
              Glossary of Terms ({GLOSSARY.length})
            </summary>
            <dl style={{ margin: "10px 0 0", display: "grid", gap: 8 }}>
              {GLOSSARY.map((item) => (
                <div key={item.term}>
                  <dt style={{ fontWeight: 700, fontSize: "0.84rem", color: "var(--ov-navy)" }}>{item.term}</dt>
                  <dd style={{ margin: "2px 0 0", fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                    {item.meaning}
                  </dd>
                </div>
              ))}
            </dl>
          </details>

          <details>
            <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: "0.88rem", color: "var(--ov-navy)" }}>
              Execution Status Legend ({STATUS_LEGEND.length})
            </summary>
            <ul style={{ margin: "10px 0 0", paddingLeft: 18, fontSize: "0.82rem", color: "var(--text-secondary)" }}>
              {STATUS_LEGEND.map((item) => (
                <li key={item.status} style={{ marginBottom: 4 }}>
                  <code className="mono">{item.status}</code>: {item.meaning}
                </li>
              ))}
            </ul>
          </details>
        </div>
      </section>
    </div>
  );
}
