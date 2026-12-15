import { useEffect, useState, type ReactNode } from "react";

type DiffKind = "mutant" | "twin" | "neutral";

interface DiffViewerProps {
  title: string;
  diffText: string;
  kind?: DiffKind;
  downloadName?: string;
  testId?: string;
}

interface SourceViewerProps {
  title: string;
  yamlText: string;
  diffForHighlights?: string;
  highlightKind?: "mutant" | "twin";
  downloadName?: string;
  testId?: string;
}

function downloadText(filename: string, text: string) {
  const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Extract 1-based target-file line numbers added (+) in a unified diff. */
function extractAddedLineNumbers(diffText: string): Set<number> {
  const added = new Set<number>();
  if (!diffText) return added;
  let curNew = 0;
  for (const line of diffText.split("\n")) {
    const m = /^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@/.exec(line);
    if (m) {
      curNew = parseInt(m[1], 10);
      continue;
    }
    if (line.startsWith("+++") || line.startsWith("---")) continue;
    if (line.startsWith("+")) {
      added.add(curNew);
      curNew += 1;
    } else if (line.startsWith("-")) {
      // deletion does not advance new line number
    } else if (curNew > 0) {
      curNew += 1;
    }
  }
  return added;
}

function renderYamlValue(val: string): ReactNode {
  const trimmed = val.trim();
  if (!trimmed) return val;
  if (trimmed.startsWith("#")) return <span className="syn-comment">{val}</span>;
  if (/^(true|false|null|~)$/i.test(trimmed)) return <span className="syn-bool">{val}</span>;
  if (/^-?\d+(?:\.\d+)?$/.test(trimmed)) return <span className="syn-num">{val}</span>;
  if ((trimmed.startsWith('"') && trimmed.endsWith('"')) || (trimmed.startsWith("'") && trimmed.endsWith("'"))) {
    return <span className="syn-str">{val}</span>;
  }
  return val;
}

function renderYamlTokens(rawLine: string): ReactNode {
  if (!rawLine) return " ";
  const trimmed = rawLine.trimStart();
  if (trimmed.startsWith("#")) {
    return <span className="syn-comment">{rawLine}</span>;
  }
  const keyMatch = /^(\s*-?\s*)([A-Za-z0-9_.-]+)(\s*:)(.*)$/.exec(rawLine);
  if (keyMatch) {
    return (
      <>
        {keyMatch[1]}
        <span className="syn-key">{keyMatch[2]}</span>
        {keyMatch[3]}
        {renderYamlValue(keyMatch[4])}
      </>
    );
  }
  return rawLine;
}

export function UnifiedDiffViewer({
  title,
  diffText,
  kind = "neutral",
  downloadName = "workflow.diff",
  testId,
}: DiffViewerProps) {
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const lines = (diffText || "").split("\n");

  useEffect(() => {
    if (!expanded) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expanded]);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(diffText || "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore clipboard errors
    }
  }

  const renderLines = (maxH?: string) => (
    <div className="yaml-lines" style={maxH ? { maxHeight: maxH } : undefined}>
      {lines.map((line, idx) => {
        let cls = "yaml-line";
        let marker = "·";
        let content: ReactNode = line || " ";
        if (line.startsWith("@@")) {
          cls += " yaml-line-hunk";
          marker = "@";
        } else if (line.startsWith("+") && !line.startsWith("+++")) {
          cls += kind === "twin" ? " yaml-line-twin-add" : " yaml-line-mut-add";
          marker = "+";
          content = <>+{renderYamlTokens(line.slice(1))}</>;
        } else if (line.startsWith("-") && !line.startsWith("---")) {
          cls += " yaml-line-mut-del";
          marker = "-";
          content = <>-{renderYamlTokens(line.slice(1))}</>;
        } else if (line.startsWith(" ")) {
          content = <> {renderYamlTokens(line.slice(1))}</>;
        }
        return (
          <div key={idx} className={cls}>
            <span className="yaml-ln">{idx + 1}</span>
            <span className="yaml-marker">{marker}</span>
            <span className="yaml-text">{content}</span>
          </div>
        );
      })}
    </div>
  );

  return (
    <div className="yaml-viewer" data-testid={testId}>
      <div className="yaml-viewer-header">
        <span className="yaml-viewer-title">{title}</span>
        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-sm" onClick={handleCopy}>
            {copied ? "Copied" : "Copy"}
          </button>
          <button type="button" className="btn btn-sm" onClick={() => downloadText(downloadName, diffText || "")}>
            Download
          </button>
          <button type="button" className="btn btn-sm" onClick={() => setExpanded(true)} data-testid="yaml-expand-btn">
            Expand
          </button>
        </div>
      </div>
      {kind !== "neutral" && (
        <div className="yaml-legend">
          {kind === "mutant" ? (
            <>
              <span className="yaml-legend-item">
                <span className="yaml-swatch" style={{ background: "var(--diff-mut-add-bg)", borderColor: "var(--diff-mut-add-border)" }} />
                Mutation addition (+)
              </span>
              <span className="yaml-legend-item">
                <span className="yaml-swatch" style={{ background: "var(--diff-mut-del-bg)", borderColor: "var(--diff-mut-del-border)" }} />
                Removed hardened line (-)
              </span>
            </>
          ) : (
            <>
              <span className="yaml-legend-item">
                <span className="yaml-swatch" style={{ background: "var(--diff-twin-bg)", borderColor: "var(--diff-twin-border)" }} />
                Safe-twin correction (+)
              </span>
              <span className="yaml-legend-item">
                <span className="yaml-swatch" style={{ background: "var(--diff-mut-del-bg)", borderColor: "var(--diff-mut-del-border)" }} />
                Removed seeded weakness (-)
              </span>
            </>
          )}
        </div>
      )}
      {renderLines()}
      {expanded && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title} onClick={() => setExpanded(false)}>
          <div className="card modal-panel modal-panel-xl" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "10px", marginBottom: "10px" }}>
              <h3 style={{ margin: 0 }}>{title}</h3>
              <div style={{ display: "flex", gap: "6px" }}>
                <button type="button" className="btn btn-sm" onClick={handleCopy}>{copied ? "Copied" : "Copy"}</button>
                <button type="button" className="btn btn-sm" onClick={() => downloadText(downloadName, diffText || "")}>Download</button>
                <button type="button" className="btn btn-sm btn-primary" onClick={() => setExpanded(false)} data-testid="yaml-modal-close-btn">Close</button>
              </div>
            </div>
            {renderLines("72vh")}
          </div>
        </div>
      )}
    </div>
  );
}

export function YamlSourceViewer({
  title,
  yamlText,
  diffForHighlights,
  highlightKind,
  downloadName = "workflow.yml",
  testId,
}: SourceViewerProps) {
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const lines = (yamlText || "").split("\n");
  const addedSet = diffForHighlights ? extractAddedLineNumbers(diffForHighlights) : new Set<number>();

  useEffect(() => {
    if (!expanded) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expanded]);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(yamlText || "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore clipboard errors
    }
  }

  const renderLines = (maxH?: string) => (
    <div className="yaml-lines" style={maxH ? { maxHeight: maxH } : undefined}>
      {lines.map((line, idx) => {
        const ln = idx + 1;
        const isAdded = addedSet.has(ln);
        let cls = "yaml-line";
        let marker = " ";
        if (isAdded && highlightKind === "mutant") {
          cls += " yaml-line-mut-add";
          marker = "+";
        } else if (isAdded && highlightKind === "twin") {
          cls += " yaml-line-twin-add";
          marker = "+";
        }
        return (
          <div key={ln} className={cls}>
            <span className="yaml-ln">{ln}</span>
            <span className="yaml-marker">{marker}</span>
            <span className="yaml-text">{renderYamlTokens(line)}</span>
          </div>
        );
      })}
    </div>
  );

  return (
    <div className="yaml-viewer" data-testid={testId}>
      <div className="yaml-viewer-header">
        <span className="yaml-viewer-title">{title}</span>
        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-sm" onClick={handleCopy}>
            {copied ? "Copied" : "Copy"}
          </button>
          <button type="button" className="btn btn-sm" onClick={() => downloadText(downloadName, yamlText || "")}>
            Download
          </button>
          <button type="button" className="btn btn-sm" onClick={() => setExpanded(true)} data-testid="yaml-expand-btn">
            Expand
          </button>
        </div>
      </div>
      {addedSet.size > 0 && highlightKind && (
        <div className="yaml-legend">
          <span className="yaml-legend-item">
            <span
              className="yaml-swatch"
              style={{
                background: highlightKind === "twin" ? "var(--diff-twin-bg)" : "var(--diff-mut-add-bg)",
                borderColor: highlightKind === "twin" ? "var(--diff-twin-border)" : "var(--diff-mut-add-border)",
              }}
            />
            {highlightKind === "twin" ? "Safe-twin corrected line" : "Mutated line (from diff)"}
          </span>
        </div>
      )}
      {renderLines()}
      {expanded && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title} onClick={() => setExpanded(false)}>
          <div className="card modal-panel modal-panel-xl" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "10px", marginBottom: "10px" }}>
              <h3 style={{ margin: 0 }}>{title}</h3>
              <div style={{ display: "flex", gap: "6px" }}>
                <button type="button" className="btn btn-sm" onClick={handleCopy}>{copied ? "Copied" : "Copy"}</button>
                <button type="button" className="btn btn-sm" onClick={() => downloadText(downloadName, yamlText || "")}>Download</button>
                <button type="button" className="btn btn-sm btn-primary" onClick={() => setExpanded(false)} data-testid="yaml-modal-close-btn">Close</button>
              </div>
            </div>
            {renderLines("72vh")}
          </div>
        </div>
      )}
    </div>
  );
}
