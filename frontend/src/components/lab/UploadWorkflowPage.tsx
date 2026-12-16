import { useRef, useState } from "react";
import { LabExecutionSection, parseJsonSafe } from "./LabShared";

export default function UploadWorkflowPage() {
  const [uploadInfo, setUploadInfo] = useState<any>(null);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [experimentId, setExperimentId] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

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
      setExperimentId(null);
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
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (e: any) {
      setErrorMsg(e?.message || "Failed to delete upload");
    }
  }

  return (
    <div className="bm-root" data-testid="lab-upload-page">
      <div className="bm-header">
        <div>
          <h2 className="bm-title">Upload Workflow YAML</h2>
          <p className="bm-subtitle">
            Upload a standalone GitHub Actions workflow YAML file for safe-YAML validation and offline container scanning.
          </p>
        </div>
      </div>

      <div className="caption-banner" data-testid="lab-boundary-banner">
        <strong>Evaluation Scope:</strong> Native scanner findings. No ground truth. Uploaded workflows are never executed,
        run in offline containers (<code>--network=none</code>), and never enter benchmark metrics. Do not upload real secrets or tokens.
      </div>

      {errorMsg && (
        <div className="error-box" role="alert">
          {errorMsg}
        </div>
      )}

      <section className="bm-card" data-testid="lab-upload-card">
        <div className="bm-card-head">
          <div>
            <h3>Secure Workflow Upload Sandbox</h3>
            <p className="bm-card-desc">
              Accepted formats: <code>.yml</code> / <code>.yaml</code> · Max size: 512 KiB · Safe YAML parser (no arbitrary tags, max 64 alias tokens).
            </p>
          </div>
        </div>

        <div
          className={`dq-upload-dropzone ${dragActive ? "active" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            const f = e.dataTransfer.files?.[0] || null;
            void handleUploadFile(f);
          }}
        >
          <div style={{ fontWeight: 600, fontSize: "0.94rem", marginBottom: "4px" }}>
            {uploading ? "Validating & uploading workflow..." : "Drop a workflow YAML file here or choose a file"}
          </div>
          <div className="muted" style={{ fontSize: "0.82rem", marginBottom: "12px" }}>
            Standalone YAML validation runs before scanner queuing.
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".yml,.yaml,text/yaml"
            data-testid="upload-file-input"
            disabled={uploading}
            onChange={(e) => void handleUploadFile(e.target.files?.[0] || null)}
          />
        </div>

        {uploadInfo && (
          <div className="dq-version-box" style={{ marginTop: "14px" }} data-testid="upload-status-box">
            <div className="dq-version-head">
              <div>
                <strong>Upload #{uploadInfo.upload_id}</strong> — <code>{uploadInfo.filename}</code>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <span className={`sc-cap-badge ${uploadInfo.valid ? "sc-cap-yes" : "sc-cap-no"}`}>
                  {uploadInfo.valid ? "Valid YAML" : "Invalid YAML"}
                </span>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={handleDeleteUpload}
                  data-testid="delete-upload-btn"
                >
                  Delete Upload
                </button>
              </div>
            </div>
            <div className="dq-version-meta">
              <div>
                Status: <strong>{uploadInfo.status}</strong> · Expires: <code>{uploadInfo.expires_at}</code>
              </div>
              {uploadInfo.warning && (
                <div>
                  {String(uploadInfo.warning).replace(/\bPart\s+[AB]\s+(?:or\s+Part\s+[AB]\s+)?/gi, "")}
                </div>
              )}
            </div>
          </div>
        )}
      </section>

      <LabExecutionSection
        mode="upload"
        canRun={Boolean(uploadInfo?.upload_id)}
        experimentId={experimentId}
        onExperimentStarted={setExperimentId}
        buildRequestBody={(scannerIds) => ({
          source: "upload",
          upload_id: uploadInfo.upload_id,
          scanner_ids: scannerIds,
          case_spec: {},
        })}
      />
    </div>
  );
}
