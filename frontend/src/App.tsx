import { useState } from "react";
import GuideTab from "./components/GuideTab";
import BenchmarkPartATab from "./components/BenchmarkPartATab";
import ScannersTab from "./components/ScannersTab";
import AuditQualityTab from "./components/AuditQualityTab";
import V1VsV2Tab from "./components/V1VsV2Tab";
import CorpusPartBTab from "./components/CorpusPartBTab";
import LabTab from "./components/LabTab";
import AiInsightsTab from "./components/AiInsightsTab";

type MainTab = "guide" | "benchmark" | "scanners" | "audit" | "v1v2" | "corpus" | "lab" | "ai";

export default function App() {
  const [mainTab, setMainTab] = useState<MainTab>("guide");
  const [exampleCaseId, setExampleCaseId] = useState<number | null>(null);

  function handleOpenCase(caseId: number) {
    setExampleCaseId(caseId);
    setMainTab("benchmark");
  }

  return (
    <div className="app-shell">
      <header className="header">
        <div>
          <h1>GAMuT — GitHub Actions Security Benchmark &amp; Corpus Dashboard</h1>
          <div style={{ fontSize: "0.85rem", color: "#475569" }}>
            Controlled Ground-Truth Evaluation (Part A) &amp; Native Corpus Comparison (Part B)
          </div>
        </div>
        <nav className="nav-tabs" aria-label="Primary navigation" style={{ marginBottom: 0 }}>
          <button className={`tab-btn ${mainTab === "guide" ? "active" : ""}`} onClick={() => setMainTab("guide")}>Guide</button>
          <button className={`tab-btn ${mainTab === "benchmark" ? "active" : ""}`} onClick={() => setMainTab("benchmark")}>Benchmark (Part A)</button>
          <button className={`tab-btn ${mainTab === "scanners" ? "active" : ""}`} onClick={() => setMainTab("scanners")}>Scanners</button>
          <button className={`tab-btn ${mainTab === "audit" ? "active" : ""}`} onClick={() => setMainTab("audit")}>Audit &amp; Quality</button>
          <button className={`tab-btn ${mainTab === "v1v2" ? "active" : ""}`} onClick={() => setMainTab("v1v2")}>v1 vs v2</button>
          <button className={`tab-btn ${mainTab === "corpus" ? "active" : ""}`} onClick={() => setMainTab("corpus")}>Corpus (Part B)</button>
          <button className={`tab-btn ${mainTab === "lab" ? "active" : ""}`} onClick={() => setMainTab("lab")}>Lab &amp; Uploads</button>
          <button className={`tab-btn ${mainTab === "ai" ? "active" : ""}`} onClick={() => setMainTab("ai")}>AI Insights</button>
        </nav>
      </header>

      {mainTab === "guide" && <GuideTab onOpenExampleCase={handleOpenCase} />}
      {mainTab === "benchmark" && <BenchmarkPartATab initialCaseId={exampleCaseId} />}
      {mainTab === "scanners" && <ScannersTab onOpenCase={handleOpenCase} />}
      {mainTab === "audit" && <AuditQualityTab />}
      {mainTab === "v1v2" && <V1VsV2Tab />}
      {mainTab === "corpus" && <CorpusPartBTab />}
      {mainTab === "lab" && <LabTab />}
      {mainTab === "ai" && <AiInsightsTab />}
    </div>
  );
}
