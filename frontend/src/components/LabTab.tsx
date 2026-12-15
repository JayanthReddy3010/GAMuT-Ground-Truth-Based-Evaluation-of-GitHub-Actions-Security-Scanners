import { useEffect, useState } from "react";
import { UnifiedDiffViewer, YamlSourceViewer } from "./YamlCompareViewer";

type LabMode = "operator" | "custom_edit" | "upload";
const SLOW_SCANNERS = new Set(["semgrep", "scorecard"]);
const CLASSES = [
  "injection",
  "excessive_permissions",
  "unpinned_dependencies",
  "privileged_triggers",
  "secrets_exposure",
];

export default function LabTab() {
  const [mode, setMode] = useState<LabMode>("operator");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Step 1: Workflow selection & server-side filters
  const [orgFilter, setOrgFilter] = useState("");
  const [repoFilter, setRepoFilter] = useState("");
  const [triggerFilter, setTriggerFilter] = useState("");
  const [sizeFilter, setSizeFilter] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [wfOffset, setWfOffset] = useState(0);
  const [wfData, setWfData] = useState<any>(null);
  const [selectedWf, setSelectedWf] = useState<any>(null);

  // Step 2 & 3: Operator & target discovery
  const [operators, setOperators] = useState<any[]>([]);
  const [selectedOp, setSelectedOp] = useState<string>("");
  const [targets, setTargets] = useState<any[]>([]);
  const [selectedTarget, setSelectedTarget] = useState<string>("");

  // Step 4 & 5: Live pure preview & validation
  const [preview, setPreview] = useState<any>(null);
  const [originalYaml, setOriginalYaml] = useState<string>("");
  const [variantTab, setVariantTab] = useState<"original" | "hardened" | "mutant" | "twin">("mutant");
  const [loadingPreview, setLoadingPreview] = useState(false);

  // Custom free-edit state
  const [customContent, setCustomContent] = useState(
    "name: Custom Lab Edit\non: [pull_request]\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n"
  );
  const [customClass, setCustomClass] = useState("injection");
  const [customRegion, setCustomRegion] = useState("jobs.build.steps[0].run");
  const [customVal, setCustomVal] = useState<any>(null);

  // Upload state
  const [uploadInfo, setUploadInfo] = useState<any>(null);
  const [uploading, setUploading] = useState(false);

  // Step 6: Scanner selection
  const [scanners, setScanners] = useState<any[]>([]);
  const [selectedScannerIds, setSelectedScannerIds] = useState<number[]>([]);
  const [includeSlow, setIncludeSlow] = useState(true);

  // Step 7-10: Experiment execution, polling, results, raw output, promotion
  const [experimentId, setExperimentId] = useState<number | null>(null);
  const [progress, setProgress] = useState<any>(null);
  const [results, setResults] = useState<any>(null);
  const [rawModal, setRawModal] = useState<any>(null);
  const [promoteMsg, setPromoteMsg] = useState<string | null>(null);

  async function loadWorkflows(nextOffset = wfOffset) {
    setErrorMsg(null);
    const params = new URLSearchParams({ limit: "10", offset: String(nextOffset) });
    if (orgFilter) params.set("org", orgFilter);
    if (repoFilter) params.set("repo", repoFilter);
    if (triggerFilter) params.set("trigger", triggerFilter);
    if (sizeFilter) params.set("size", sizeFilter);
    if (classFilter) params.set("class", classFilter);
    if (sourceFilter) params.set("source", sourceFilter);
    try {
      const res = await fetch(`/api/v1/workflows?${params.toString()}`);
      if (!res.ok) throw new Error(`Workflows HTTP ${res.status}`);
      setWfData(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load workflows");
    }
  }

  useEffect(() => {
    loadWorkflows(wfOffset);
  }, [wfOffset]);

  useEffect(() => {
    fetch("/api/v1/scanners?limit=50")
      .then(async (r) => {
        if (!r.ok) return;
        const j = await r.json();
        const items = j.items || [];
        setScanners(items);
        setSelectedScannerIds(items.map((s: any) => s.id));
      })
      .catch(() => {});
  }, []);

  async function selectWorkflow(wf: any) {
    setSelectedWf(wf);
    setSelectedOp("");
    setTargets([]);
    setSelectedTarget("");
    setPreview(null);
    setOriginalYaml("");
    setErrorMsg(null);
    try {
      const [opRes, cntRes] = await Promise.all([
        fetch(`/api/v1/operators?workflow_id=${wf.id}`),
        fetch(`/api/v1/workflows/${wf.id}/content?variant=original`),
      ]);
      if (!opRes.ok) throw new Error(`Operators HTTP ${opRes.status}`);
      const j = await opRes.json();
      setOperators(j.items || []);
      if (cntRes.ok) {
        const cj = await cntRes.json();
        setOriginalYaml(cj.content || "");
      }
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load operators");
    }
  }

  async function selectOperator(opId: string) {
    setSelectedOp(opId);
    setSelectedTarget("");
    setPreview(null);
    if (!selectedWf || !opId) return;
    try {
      const res = await fetch("/api/v1/mutations/targets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workflow_id: selectedWf.id, operator_id: opId }),
      });
      if (!res.ok) throw new Error(`Targets HTTP ${res.status}`);
      const j = await parseJsonSafe(res);
      setTargets(j.targets || []);
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to discover targets");
    }
  }

  async function runPreview(targetPath: string) {
    setSelectedTarget(targetPath);
    if (!selectedWf || !selectedOp || !targetPath) return;
    setLoadingPreview(true);
    setErrorMsg(null);
    try {
      const res = await fetch("/api/v1/mutations/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workflow_id: selectedWf.id,
          operator_id: selectedOp,
          target: targetPath,
        }),
      });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Preview HTTP ${res.status}`);
      setPreview(j);
    } catch (e: any) {
      setErrorMsg(e?.message || "Preview failed");
    } finally {
      setLoadingPreview(false);
    }
  }

  async function runCustomValidate() {
    setErrorMsg(null);
    try {
      const res = await fetch("/api/v1/mutations/validate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          content: customContent,
          expected_class: customClass,
          expected_region: customRegion,
        }),
      });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Validate HTTP ${res.status}`);
      setCustomVal(j);
    } catch (e: any) {
      setErrorMsg(e?.message || "Custom edit validation failed");
    }
  }

  async function handleUploadFile(file: File | null) {
    if (!file) return;
    setUploading(true);
    setErrorMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch("/api/v1/uploads", { method: "POST", body: fd });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Upload HTTP ${res.status}`);
      setUploadInfo(j);
    } catch (e: any) {
      setErrorMsg(e?.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteUpload() {
    if (!uploadInfo?.upload_id) return;
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/uploads/${uploadInfo.upload_id}`, { method: "DELETE" });
      if (!res.ok) {
        const j = await parseJsonSafe(res);
        throw new Error(j?.error?.message || `Delete upload HTTP ${res.status}`);
      }
      setUploadInfo(null);
      setExperimentId(null);
      setProgress(null);
      setResults(null);
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to delete upload");
    }
  }

  function toggleSlowScanners(next: boolean) {
    setIncludeSlow(next);
    const slowIds = new Set(scanners.filter((s) => SLOW_SCANNERS.has(s.name)).map((s) => s.id));
    if (next) {
      setSelectedScannerIds((prev) => Array.from(new Set([...prev, ...slowIds])));
    } else {
      setSelectedScannerIds((prev) => prev.filter((id) => !slowIds.has(id)));
    }
  }

  function toggleScanner(id: number) {
    setSelectedScannerIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  }

  const [submittingRun, setSubmittingRun] = useState(false);
  const [pollingBackedOff, setPollingBackedOff] = useState(false);

  async function parseJsonSafe(res: Response) {
    try {
      return await res.json();
    } catch {
      return {};
    }
  }

  async function refreshProgressAndResults(expId: number): Promise<{ allTerminal: boolean; queuedWithoutWorker: boolean }> {
    try {
      const pRes = await fetch(`/api/v1/experiments/${expId}/progress`);
      if (!pRes.ok) {
        const errJ = await parseJsonSafe(pRes);
        throw new Error(errJ?.error?.message || `Progress HTTP ${pRes.status}`);
      }
      const pJson = await pRes.json();
      setProgress(pJson);
      const rRes = await fetch(`/api/v1/experiments/${expId}/results`);
      if (!rRes.ok) {
        const errJ = await parseJsonSafe(rRes);
        throw new Error(errJ?.error?.message || `Results HTTP ${rRes.status}`);
      }
      setResults(await rRes.json());
      return {
        allTerminal: Boolean(pJson?.all_terminal),
        queuedWithoutWorker: Boolean(pJson?.queued_without_worker),
      };
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to refresh experiment progress");
      return { allTerminal: false, queuedWithoutWorker: false };
    }
  }

  useEffect(() => {
    if (!experimentId) return;
    let cancelled = false;
    let timerId: number | null = null;
    let idleQueuedPolls = 0;
    setPollingBackedOff(false);
    const poll = async () => {
      const st = await refreshProgressAndResults(experimentId);
      if (cancelled) return;
      if (st.allTerminal) {
        setPollingBackedOff(false);
        return;
      }
      let nextDelayMs = 1500;
      if (st.queuedWithoutWorker) {
        idleQueuedPolls += 1;
        if (idleQueuedPolls >= 4) {
          setPollingBackedOff(true);
          nextDelayMs = 5000;
        }
      } else {
        idleQueuedPolls = 0;
        setPollingBackedOff(false);
      }
      timerId = window.setTimeout(() => {
        if (!cancelled) void poll();
      }, nextDelayMs);
    };
    void poll();
    return () => {
      cancelled = true;
      if (timerId !== null) window.clearTimeout(timerId);
    };
  }, [experimentId]);

  async function runExperiment() {
    setErrorMsg(null);
    setPromoteMsg(null);
    if (selectedScannerIds.length === 0) {
      setErrorMsg("Select at least one scanner.");
      return;
    }
    let body: any;
    if (mode === "upload") {
      if (!uploadInfo?.upload_id) {
        setErrorMsg("Upload a valid workflow YAML first.");
        return;
      }
      body = {
        source: "upload",
        upload_id: uploadInfo.upload_id,
        scanner_ids: selectedScannerIds,
        case_spec: {},
      };
    } else if (mode === "custom_edit") {
      if (!selectedWf) {
        setErrorMsg("Select a base workflow first.");
        return;
      }
      body = {
        source: "interactive",
        workflow_ids: [selectedWf.id],
        scanner_ids: selectedScannerIds,
        case_spec: {
          custom_edit: {
            content: customContent,
            expected_class: customClass,
            expected_region: customRegion,
          },
        },
      };
    } else {
      if (!selectedWf || !selectedOp || !selectedTarget) {
        setErrorMsg("Select workflow, operator, and target first.");
        return;
      }
      body = {
        source: "interactive",
        workflow_ids: [selectedWf.id],
        scanner_ids: selectedScannerIds,
        case_spec: {
          operator_id: selectedOp,
          target: selectedTarget,
        },
      };
    }
    setSubmittingRun(true);
    try {
      const res = await fetch("/api/v1/experiments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Create experiment HTTP ${res.status}`);
      setExperimentId(j.experiment_id);
      void refreshProgressAndResults(j.experiment_id);
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to start experiment");
    } finally {
      setSubmittingRun(false);
    }
  }

  async function openRawExecution(executionId: number) {
    try {
      const res = await fetch(`/api/v1/executions/${executionId}/raw`);
      if (!res.ok) throw new Error(`Raw execution HTTP ${res.status}`);
      setRawModal(await res.json());
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to load raw execution");
    }
  }

  async function promoteExperiment() {
    if (!experimentId) return;
    setErrorMsg(null);
    setPromoteMsg(null);
    try {
      const res = await fetch(`/api/v1/experiments/${experimentId}/promote`, { method: "POST" });
      const j = await parseJsonSafe(res);
      if (!res.ok) throw new Error(j?.error?.message || `Promote HTTP ${res.status}`);
      setPromoteMsg(`Promoted Case #${j.case_id} (${j.new_review_status}) and logged to promotion audit log.`);
    } catch (e: any) {
      setErrorMsg(e?.message || "Promotion failed");
    }
  }

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "12px" }}>
        <h2 style={{ margin: 0 }}>Interactive Lab &amp; Secure Workflow Uploads</h2>
        <div className="nav-tabs" style={{ marginBottom: 0 }}>
          <button className={`tab-btn ${mode === "operator" ? "active" : ""}`} onClick={() => setMode("operator")} data-testid="lab-mode-operator">Operator Mutation Lab</button>
          <button className={`tab-btn ${mode === "custom_edit" ? "active" : ""}`} onClick={() => setMode("custom_edit")} data-testid="lab-mode-custom">Custom Free Edit</button>
          <button className={`tab-btn ${mode === "upload" ? "active" : ""}`} onClick={() => setMode("upload")} data-testid="lab-mode-upload">Upload Workflow YAML</button>
        </div>
      </div>

      <div className="caption-banner" data-testid="lab-boundary-banner">
        {mode === "upload"
          ? "Native scanner findings. No ground truth. Do not upload real secrets or tokens; uploaded workflows are never executed and never enter Part A or Part B benchmark metrics."
          : "Single case, illustrative, not a statistic. Interactive experiments are stored with source='interactive' and never enter benchmark metrics unless explicitly promoted."}
      </div>

      {errorMsg && <div className="error-box" role="alert">{errorMsg}</div>}

      {/* Upload Mode */}
      {mode === "upload" && (
        <div className="card" data-testid="lab-upload-card">
          <h3>1. Secure Workflow Upload Sandbox</h3>
          <p className="muted-text">
            Max size: 512 KiB. Safe YAML parser only (no arbitrary tags, max 64 alias tokens). Never executed; scanner containers run offline (<code>--network=none</code>) with read-only mounts.
          </p>
          <input
            type="file"
            accept=".yml,.yaml,text/yaml"
            data-testid="upload-file-input"
            disabled={uploading}
            onChange={(e) => handleUploadFile(e.target.files?.[0] || null)}
          />
          {uploadInfo && (
            <div style={{ marginTop: "10px" }} data-testid="upload-status-box">
              <strong>Upload #{uploadInfo.upload_id}</strong> — <code>{uploadInfo.filename}</code> | Status: <strong>{uploadInfo.status}</strong> | Valid YAML: <strong>{String(uploadInfo.valid)}</strong> | Expires: <code>{uploadInfo.expires_at}</code>
              <div><small>{uploadInfo.warning}</small></div>
              <button className="btn" style={{ marginTop: "8px" }} onClick={handleDeleteUpload} data-testid="delete-upload-btn">Delete Upload</button>
            </div>
          )}
        </div>
      )}

      {/* Step 1: Workflow Selection (for Operator & Custom Edit) */}
      {mode !== "upload" && (
        <div className="card" data-testid="lab-workflow-select">
          <h3>1. Select Existing Workflow (Server-Side Filtered &amp; Paginated)</h3>
          <div className="filters-row">
            <input placeholder="Org..." value={orgFilter} onChange={(e) => setOrgFilter(e.target.value)} />
            <input placeholder="Repo..." value={repoFilter} onChange={(e) => setRepoFilter(e.target.value)} />
            <input placeholder="Trigger..." value={triggerFilter} onChange={(e) => setTriggerFilter(e.target.value)} />
            <select value={sizeFilter} onChange={(e) => setSizeFilter(e.target.value)}>
              <option value="">All Sizes</option>
              <option value="small">small (&le;1 job)</option>
              <option value="medium">medium (2-4 jobs)</option>
              <option value="large">large (&gt;4 jobs)</option>
            </select>
            <select value={classFilter} onChange={(e) => setClassFilter(e.target.value)}>
              <option value="">All Eligible Classes</option>
              {CLASSES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
              <option value="">All Sources</option>
              <option value="real">Real</option>
              <option value="synthetic">Synthetic</option>
              <option value="upload">Upload</option>
            </select>
            <button className="btn btn-primary" onClick={() => { setWfOffset(0); loadWorkflows(0); }}>Filter</button>
          </div>
          {wfData?.items && (
            <>
              <table>
                <thead><tr><th>ID</th><th>Part</th><th>Repo</th><th>Path</th><th>Source</th><th>Triggers</th><th>Eligible Classes</th><th>Action</th></tr></thead>
                <tbody>
                  {wfData.items.map((w: any) => (
                    <tr key={w.id} className={selectedWf?.id === w.id ? "row-selected" : undefined}>
                      <td>{w.id}</td>
                      <td>{w.part}</td>
                      <td>{w.source_repo}</td>
                      <td><code>{w.path}</code></td>
                      <td>{w.source_kind}</td>
                      <td>{(w.triggers || []).join(", ") || "—"}</td>
                      <td>{(w.eligible_classes || []).join(", ") || "—"}</td>
                      <td><button className="btn" onClick={() => selectWorkflow(w)}>Select</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div style={{ display: "flex", justifyContent: "space-between", marginTop: "8px" }}>
                <span>Total: {wfData.total} (Showing {wfOffset + 1}–{Math.min(wfOffset + 10, wfData.total)})</span>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button className="btn" disabled={wfOffset === 0} onClick={() => setWfOffset((o) => Math.max(0, o - 10))}>Previous</button>
                  <button className="btn" disabled={wfOffset + 10 >= wfData.total} onClick={() => setWfOffset((o) => o + 10)}>Next</button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* Step 2-5: Operator Mutation & Live Preview */}
      {mode === "operator" && selectedWf && (
        <div className="card" data-testid="lab-operator-panel">
          <h3>2–5. Choose Operator, Target, Live Preview (Pure) &amp; Validation</h3>
          <div className="filters-row">
            <select value={selectedOp} onChange={(e) => selectOperator(e.target.value)} data-testid="lab-operator-select">
              <option value="">-- Select Mutation Operator --</option>
              {operators.map((op) => (
                <option key={op.operator_id} value={op.operator_id} disabled={!op.eligible}>
                  {op.operator_id} ({op.weakness_class}) — {op.eligible ? `${op.eligible_target_count} target(s)` : "ineligible"}
                </option>
              ))}
            </select>
            {targets.length > 0 && (
              <select value={selectedTarget} onChange={(e) => runPreview(e.target.value)} data-testid="lab-target-select">
                <option value="">-- Select Eligible Target --</option>
                {targets.map((t) => (
                  <option key={t.target_path} value={t.target_path}>{t.target_path} (L{t.line_start}..L{t.line_end})</option>
                ))}
              </select>
            )}
          </div>
          {selectedOp && operators.find((o) => o.operator_id === selectedOp)?.ineligible_reason && (
            <div className="empty-box">{operators.find((o) => o.operator_id === selectedOp)?.ineligible_reason}</div>
          )}
          {loadingPreview && <div>Running pure live preview &amp; independent validators...</div>}
          {preview && (
            <div data-testid="lab-preview-result">
              <p><strong>Pure Preview (Nothing Stored):</strong> Class=<code>{preview.weakness_class}</code> | Region=<code>{preview.region}</code> | Valid=<strong>{String(preview.validation?.valid)}</strong></p>
              <div className="grid-2">
                <UnifiedDiffViewer
                  title="Hardened → Mutant Diff"
                  diffText={preview.diff_hardened_to_mutant || "(no diff)"}
                  kind="mutant"
                  downloadName="lab_hardened_to_mutant.diff"
                />
                <UnifiedDiffViewer
                  title="Mutant → Safe Twin Diff"
                  diffText={preview.diff_mutant_to_twin || "(no diff)"}
                  kind="twin"
                  downloadName="lab_mutant_to_twin.diff"
                />
              </div>
              <h4 style={{ marginTop: "12px" }}>Variant YAML Content</h4>
              <div className="nav-tabs" style={{ marginBottom: "8px" }}>
                {(["original", "hardened", "mutant", "twin"] as const).map((vk) => (
                  <button
                    key={vk}
                    type="button"
                    className={`tab-btn ${variantTab === vk ? "active" : ""}`}
                    onClick={() => setVariantTab(vk)}
                    data-testid={`preview-variant-${vk}`}
                  >
                    {vk}
                  </button>
                ))}
              </div>
              <YamlSourceViewer
                title={`Variant YAML (${variantTab})`}
                yamlText={
                  variantTab === "original"
                    ? originalYaml || "(loading original...)"
                    : variantTab === "hardened"
                    ? preview.hardened_yaml
                    : variantTab === "mutant"
                    ? preview.mutant_yaml
                    : preview.twin_yaml
                }
                diffForHighlights={
                  variantTab === "mutant"
                    ? preview.diff_hardened_to_mutant
                    : variantTab === "twin"
                    ? preview.diff_mutant_to_twin
                    : undefined
                }
                highlightKind={
                  variantTab === "mutant"
                    ? "mutant"
                    : variantTab === "twin"
                    ? "twin"
                    : undefined
                }
                downloadName={`lab_${variantTab}.yml`}
                testId="preview-variant-yaml"
              />
              <h4>Independent Validation Checks</h4>
              <table>
                <thead><tr><th>Check</th><th>Passed</th><th>Reason</th></tr></thead>
                <tbody>
                  {(preview.validation?.checks || []).map((c: any) => (
                    <tr key={c.name}><td>{c.name}</td><td>{String(c.passed)}</td><td>{c.reason}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Custom Free Edit Panel */}
      {mode === "custom_edit" && (
        <div className="card" data-testid="lab-custom-edit-panel">
          <h3>2–5. Custom Free Edit (custom_unvalidated_ground_truth)</h3>
          <div className="filters-row">
            <select value={customClass} onChange={(e) => setCustomClass(e.target.value)}>
              {CLASSES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <input style={{ minWidth: "260px" }} value={customRegion} onChange={(e) => setCustomRegion(e.target.value)} placeholder="Expected region..." />
            <button className="btn btn-primary" onClick={runCustomValidate} data-testid="validate-custom-btn">Validate Free Edit</button>
          </div>
          <textarea
            rows={10}
            style={{ width: "100%", fontFamily: "monospace", padding: "8px" }}
            value={customContent}
            onChange={(e) => setCustomContent(e.target.value)}
            data-testid="custom-edit-textarea"
          />
          {customVal && (
            <div style={{ marginTop: "10px" }} data-testid="custom-val-result">
              <span className="chip">{customVal.ground_truth_status}</span>{" "}
              <strong>Valid YAML/Schema:</strong> {String(customVal.valid)} | <strong>Predicate Matched:</strong> {String(customVal.predicate_matched)} ({customVal.predicate_reason})
            </div>
          )}
        </div>
      )}

      {/* Step 6 & 7: Scanner Selection & Run */}
      <div className="card" data-testid="lab-scanner-select">
        <h3>6–7. Choose Scanners &amp; Run Async Experiment</h3>
        <div style={{ marginBottom: "8px" }}>
          <label style={{ fontWeight: 600 }}>
            <input type="checkbox" checked={includeSlow} onChange={(e) => toggleSlowScanners(e.target.checked)} data-testid="slow-scanners-toggle" />{" "}
            Include slow scanners (semgrep, scorecard)
          </label>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", marginBottom: "12px" }}>
          {scanners.map((s) => (
            <label key={s.id} style={{ border: "1px solid var(--border-strong)", padding: "6px 10px", borderRadius: "6px" }}>
              <input
                type="checkbox"
                checked={selectedScannerIds.includes(s.id)}
                onChange={() => toggleScanner(s.id)}
              />{" "}
              <strong>{s.name}</strong> ({s.version}) {SLOW_SCANNERS.has(s.name) ? "[slow]" : ""}
            </label>
          ))}
        </div>
        <button className="btn btn-primary" disabled={submittingRun} onClick={runExperiment} data-testid="lab-run-btn">
          {submittingRun ? "Submitting..." : "Run Async Scan (POST /api/v1/experiments)"}
        </button>
      </div>

      {/* Step 8-10: Progress, Results, Export, Explicit Promotion */}
      {experimentId !== null && (
        <div className="card" data-testid="lab-results-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
            <h3 style={{ margin: 0 }}>8–10. Experiment #{experimentId} Progress &amp; Results</h3>
            <div style={{ display: "flex", gap: "8px" }}>
              <button className="btn" onClick={() => refreshProgressAndResults(experimentId)}>Refresh</button>
              <a className="btn" href={`/api/v1/experiments/${experimentId}/export?format=json`} download>Export JSON</a>
              <a className="btn" href={`/api/v1/experiments/${experimentId}/export?format=csv`} download>Export CSV</a>
              {mode === "operator" && results?.case_id && (
                <button className="btn" onClick={promoteExperiment} data-testid="promote-exp-btn">Promote Case</button>
              )}
            </div>
          </div>

          <div className="caption-banner" style={{ marginTop: "10px" }}>
            {mode === "upload" || results?.source === "upload"
              ? "Native scanner findings. No ground truth."
              : "Single case, illustrative, not a statistic."}
            {results?.ground_truth_status && <> | Ground-truth status: <code>{results.ground_truth_status}</code></>}
          </div>

          {promoteMsg && <div className="caption-banner banner-ok">{promoteMsg}</div>}

          {progress && (
            <div style={{ marginBottom: "12px" }} data-testid="lab-progress-box">
              <strong>Total Jobs:</strong> {progress.total_jobs} | <strong>Job States:</strong>{" "}
              <code>{JSON.stringify(progress.job_states)}</code> | <strong>Execution Statuses:</strong>{" "}
              <code>{JSON.stringify(progress.execution_statuses)}</code>
              {progress.queued_without_worker && (
                <div
                  className={
                    progress.worker_status && !progress.worker_status.alive
                      ? "error-box"
                      : "caption-banner"
                  }
                  style={{ marginTop: "8px" }}
                  data-testid="lab-worker-hint"
                >
                  {progress.worker_status?.alive ? (
                    <>
                      <strong>Background worker active</strong> (<code>{progress.worker_status.worker_id}</code>): All{" "}
                      {progress.total_jobs} job(s) are queued and will be claimed automatically
                      {pollingBackedOff ? " (auto-polling every 5s)" : ""}.
                    </>
                  ) : progress.worker_status && !progress.worker_status.alive ? (
                    <>
                      <strong>Background worker unavailable</strong>
                      {progress.worker_status.enabled === false
                        ? " (GAMUT_AUTO_WORKER is disabled)"
                        : progress.worker_status.last_error
                          ? `: ${progress.worker_status.last_error}`
                          : ""}
                      . All {progress.total_jobs} job(s) remain queued; auto-polling continues every 5s.
                    </>
                  ) : (
                    <>
                      <strong>Waiting for background worker{pollingBackedOff ? " (polling every 5s)" : ""}:</strong> All{" "}
                      {progress.total_jobs} job(s) are queued and no worker has claimed them yet.
                    </>
                  )}
                </div>
              )}
              {!progress.all_terminal && progress.worker_status?.last_error && !progress.queued_without_worker && (
                <div className="error-box" style={{ marginTop: "8px" }} data-testid="lab-worker-error">
                  <strong>Worker Infrastructure Warning:</strong> {progress.worker_status.last_error}
                </div>
              )}
              {(progress.job_errors || []).length > 0 && (
                <div className="error-box" style={{ marginTop: "8px" }} data-testid="lab-job-errors">
                  <strong>Job Errors:</strong>
                  <ul style={{ margin: "4px 0 0 18px" }}>
                    {(progress.job_errors || []).map((je: any) => (
                      <li key={je.job_id}>Job #{je.job_id} ({je.state}, attempts={je.attempts}): {je.error}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {results?.executions && (
            <table>
              <thead>
                <tr><th>Exec ID</th><th>Scanner</th><th>Variant</th><th>Status</th><th>Runtime (ms)</th><th>Findings</th><th>Error</th><th>Evidence</th></tr>
              </thead>
              <tbody>
                {results.executions.map((ex: any) => (
                  <tr key={ex.execution_id}>
                    <td>#{ex.execution_id}</td>
                    <td><strong>{ex.scanner_name}</strong> ({ex.scanner_version})</td>
                    <td>{ex.variant_kind || "—"}</td>
                    <td><code>{ex.status}</code></td>
                    <td>{ex.runtime_ms}</td>
                    <td>{(ex.findings || []).length}</td>
                    <td><code>{ex.error || "—"}</code></td>
                    <td><button className="btn" onClick={() => openRawExecution(ex.execution_id)}>Raw / Logs</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {(results?.matches || []).length > 0 && (
            <>
              <h4 style={{ marginTop: "14px" }}>Match Outcomes</h4>
              <table>
                <thead><tr><th>Scanner</th><th>Tolerance</th><th>Outcome</th></tr></thead>
                <tbody>
                  {results.matches.map((m: any) => (
                    <tr key={m.id}><td>{m.scanner_name}</td><td>{m.tolerance_used}</td><td><strong>{m.outcome}</strong></td></tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {results?.executions?.some((e: any) => (e.findings || []).length > 0) && (
            <>
              <h4 style={{ marginTop: "14px" }}>Normalised Findings</h4>
              <table>
                <thead><tr><th>Scanner</th><th>Rule</th><th>Class</th><th>File &amp; Lines</th><th>Severity</th><th>Message</th></tr></thead>
                <tbody>
                  {results.executions.flatMap((e: any) =>
                    (e.findings || []).map((f: any) => (
                      <tr key={f.id}>
                        <td>{e.scanner_name}</td>
                        <td><code>{f.rule_id}</code></td>
                        <td>{f.mapped_class || "unmapped"}</td>
                        <td><code>{f.file}</code> L{f.line_start ?? "—"}..L{f.line_end ?? "—"}</td>
                        <td>{f.severity || "—"}</td>
                        <td>{f.message}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}

      {rawModal && (
        <div
          data-testid="lab-raw-modal"
          style={{ position: "fixed", inset: 0, background: "rgba(15,23,42,0.55)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000, padding: "20px" }}
        >
          <div className="card" style={{ maxWidth: "780px", width: "100%", maxHeight: "85vh", overflowY: "auto" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
              <h3 style={{ margin: 0 }}>Execution #{rawModal.execution_id} ({rawModal.scanner_name})</h3>
              <button className="btn" onClick={() => setRawModal(null)}>Close</button>
            </div>
            <p><strong>Status:</strong> <code>{rawModal.status}</code> | <strong>Raw SHA-256:</strong> <code>{rawModal.raw_output_hash || "—"}</code></p>
            {rawModal.error && <div className="error-box">{rawModal.error}</div>}
            <div className="code-block">{JSON.stringify(rawModal.raw_finding_records, null, 2)}</div>
          </div>
        </div>
      )}
    </div>
  );
}
