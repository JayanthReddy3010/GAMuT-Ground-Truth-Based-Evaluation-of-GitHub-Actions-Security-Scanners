import type { AnalyticalReport } from "../../types/assistant";

function formatScopeLabel(scope: AnalyticalReport["scope"]): string {
  switch (scope) {
    case "part_a":
      return "Controlled Benchmark";
    case "part_b":
      return "Real-World Corpus";
    case "cross_dashboard":
      return "Cross-Dashboard";
    case "scanner_comparison":
      return "Scanner Comparison";
    case "case_analysis":
      return "Case Analysis";
    default:
      return "Methodology";
  }
}

export default function AssistantReportView({
  report,
}: {
  report: AnalyticalReport;
}) {
  return (
    <section
      className="ai-report-card"
      data-testid="ai-structured-report"
      aria-label={report.title}
    >
      <header className="ai-report-header">
        <h4 className="ai-report-title">{report.title}</h4>
        <div className="ai-report-badges">
          <span className="bm-pill bm-pill-muted">{formatScopeLabel(report.scope)}</span>
          {report.experiment_id != null && (
            <span className="bm-pill bm-pill-muted">Exp #{report.experiment_id}</span>
          )}
          {report.tolerance && (
            <span className="bm-pill bm-pill-muted">Tolerance: {report.tolerance}</span>
          )}
          {report.partial && (
            <span className="bm-pill bm-pill-warn">Partial / Paginated</span>
          )}
        </div>
      </header>

      <div className="ai-report-sections">
        {report.sections.map((sec) => (
          <div key={sec.section_id} className="ai-report-section">
            <h5 className="ai-report-section-heading">{sec.heading}</h5>
            <div className="ai-report-section-body">{sec.content}</div>
            {sec.table && sec.table.rows.length > 0 && (
              <div className="ai-report-table-wrap">
                <table className="ai-report-table">
                  <caption>{sec.table.caption}</caption>
                  <thead>
                    <tr>
                      {sec.table.columns.map((col, idx) => (
                        <th key={idx} scope="col">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {sec.table.rows.map((row, rIdx) => (
                      <tr key={rIdx}>
                        {row.map((cell, cIdx) => (
                          <td key={cIdx}>{cell}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
