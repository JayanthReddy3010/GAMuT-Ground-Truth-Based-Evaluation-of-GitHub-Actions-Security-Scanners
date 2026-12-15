import { useEffect, useState } from "react";
import GuideTab from "./components/GuideTab";
import BenchmarkPartATab from "./components/BenchmarkPartATab";
import ScannersTab from "./components/ScannersTab";
import AuditQualityTab from "./components/AuditQualityTab";
import V1VsV2Tab from "./components/V1VsV2Tab";
import CorpusPartBTab from "./components/CorpusPartBTab";
import LabTab from "./components/LabTab";
import AiInsightsTab from "./components/AiInsightsTab";
import AboutTab from "./components/AboutTab";
import GamutLogo from "./components/GamutLogo";

type MainTab =
  | "guide"
  | "benchmark"
  | "scanners"
  | "audit"
  | "v1v2"
  | "corpus"
  | "lab"
  | "ai"
  | "about";
type Theme = "light" | "dark";

interface NavItem {
  id: MainTab;
  label: string;
  subtitle: string;
  group: "Explore" | "Controlled Evaluation" | "Corpus & Lab" | "Analysis & Reference";
}

const NAV_ITEMS: NavItem[] = [
  { id: "guide", label: "Overview", subtitle: "Methodology, status legend, capability matrix & walkthrough", group: "Explore" },
  { id: "benchmark", label: "Controlled Benchmark", subtitle: "Differential ground-truth evaluation across seeded weaknesses", group: "Controlled Evaluation" },
  { id: "scanners", label: "Scanner Comparison", subtitle: "Capability matrix, recall intervals, runtime & agreement", group: "Controlled Evaluation" },
  { id: "audit", label: "Validation & Quality", subtitle: "Case audit sample, disagreements & review disclosures", group: "Controlled Evaluation" },
  { id: "v1v2", label: "Dataset Lineage", subtitle: "Manifest comparison & benchmark dataset evolution", group: "Controlled Evaluation" },
  { id: "corpus", label: "Real-World Corpus", subtitle: "Native scanner findings on permissive open-source workflows", group: "Corpus & Lab" },
  { id: "lab", label: "Interactive Lab", subtitle: "Mutation preview, custom edits, workflow uploads & scans", group: "Corpus & Lab" },
  { id: "ai", label: "AI Analysis", subtitle: "Advisory narratives, why-missed hypotheses, filters & clustering", group: "Analysis & Reference" },
  { id: "about", label: "About this Project", subtitle: "Objectives, pinned scanners, methodology & honest limitations", group: "Analysis & Reference" },
];

const GROUPS: NavItem["group"][] = [
  "Explore",
  "Controlled Evaluation",
  "Corpus & Lab",
  "Analysis & Reference",
];

function NavIcon({ id }: { id: MainTab }) {
  const common = { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true };
  switch (id) {
    case "guide":
      return <svg {...common}><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>;
    case "benchmark":
      return <svg {...common}><path d="M3 3v18h18" /><path d="m19 9-5 5-4-4-3 3" /></svg>;
    case "scanners":
      return <svg {...common}><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /></svg>;
    case "audit":
      return <svg {...common}><path d="M9 11l3 3L22 4" /><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" /></svg>;
    case "v1v2":
      return <svg {...common}><path d="M16 3h5v5" /><path d="M8 21H3v-5" /><path d="M21 3l-7 7" /><path d="M3 21l7-7" /></svg>;
    case "corpus":
      return <svg {...common}><ellipse cx="12" cy="5" rx="9" ry="3" /><path d="M3 5v14a9 3 0 0 0 18 0V5" /><path d="M3 12a9 3 0 0 0 18 0" /></svg>;
    case "lab":
      return <svg {...common}><path d="M9 3h6" /><path d="M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3" /></svg>;
    case "ai":
      return <svg {...common}><path d="M12 2a4 4 0 0 0-4 4v2H6a2 2 0 0 0-2 2v4a2 2 0 0 0 2 2h2v2a4 4 0 0 0 8 0v-2h2a2 2 0 0 0 2-2v-4a2 2 0 0 0-2-2h-2V6a4 4 0 0 0-4-4z" /></svg>;
    case "about":
      return <svg {...common}><circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" /></svg>;
  }
}

export default function App() {
  const [mainTab, setMainTab] = useState<MainTab>("guide");
  const [exampleCaseId, setExampleCaseId] = useState<number | null>(null);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [theme, setTheme] = useState<Theme>(() => {
    try {
      return localStorage.getItem("gamut-theme") === "dark" ? "dark" : "light";
    } catch {
      return "light";
    }
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("gamut-theme", theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setMobileMenuOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function handleOpenCase(caseId: number) {
    setExampleCaseId(caseId);
    setMainTab("benchmark");
    setMobileMenuOpen(false);
  }

  function selectTab(id: MainTab) {
    setMainTab(id);
    setMobileMenuOpen(false);
  }

  const activeMeta = NAV_ITEMS.find((n) => n.id === mainTab) || NAV_ITEMS[0];

  return (
    <div className="layout-root">
      <div
        className={`sidebar-backdrop ${mobileMenuOpen ? "visible" : ""}`}
        onClick={() => setMobileMenuOpen(false)}
      />

      <aside
        className={`sidebar ${sidebarCollapsed ? "collapsed" : ""} ${mobileMenuOpen ? "mobile-open" : ""}`}
        aria-label="Primary navigation"
      >
        <div className="sidebar-brand">
          <div className="sidebar-logo">
            <GamutLogo size={32} />
            <div className="sidebar-logo-info">
              <div className="sidebar-logo-text">GAMuT</div>
              <div className="sidebar-logo-sub">Workflow Security Evaluation</div>
            </div>
          </div>
          <button
            type="button"
            className="btn btn-sm desktop-collapse-btn"
            onClick={() => setSidebarCollapsed((c) => !c)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            data-testid="sidebar-collapse-btn"
          >
            {sidebarCollapsed ? "»" : "«"}
          </button>
        </div>

        <nav className="sidebar-nav">
          {GROUPS.map((grp) => (
            <div key={grp}>
              <div className="sidebar-group-label">{grp}</div>
              {NAV_ITEMS.filter((it) => it.group === grp).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`sidebar-item ${mainTab === item.id ? "active" : ""}`}
                  onClick={() => selectTab(item.id)}
                  aria-current={mainTab === item.id ? "page" : undefined}
                  title={item.label}
                  data-testid={`nav-${item.id}`}
                >
                  <NavIcon id={item.id} />
                  <span className="sidebar-item-label">{item.label}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span className="sidebar-item-label">GAMuT · Workflow Security Platform</span>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="btn btn-sm mobile-menu-btn"
              onClick={() => setMobileMenuOpen((o) => !o)}
              aria-label="Toggle navigation menu"
              aria-expanded={mobileMenuOpen}
              data-testid="mobile-menu-btn"
            >
              ☰ Menu
            </button>
            <div>
              <h1 className="topbar-title">{activeMeta.label}</h1>
              <div className="topbar-subtitle">{activeMeta.subtitle}</div>
            </div>
          </div>

          <div className="topbar-actions">
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
              data-testid="theme-toggle-btn"
            >
              {theme === "light" ? "☾ Dark Mode" : "☀ Light Mode"}
            </button>
          </div>
        </header>

        <main className="main-content">
          {mainTab === "guide" && <GuideTab onOpenExampleCase={handleOpenCase} />}
          {mainTab === "benchmark" && <BenchmarkPartATab initialCaseId={exampleCaseId} />}
          {mainTab === "scanners" && <ScannersTab onOpenCase={handleOpenCase} />}
          {mainTab === "audit" && <AuditQualityTab />}
          {mainTab === "v1v2" && <V1VsV2Tab />}
          {mainTab === "corpus" && <CorpusPartBTab />}
          {mainTab === "lab" && <LabTab />}
          {mainTab === "ai" && <AiInsightsTab />}
          {mainTab === "about" && <AboutTab />}
        </main>
      </div>
    </div>
  );
}
