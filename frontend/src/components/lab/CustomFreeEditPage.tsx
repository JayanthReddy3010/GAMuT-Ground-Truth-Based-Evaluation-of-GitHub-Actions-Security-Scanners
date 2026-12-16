import { useState } from "react";
import { CLASSES, LabExecutionSection, LabWorkflowSelector, parseJsonSafe } from "./LabShared";

const DEFAULT_YAML =
  "name: Custom Lab Edit\non: [pull_request]\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n";

export default function CustomFreeEditPage() {
  const [selectedWf, setSelectedWf] = useState<any>(null);
  const [customContent, setCustomContent] = useState(DEFAULT_YAML);
  const [customClass, setCustomClass] = useState("injection");
  const [customRegion, setCustomRegion] = useState("jobs.build.steps[0].run");
  const [customVal, setCustomVal] = useState<any>(null);
  const [validating, setValidating] = useState(false);
  const [experimentId, setExperimentId] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSelectBaseWorkflow(wf: any) {
    setSelectedWf(wf);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/workflows/${wf.id}/content?variant=original`);
      if (res.ok) {
        const j = await res.json();
        if (j?.content) setCustomContent(j.content);
      }
    } catch {
      // keep current editor text if fetch fails
    }
  }

  async function runCustomValidate() {
    setErrorMsg(null);
    setValidating(true);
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
    } finally {
      setValidating(false);
    }
  }

  return (
    <div className="bm-root" data-testid="lab-custom-page">
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Custom Free Edit</h2>
          <p className="bm-subtitle">
            Edit workflow YAML freely, specify an expected weakness class and target region, validate syntax, and run isolated scanner evaluations.
          </p>
        </div>
      </div>

      <div className="caption-banner" data-testid="lab-boundary-banner">
        <strong>Research Integrity Notice:</strong> Custom, unvalidated ground truth. Custom free edits are excluded from benchmark metrics and do not represent independently established ground truth.
      </div>

      {errorMsg && (
        <div className="error-box" role="alert">
          {errorMsg}
        </div>
      )}

      <section className="bm-card" data-testid="lab-custom-edit-panel">
        <div className="bm-card-head">
          <div>
            <h3>YAML Editor &amp; Expected Weakness Metadata</h3>
            <p className="bm-card-desc">
              Modify the workflow YAML directly, then validate schema and predicate alignment before scanning.
            </p>
          </div>
          <span className="bm-pill bm-pill-muted">Custom, unvalidated ground truth</span>
        </div>

        <div className="dq-editor-grid">
          <div>
            <label
              htmlFor="custom-yaml-editor"
              style={{ display: "block", fontSize: "0.78rem", fontWeight: 700, marginBottom: "6px" }}
            >
              Workflow YAML Content
            </label>
            <textarea
              id="custom-yaml-editor"
              rows={15}
              className="dq-yaml-textarea"
              value={customContent}
              onChange={(e) => setCustomContent(e.target.value)}
              data-testid="custom-edit-textarea"
            />
          </div>

          <div className="dq-editor-side">
            <div>
              <label
                htmlFor="custom-class-select"
                style={{ display: "block", fontSize: "0.78rem", fontWeight: 700, marginBottom: "4px" }}
              >
                Expected Weakness Class
              </label>
              <select
                id="custom-class-select"
                className="bm-select"
                style={{ width: "100%" }}
                value={customClass}
                onChange={(e) => setCustomClass(e.target.value)}
              >
                {CLASSES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="custom-region-input"
                style={{ display: "block", fontSize: "0.78rem", fontWeight: 700, marginBottom: "4px" }}
              >
                Expected Location / Region
              </label>
              <input
                id="custom-region-input"
                className="bm-input"
                style={{ width: "100%" }}
                value={customRegion}
                onChange={(e) => setCustomRegion(e.target.value)}
                placeholder="e.g. jobs.build.steps[0].run"
              />
            </div>

            <button
              type="button"
              className="btn btn-primary"
              disabled={validating}
              onClick={runCustomValidate}
              data-testid="validate-custom-btn"
            >
              {validating ? "Validating..." : "Validate Free Edit"}
            </button>

            {customVal && (
              <div className="dq-version-box" data-testid="custom-val-result">
                <div className="dq-version-head">
                  <strong>Validation Result</strong>
                  <span className={`sc-cap-badge ${customVal.valid ? "sc-cap-yes" : "sc-cap-no"}`}>
                    {customVal.valid ? "Valid YAML" : "Invalid"}
                  </span>
                </div>
                <div className="dq-version-meta">
                  <div>
                    Classification: <code>{customVal.ground_truth_status}</code>
                  </div>
                  <div>
                    Predicate Matched: <strong>{String(customVal.predicate_matched)}</strong>
                  </div>
                  {customVal.predicate_reason && <div>{customVal.predicate_reason}</div>}
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      <LabWorkflowSelector
        selectedWf={selectedWf}
        onSelectWorkflow={handleSelectBaseWorkflow}
        title="Attach Base Workflow Context"
        description="Select a base workflow to attach this custom edit experiment (selecting a workflow also loads its original YAML into the editor)."
      />

      <LabExecutionSection
        mode="custom_edit"
        canRun={Boolean(selectedWf)}
        experimentId={experimentId}
        onExperimentStarted={setExperimentId}
        buildRequestBody={(scannerIds) => ({
          source: "interactive",
          workflow_ids: [selectedWf.id],
          scanner_ids: scannerIds,
          case_spec: {
            custom_edit: {
              content: customContent,
              expected_class: customClass,
              expected_region: customRegion,
            },
          },
        })}
      />
    </div>
  );
}
