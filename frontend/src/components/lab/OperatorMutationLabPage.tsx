import { useState } from "react";
import { UnifiedDiffViewer, YamlSourceViewer } from "../YamlCompareViewer";
import { LabExecutionSection, LabWorkflowSelector, parseJsonSafe } from "./LabShared";

export default function OperatorMutationLabPage() {
  const [selectedWf, setSelectedWf] = useState<any>(null);
  const [operators, setOperators] = useState<any[]>([]);
  const [selectedOp, setSelectedOp] = useState("");
  const [targets, setTargets] = useState<any[]>([]);
  const [selectedTarget, setSelectedTarget] = useState("");
  const [preview, setPreview] = useState<any>(null);
  const [originalYaml, setOriginalYaml] = useState("");
  const [variantTab, setVariantTab] = useState<"original" | "hardened" | "mutant" | "twin">("mutant");
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [experimentId, setExperimentId] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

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
    setErrorMsg(null);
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

  const selectedOpObj = operators.find((o) => o.operator_id === selectedOp);

  return (
    <div className="bm-root" data-testid="lab-operator-page">
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Operator Mutation Lab</h2>
          <p className="bm-subtitle">
            Select a base workflow, configure a deterministic mutation operator and target, inspect diffs and validation checks, and run scanners.
          </p>
        </div>
      </div>

      <div className="caption-banner" data-testid="lab-boundary-banner">
        <strong>Research Scope:</strong> Single case, illustrative, not a statistic. Interactive experiments are stored with{" "}
        <code>source=&apos;interactive&apos;</code> and never enter benchmark metrics unless explicitly promoted.
      </div>

      {errorMsg && (
        <div className="error-box" role="alert">
          {errorMsg}
        </div>
      )}

      <LabWorkflowSelector selectedWf={selectedWf} onSelectWorkflow={selectWorkflow} />

      {selectedWf && (
        <section className="bm-card" data-testid="lab-operator-panel">
          <div className="bm-card-head">
            <div>
              <h3>Mutation Operator &amp; Target Configuration</h3>
              <p className="bm-card-desc">
                Choose an eligible mutation operator and AST target for workflow <span className="bm-wf-id">#{selectedWf.id}</span>.
              </p>
            </div>
          </div>

          <div className="bm-filters">
            <select
              className="bm-select"
              aria-label="Select mutation operator"
              value={selectedOp}
              onChange={(e) => selectOperator(e.target.value)}
              data-testid="lab-operator-select"
            >
              <option value="">-- Select Mutation Operator --</option>
              {operators.map((op) => (
                <option key={op.operator_id} value={op.operator_id} disabled={!op.eligible}>
                  {op.operator_id} ({op.weakness_class}) — {op.eligible ? `${op.eligible_target_count} target(s)` : "ineligible"}
                </option>
              ))}
            </select>

            {targets.length > 0 && (
              <select
                className="bm-select"
                aria-label="Select eligible target"
                value={selectedTarget}
                onChange={(e) => runPreview(e.target.value)}
                data-testid="lab-target-select"
              >
                <option value="">-- Select Eligible Target --</option>
                {targets.map((t) => (
                  <option key={t.target_path} value={t.target_path}>
                    {t.target_path} (L{t.line_start}..L{t.line_end})
                  </option>
                ))}
              </select>
            )}
          </div>

          {selectedOpObj?.ineligible_reason && (
            <div className="empty-box" style={{ marginBottom: "10px" }}>
              {selectedOpObj.ineligible_reason}
            </div>
          )}

          {loadingPreview && <div style={{ padding: "10px 0" }}>Generating pure live preview and running validation checks...</div>}

          {preview && (
            <div data-testid="lab-preview-result">
              <div className="dq-mini-stats" style={{ marginBottom: "14px" }}>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Preview Mode</span>
                  <strong>Pure (Nothing Stored)</strong>
                </div>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Weakness Class</span>
                  <strong>{preview.weakness_class}</strong>
                </div>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Target Region</span>
                  <code className="bm-cell-trunc" title={preview.region}>
                    {preview.region}
                  </code>
                </div>
                <div className="dq-mini-stat">
                  <span className="dq-mini-label">Validation Status</span>
                  <strong>{preview.validation?.valid ? "PASS" : "FAIL"}</strong>
                </div>
              </div>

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

              <div style={{ marginTop: "16px" }}>
                <div className="bm-card-head" style={{ marginBottom: "8px" }}>
                  <h4 className="dq-subhead">Variant YAML Content</h4>
                  <div className="nav-tabs" style={{ marginBottom: 0 }}>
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
                    variantTab === "mutant" ? "mutant" : variantTab === "twin" ? "twin" : undefined
                  }
                  downloadName={`lab_${variantTab}.yml`}
                  testId="preview-variant-yaml"
                />
              </div>

              <div style={{ marginTop: "16px" }}>
                <h4 className="dq-subhead">Independent Validation Checks</h4>
                <div className="bm-table-wrap" style={{ marginTop: "8px" }}>
                  <table className="bm-table">
                    <thead>
                      <tr>
                        <th>Check</th>
                        <th>Result</th>
                        <th>Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(preview.validation?.checks || []).map((c: any) => (
                        <tr key={c.name}>
                          <td>
                            <strong>{c.name}</strong>
                          </td>
                          <td>
                            <span className={`sc-cap-badge ${c.passed ? "sc-cap-yes" : "sc-cap-no"}`}>
                              {c.passed ? "PASS" : "FAIL"}
                            </span>
                          </td>
                          <td>{c.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      <LabExecutionSection
        mode="operator"
        canRun={Boolean(selectedWf && selectedOp && selectedTarget)}
        experimentId={experimentId}
        onExperimentStarted={setExperimentId}
        buildRequestBody={(scannerIds) => ({
          source: "interactive",
          workflow_ids: [selectedWf.id],
          scanner_ids: scannerIds,
          case_spec: {
            operator_id: selectedOp,
            target: selectedTarget,
          },
        })}
      />
    </div>
  );
}
