export default function AssistantCapabilityNotice() {
  return (
    <div
      className="ai-capability-notice"
      role="note"
      data-testid="ai-capability-notice"
    >
      <div className="ai-capability-row">
        <span>Dashboard context &amp; NL Q&amp;A</span>
        <span className="bm-pill ai-pill-ok">Active</span>
      </div>
      <div className="ai-capability-row">
        <span>Inline Explain shortcuts</span>
        <span className="bm-pill bm-pill-muted">Available when configured</span>
      </div>
      <div className="ai-capability-row">
        <span>Documentation &amp; lexical RAG</span>
        <span className="bm-pill ai-pill-ok">Active</span>
      </div>
      <div className="ai-capability-row">
        <span>Semantic vector search</span>
        <span className="bm-pill bm-pill-muted">Local Ollama when available</span>
      </div>
      <div className="ai-capability-row">
        <span>File &amp; image uploads</span>
        <span className="bm-pill ai-pill-ok">Active (session-scoped)</span>
      </div>
    </div>
  );
}
