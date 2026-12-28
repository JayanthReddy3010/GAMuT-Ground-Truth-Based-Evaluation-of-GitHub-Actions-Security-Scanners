import type { DashboardContext } from "../../types/assistant";

export default function AssistantContextHeader({
  context,
}: {
  context: DashboardContext;
}) {
  const chips: string[] = [];
  if (context.experimentId !== undefined) {
    chips.push(`Experiment #${context.experimentId}`);
  }
  if (context.workflowId !== undefined) {
    chips.push(`Workflow #${context.workflowId}`);
  }
  if (context.caseId !== undefined) {
    chips.push(`Case #${context.caseId}`);
  }
  if (context.findingId !== undefined) {
    chips.push(`Finding #${context.findingId}`);
  }
  if (context.scannerIds && context.scannerIds.length > 0) {
    chips.push(`Scanners: ${context.scannerIds.length}`);
  } else if (context.scannerId !== undefined) {
    chips.push(`Scanner #${context.scannerId}`);
  }
  if (context.tolerance) {
    chips.push(`Tolerance: ${context.tolerance}`);
  }
  if (context.activeTab) {
    chips.push(`View: ${context.activeTab}`);
  }

  return (
    <div className="ai-sidebar-context" data-testid="ai-sidebar-context">
      <div className="ai-sidebar-context-row">
        <span className="bm-pill ai-pill-ok" data-testid="ai-context-dashboard">
          {context.dashboardLabel}
        </span>
        <span className="ai-sidebar-route" data-testid="ai-context-route">
          {context.route}
        </span>
      </div>
      <div className="ai-sidebar-chips" data-testid="ai-context-chips">
        {chips.length > 0 ? (
          chips.map((chip) => (
            <span key={chip} className="bm-pill bm-pill-muted">
              {chip}
            </span>
          ))
        ) : (
          <span className="bm-pill bm-pill-muted">No selected entity</span>
        )}
      </div>
    </div>
  );
}
