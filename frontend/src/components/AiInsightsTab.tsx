import { useEffect, useState } from "react";

export default function AiInsightsTab() {
  const [status, setStatus] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // 1. Result Narrative
  const [narScope, setNarScope] = useState<"part_a" | "part_b">("part_a");
  const [narTol, setNarTol] = useState("overlap");
  const [narrativeRes, setNarrativeRes] = useState<any>(null);

  // 2. Why did scanner X miss this?
  const [whyCaseId, setWhyCaseId] = useState("1");
  const [whyScannerId, setWhyScannerId] = useState("1");
  const [whyRes, setWhyRes] = useState<any>(null);

  // 3. AI-Assisted Workflow Selection
  const [nlQuery, setNlQuery] = useState("Part B workflows triggered by pull_request_target");
  const [draftedFilterJson, setDraftedFilterJson] = useState<string>("");
  const [filterMeta, setFilterMeta] = useState<any>(null);
  const [executedWorkflows, setExecutedWorkflows] = useState<any>(null);

  // 4. Exploratory Finding Clustering
  const [clusterPart, setClusterPart] = useState<"A" | "B">("B");
  const [clusterRes, setClusterRes] = useState<any>(null);

  // 5. Rule-to-Class Mapping Draft
  const [mapScannerId, setMapScannerId] = useState("1");
  const [mapRuleId, setMapRuleId] = useState("template-injection");
  const [mapDoc, setMapDoc] = useState("Detects untrusted GitHub event context in run steps.");
  const [mapRes, setMapRes] = useState<any>(null);

  const [scanners, setScanners] = useState<any[]>([]);

  useEffect(() => {
    fetch("/api/v1/ai/status")
      .then(async (r) => {
        if (r.ok) setStatus(await r.json());
      })
      .catch(() => {});
    fetch("/api/v1/scanners?limit=50")
      .then(async (r) => {
        if (r.ok) {
          const j = await r.json();
          const items = j.items || [];
          setScanners(items);
          if (items.length > 0) {
            setWhyScannerId(String(items[0].id));
            setMapScannerId(String(items[0].id));
          }
        }
      })
      .catch(() => {});
  }, []);

  async function postJson(url: string, body: any) {
    setErrorMsg(null);
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const j = await res.json();
    if (!res.ok) {
      throw new Error(j?.error?.message || `HTTP ${res.status}`);
    }
    return j;
  }

  async function handleNarrative() {
    try {
      setNarrativeRes(await postJson("/api/v1/ai/narrative", { scope: narScope, tolerance: narTol }));
    } catch (e: any) {
      setErrorMsg(e?.message || "Narrative failed");
    }
  }

  async function handleWhyMissed() {
    try {
      setWhyRes(
        await postJson("/api/v1/ai/why-missed", {
          case_id: Number(whyCaseId),
          scanner_id: Number(whyScannerId),
          tolerance: "overlap",
        })
      );
    } catch (e: any) {
      setErrorMsg(e?.message || "Why-missed failed");
    }
  }

  async function handleDraftFilter() {
    try {
      const j = await postJson("/api/v1/ai/filter", { text: nlQuery });
      setFilterMeta(j);
      setDraftedFilterJson(JSON.stringify(j.filter, null, 2));
      setExecutedWorkflows(null);
    } catch (e: any) {
      setErrorMsg(e?.message || "Filter draft failed");
    }
  }

  async function handleConfirmAndRunFilter() {
    setErrorMsg(null);
    try {
      const f = JSON.parse(draftedFilterJson);
      const res = await fetch("/api/v1/workflows/filter", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(f),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.error?.message || `Workflow filter HTTP ${res.status}`);
      setExecutedWorkflows(j);
    } catch (e: any) {
      setErrorMsg(e?.message || "Invalid edited filter JSON or query failed");
    }
  }

  async function handleCluster() {
    try {
      setClusterRes(await postJson("/api/v1/ai/cluster", { part: clusterPart, limit: 30 }));
    } catch (e: any) {
      setErrorMsg(e?.message || "Clustering failed");
    }
  }

  async function handleMappingDraft() {
    try {
      setMapRes(
        await postJson("/api/v1/ai/mapping-draft", {
          scanner_id: Number(mapScannerId),
          rule_id: mapRuleId,
          rule_documentation: mapDoc,
        })
      );
    } catch (e: any) {
      setErrorMsg(e?.message || "Mapping draft failed");
    }
  }

  return (
    <div>
      <h2>AI Insights (Part C — Optional Advisory Analysis)</h2>

      <div className="caption-banner" data-testid="ai-status-banner">
        <strong>Provider Status:</strong>{" "}
        {status?.message || "Checking optional AI provider configuration..."}{" "}
        | AI never scans, scores, ranks scanners, or modifies ground-truth labels.
      </div>

      {errorMsg && (
        <div className="error-box" role="alert" data-testid="ai-error-box">
          {errorMsg}
        </div>
      )}

      {/* 1. Result Narrative */}
      <div className="card" data-testid="ai-narrative-card">
        <h3>1. Result Narrative (with Mandatory Number Checker)</h3>
        <div className="filters-row">
          <select value={narScope} onChange={(e) => setNarScope(e.target.value as "part_a" | "part_b")}>
            <option value="part_a">Part A Benchmark</option>
            <option value="part_b">Part B Corpus</option>
          </select>
          <select value={narTol} onChange={(e) => setNarTol(e.target.value)}>
            <option value="overlap">overlap</option>
            <option value="lines_2">lines_2</option>
            <option value="lines_5">lines_5</option>
            <option value="whole_step">whole_step</option>
          </select>
          <button className="btn btn-primary" onClick={handleNarrative} data-testid="ai-narrative-btn">
            Generate Narrative
          </button>
        </div>
        {narrativeRes && (
          <div data-testid="ai-narrative-result">
            <span className="chip">{narrativeRes.label}</span>{" "}
            <span>Number Check: <strong>{String(narrativeRes.number_check?.passed)}</strong> ({narrativeRes.number_check?.checked_count} numbers verified)</span>
            <p style={{ whiteSpace: "pre-wrap" }}>{narrativeRes.narrative}</p>
            <small>Call #{narrativeRes.call_id} | Evidence: <code>{JSON.stringify(narrativeRes.evidence_refs)}</code></small>
          </div>
        )}
      </div>

      {/* 2. Why did scanner X miss this? */}
      <div className="card" data-testid="ai-why-missed-card">
        <h3>2. &ldquo;Why did scanner X miss this?&rdquo;</h3>
        <div className="filters-row">
          <input value={whyCaseId} onChange={(e) => setWhyCaseId(e.target.value)} placeholder="Case ID..." style={{ width: "100px" }} />
          <select value={whyScannerId} onChange={(e) => setWhyScannerId(e.target.value)}>
            {scanners.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.version})</option>)}
          </select>
          <button className="btn btn-primary" onClick={handleWhyMissed} data-testid="ai-why-missed-btn">
            Analyze Case Result
          </button>
        </div>
        {whyRes && (
          <div data-testid="ai-why-missed-result">
            <span className="chip">{whyRes.label}</span>{" "}
            <span>Execution: <code>{whyRes.execution_status}</code> | Match: <code>{whyRes.match_outcome ?? "N/A"}</code> | Detection Miss: <strong>{String(whyRes.is_detection_miss)}</strong></span>
            <p><strong>Hypothesis:</strong> {whyRes.hypothesis}</p>
            <p><strong>Uncertainties:</strong> {whyRes.uncertainties}</p>
            <p><strong>Limitations:</strong> {whyRes.limitations}</p>
            <div className="code-block">{whyRes.diff || "(no diff available)"}</div>
          </div>
        )}
      </div>

      {/* 3. AI-Assisted Workflow Selection */}
      <div className="card" data-testid="ai-filter-card">
        <h3>3. AI-Assisted Workflow Selection (&sect;23.3 Closed Schema)</h3>
        <div className="filters-row">
          <input style={{ minWidth: "min(100%, 260px)", width: "100%", flex: 1 }} value={nlQuery} onChange={(e) => setNlQuery(e.target.value)} data-testid="ai-filter-input" />
          <button className="btn btn-primary" onClick={handleDraftFilter} data-testid="ai-filter-draft-btn">
            Draft Structured Filter
          </button>
        </div>
        {filterMeta && (
          <div data-testid="ai-filter-draft-result">
            <p><span className="chip">{filterMeta.label}</span> Inspect or edit JSON before executing:</p>
            <textarea
              rows={8}
              style={{ width: "100%", fontFamily: "monospace", padding: "8px" }}
              value={draftedFilterJson}
              onChange={(e) => setDraftedFilterJson(e.target.value)}
              data-testid="ai-filter-json"
            />
            <button className="btn btn-primary" style={{ marginTop: "8px" }} onClick={handleConfirmAndRunFilter} data-testid="ai-filter-confirm-btn">
              Confirm &amp; Execute Deterministic SQL Query
            </button>
          </div>
        )}
        {executedWorkflows && (
          <div style={{ marginTop: "10px" }} data-testid="ai-filter-exec-result">
            <strong>Matched Workflows:</strong> {executedWorkflows.total} (showing {executedWorkflows.items?.length || 0})
          </div>
        )}
      </div>

      {/* 4. Exploratory Finding Clustering */}
      <div className="card" data-testid="ai-cluster-card">
        <h3>4. Exploratory Finding Clustering</h3>
        <div className="filters-row">
          <select value={clusterPart} onChange={(e) => setClusterPart(e.target.value as "A" | "B")}>
            <option value="B">Part B Corpus Findings</option>
            <option value="A">Part A Findings</option>
          </select>
          <button className="btn btn-primary" onClick={handleCluster} data-testid="ai-cluster-btn">
            Cluster Findings
          </button>
        </div>
        {clusterRes && (
          <div data-testid="ai-cluster-result">
            <span className="chip">{clusterRes.label}</span>{" "}
            <small>
              Part {clusterRes.part || clusterPart}
              {clusterRes.experiment_id != null ? ` | Experiment #${clusterRes.experiment_id}` : ""}
              {Array.isArray(clusterRes.unassigned_finding_ids) && clusterRes.unassigned_finding_ids.length > 0
                ? ` | Unassigned: ${clusterRes.unassigned_finding_ids.length}`
                : ""}
              {" | Exploratory grouping only (not ground truth)"}
            </small>
            {(clusterRes.clusters || []).map((cl: any, idx: number) => {
              const validIds: number[] = Array.from(
                new Set<number>(
                  (cl.finding_ids || []).filter(
                    (id: any) => typeof id === "number" && Boolean(clusterRes.findings_by_id?.[id])
                  )
                )
              );
              return (
                <div key={idx} style={{ marginTop: "8px", padding: "8px", border: "1px solid var(--border-subtle)", borderRadius: "6px" }}>
                  <strong>{cl.cluster_name}</strong> ({validIds.length} findings) — {cl.description}
                  {validIds.length > 0 && (
                    <div>
                      <small>Finding IDs: {validIds.join(", ")}</small>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 5. Rule-to-Class Mapping Draft */}
      <div className="card" data-testid="ai-mapping-card">
        <h3>5. Rule-to-Class Mapping Draft (Human Verification Required)</h3>
        <div className="filters-row">
          <select value={mapScannerId} onChange={(e) => setMapScannerId(e.target.value)}>
            {scanners.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.version})</option>)}
          </select>
          <input value={mapRuleId} onChange={(e) => setMapRuleId(e.target.value)} placeholder="Rule ID..." />
          <input value={mapDoc} onChange={(e) => setMapDoc(e.target.value)} placeholder="Rule documentation..." style={{ flex: 1 }} />
          <button className="btn btn-primary" onClick={handleMappingDraft} data-testid="ai-mapping-btn">
            Draft Mapping
          </button>
        </div>
        {mapRes && (
          <div data-testid="ai-mapping-result">
            <span className="chip">{mapRes.label}</span>{" "}
            <span>Suggested Class: <code>{mapRes.suggested_class ?? "none"}</code> | Human Verification Required: <strong>{String(mapRes.human_verification_required)}</strong></span>
            <p>{mapRes.reasoning}</p>
          </div>
        )}
      </div>
    </div>
  );
}
