import { useEffect, useState } from "react";

interface FindingModalProps {
  findingId: number | null;
  onClose: () => void;
}

export default function FindingModal({ findingId, onClose }: FindingModalProps) {
  const [detail, setDetail] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!findingId) {
      setDetail(null);
      return;
    }
    setError(null);
    fetch(`/api/v1/part-a/findings/${findingId}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`Finding HTTP ${r.status}`);
        setDetail(await r.json());
      })
      .catch((e) => setError(e?.message || "Failed to load finding evidence"));
  }, [findingId]);

  if (!findingId) return null;

  return (
    <div
      data-testid="finding-evidence-modal"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(15, 23, 42, 0.55)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        zIndex: 1000,
        padding: "20px",
      }}
    >
      <div className="card" style={{ maxWidth: "780px", width: "100%", maxHeight: "85vh", overflowY: "auto" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
          <h3 style={{ margin: 0 }}>Stored Finding &amp; Execution Evidence (#{findingId})</h3>
          <button className="btn" onClick={onClose}>Close</button>
        </div>
        {error && <div className="error-box">{error}</div>}
        {!error && !detail && <div>Loading finding evidence...</div>}
        {detail && (
          <div>
            <table>
              <tbody>
                <tr><th>Scanner</th><td>{detail.finding.scanner_name} ({detail.finding.scanner_version})</td></tr>
                <tr><th>Rule / Class</th><td><code>{detail.finding.rule_id}</code> / {detail.finding.mapped_class || "unmapped"}</td></tr>
                <tr><th>File &amp; Lines</th><td><code>{detail.finding.file}</code> (L{detail.finding.line_start ?? "—"}..L{detail.finding.line_end ?? "—"})</td></tr>
                <tr><th>Message</th><td>{detail.finding.message}</td></tr>
                {detail.execution && (
                  <>
                    <tr><th>Execution ID / Status</th><td>#{detail.execution.id} — <code>{detail.execution.status}</code> (exit {detail.execution.exit_code}, {detail.execution.runtime_ms} ms)</td></tr>
                    <tr><th>Raw Output SHA-256</th><td><code>{detail.execution.raw_output_hash}</code></td></tr>
                    <tr><th>Input / Config SHA-256</th><td><code>{detail.execution.input_hash}</code> / <code>{detail.execution.config_hash}</code></td></tr>
                  </>
                )}
              </tbody>
            </table>
            <h4>Raw Normalised Finding JSON</h4>
            <div className="code-block">{JSON.stringify(detail.finding.raw, null, 2)}</div>
          </div>
        )}
      </div>
    </div>
  );
}
