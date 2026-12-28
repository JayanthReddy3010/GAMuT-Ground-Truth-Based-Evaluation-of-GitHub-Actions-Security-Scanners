import type { AssistantCitation } from "../../types/assistant";

export default function AssistantCitationList({
  citations,
}: {
  citations?: AssistantCitation[];
}) {
  if (!citations || citations.length === 0) return null;

  return (
    <div className="ai-sidebar-citations" data-testid="ai-sidebar-citations">
      <span className="muted">Evidence refs: </span>
      {citations.map((cit) => (
        <code key={cit.ref} className="ai-ref-chip" title={cit.label || cit.ref}>
          {cit.ref}
        </code>
      ))}
    </div>
  );
}
