import { useEffect, useState } from "react";
import GuideTab from "./components/GuideTab";
import BenchmarkPartATab from "./components/BenchmarkPartATab";
import ScannersTab from "./components/ScannersTab";
import DatasetQualityTab from "./components/DatasetQualityTab";
import CorpusPartBTab from "./components/CorpusPartBTab";
import OperatorMutationLabPage from "./components/lab/OperatorMutationLabPage";
import CustomFreeEditPage from "./components/lab/CustomFreeEditPage";
import UploadWorkflowPage from "./components/lab/UploadWorkflowPage";
import AiInsightsTab from "./components/AiInsightsTab";
import AboutTab from "./components/AboutTab";
import GamutLogo from "./components/GamutLogo";
import FloatingLauncher from "./components/ai/FloatingLauncher";
import AssistantSidebar from "./components/ai/AssistantSidebar";
import { AIAssistantProvider, useAIAssistant } from "./context/AIAssistantContext";
import type { DashboardContext, DashboardId } from "./types/assistant";

type MainTab =
  | "guide"
  | "benchmark"
  | "scanners"
  | "dataset_quality"
  | "corpus"
  | "lab_operator"
  | "lab_custom"
  | "lab_upload"
  | "ai"
  | "about";

type Theme = "light" | "dark";

interface NavItem {
  id: MainTab;
  path: string;
  label: string;
  subtitle: string;
  group: "Explore" | "Controlled Evaluation" | "Corpus & Lab" | "Analysis & Reference";
  parentLab?: boolean;
  testId: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "guide", path: "/", label: "Overview", subtitle: "Methodology, status legend, capability matrix & walkthrough", group: "Explore", testId: "nav-guide" },
  { id: "benchmark", path: "/benchmark", label: "Controlled Benchmark", subtitle: "Differential ground-truth evaluation across seeded weaknesses", group: "Controlled Evaluation", testId: "nav-benchmark" },
  { id: "scanners", path: "/scanners", label: "Scanner Comparison", subtitle: "Capability matrix, recall intervals, runtime & agreement", group: "Controlled Evaluation", testId: "nav-scanners" },
  { id: "dataset_quality", path: "/dataset-quality", label: "Dataset & Quality", subtitle: "Dataset overview, V1/V2 comparison, validation, review quality & integrity", group: "Controlled Evaluation", testId: "nav-dataset_quality" },
  { id: "corpus", path: "/corpus", label: "Real-World Corpus", subtitle: "Native scanner findings on permissive open-source workflows", group: "Corpus & Lab", testId: "nav-corpus" },
  { id: "lab_operator", path: "/lab/operator", label: "Operator Mutation Lab", subtitle: "Deterministic mutation operators, live diffs, validation & scanner runs", group: "Corpus & Lab", parentLab: true, testId: "nav-lab-operator" },
  { id: "lab_custom", path: "/lab/custom-edit", label: "Custom Free Edit", subtitle: "Free-form YAML editing, custom expectations & isolated scanner runs", group: "Corpus & Lab", parentLab: true, testId: "nav-lab-custom" },
  { id: "lab_upload", path: "/lab/upload", label: "Upload Workflow YAML", subtitle: "Secure sandbox upload, safe YAML validation & native scanner runs", group: "Corpus & Lab", parentLab: true, testId: "nav-lab-upload" },
  { id: "ai", path: "/ai", label: "AI Workbench", subtitle: "Structured advisory narratives, miss-analysis hypotheses, workflow filters, clustering & mapping drafts", group: "Analysis & Reference", testId: "nav-ai" },
  { id: "about", path: "/about", label: "About this Project", subtitle: "Objectives, pinned scanners, methodology & honest limitations", group: "Analysis & Reference", testId: "nav-about" },
];

const LAB_CHILD_IDS = new Set<MainTab>(["lab_operator", "lab_custom", "lab_upload"]);

const GROUPS: NavItem["group"][] = [
  "Explore",
  "Controlled Evaluation",
  "Corpus & Lab",
  "Analysis & Reference",
];

function tabFromPathname(pathname: string): MainTab {
  const clean = pathname.replace(/\/+$/, "") || "/";
  if (clean === "/lab") return "lab_operator";
  const found = NAV_ITEMS.find((n) => n.path === clean);
  return found ? found.id : "guide";
}

function NavIcon({ id }: { id: MainTab | "lab_parent" }) {
  const common = {
    width: 16,
    height: 16,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  switch (id) {
    case "guide":
      return <svg {...common}><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>;
    case "benchmark":
      return <svg {...common}><path d="M3 3v18h18" /><path d="m19 9-5 5-4-4-3 3" /></svg>;
    case "scanners":
      return <svg {...common}><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /></svg>;
    case "dataset_quality":
      return <svg {...common}><path d="M9 11l3 3L22 4" /><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" /></svg>;
    case "corpus":
      return <svg {...common}><ellipse cx="12" cy="5" rx="9" ry="3" /><path d="M3 5v14a9 3 0 0 0 18 0V5" /><path d="M3 12a9 3 0 0 0 18 0" /></svg>;
    case "lab_parent":
    case "lab_operator":
    case "lab_custom":
    case "lab_upload":
      return <svg {...common}><path d="M9 3h6" /><path d="M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3" /></svg>;
    case "ai":
      return <svg {...common}><path d="M12 2a4 4 0 0 0-4 4v2H6a2 2 0 0 0-2 2v4a2 2 0 0 0 2 2h2v2a4 4 0 0 0 8 0v-2h2a2 2 0 0 0 2-2v-4a2 2 0 0 0-2-2h-2V6a4 4 0 0 0-4-4z" /></svg>;
    case "about":
      return <svg {...common}><circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" /></svg>;
  }
}

function dashboardPartForId(id: DashboardId): DashboardContext["part"] {
  if (id === "benchmark" || id === "scanners" || id === "dataset_quality") return "A";
  if (id === "corpus") return "B";
  if (id === "lab_operator" || id === "lab_custom" || id === "lab_upload") return "lab";
  return "reference";
}

function AppShell() {
  const { isOpen: assistantOpen, openAssistant, setDashboardContext } = useAIAssistant();
  const [mainTab, setMainTab] = useState<MainTab>(() => tabFromPathname(window.location.pathname));
  const [labExpanded, setLabExpanded] = useState<boolean>(() =>
    LAB_CHILD_IDS.has(tabFromPathname(window.location.pathname)),
  );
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
    function onPopState() {
      const next = tabFromPathname(window.location.pathname);
      setMainTab(next);
      if (LAB_CHILD_IDS.has(next)) setLabExpanded(true);
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setMobileMenuOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function navigateTo(id: MainTab) {
    const meta = NAV_ITEMS.find((n) => n.id === id) || NAV_ITEMS[0];
    if (window.location.pathname !== meta.path) {
      window.history.pushState({ tab: id }, "", meta.path);
    }
    setMainTab(id);
    if (LAB_CHILD_IDS.has(id)) setLabExpanded(true);
    setMobileMenuOpen(false);
  }

  function handleOpenCase(caseId: number) {
    setExampleCaseId(caseId);
    navigateTo("benchmark");
  }

  function handleToggleLabParent() {
    if (sidebarCollapsed) {
      setSidebarCollapsed(false);
      setLabExpanded(true);
      return;
    }
    setLabExpanded((e) => !e);
  }

  const activeMeta = NAV_ITEMS.find((n) => n.id === mainTab) || NAV_ITEMS[0];
  const isLabActive = LAB_CHILD_IDS.has(mainTab);
  const labChildren = NAV_ITEMS.filter((n) => n.parentLab);

  useEffect(() => {
    setDashboardContext({
      dashboardId: activeMeta.id,
      dashboardLabel: activeMeta.label,
      route: activeMeta.path,
      part: dashboardPartForId(activeMeta.id),
    });
  }, [activeMeta.id, activeMeta.label, activeMeta.path, setDashboardContext]);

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
          <button
            type="button"
            className="sidebar-logo sidebar-brand-btn"
            onClick={() => navigateTo("about")}
            aria-label="GAMuT — Open About this Project"
            title="About this Project"
            data-testid="brand-about-btn"
          >
            <GamutLogo size={32} />
            <div className="sidebar-logo-info">
              <div className="sidebar-logo-text">GAMuT</div>
              <div className="sidebar-logo-sub">Workflow Security Evaluation</div>
            </div>
          </button>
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
              {grp === "Analysis & Reference" && (
                <button
                  type="button"
                  className={`sidebar-item ${assistantOpen ? "active" : ""}`}
                  onClick={() => {
                    openAssistant();
                    setMobileMenuOpen(false);
                  }}
                  aria-expanded={assistantOpen}
                  aria-label="Open AI Assistant side panel"
                  title="AI Assistant"
                  data-testid="nav-ai-assistant"
                >
                  <NavIcon id="ai" />
                  <span className="sidebar-item-label">AI Assistant</span>
                </button>
              )}
              {NAV_ITEMS.filter((it) => it.group === grp && !it.parentLab).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`sidebar-item ${mainTab === item.id ? "active" : ""}`}
                  onClick={() => navigateTo(item.id)}
                  aria-current={mainTab === item.id ? "page" : undefined}
                  title={item.label}
                  data-testid={item.testId}
                >
                  <NavIcon id={item.id} />
                  <span className="sidebar-item-label">{item.label}</span>
                </button>
              ))}

              {grp === "Corpus & Lab" && (
                <div className="sidebar-lab-group">
                  <button
                    type="button"
                    className={`sidebar-item sidebar-parent ${isLabActive ? "parent-active" : ""}`}
                    onClick={handleToggleLabParent}
                    aria-expanded={labExpanded}
                    title="Interactive Lab"
                    data-testid="nav-lab"
                  >
                    <NavIcon id="lab_parent" />
                    <span className="sidebar-item-label">Interactive Lab</span>
                    <span className={`sidebar-chevron ${labExpanded ? "expanded" : ""}`} aria-hidden="true">
                      ▸
                    </span>
                  </button>
                  {labExpanded && !sidebarCollapsed && (
                    <div className="sidebar-children" data-testid="nav-lab-children">
                      {labChildren.map((child) => (
                        <button
                          key={child.id}
                          type="button"
                          className={`sidebar-subitem ${mainTab === child.id ? "active" : ""}`}
                          onClick={() => navigateTo(child.id)}
                          aria-current={mainTab === child.id ? "page" : undefined}
                          title={child.label}
                          data-testid={child.testId}
                        >
                          <span className="sidebar-subdot" aria-hidden="true" />
                          <span className="sidebar-item-label">{child.label}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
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
              className="theme-icon-btn"
              onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
              title={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
              data-testid="theme-toggle-btn"
            >
              {theme === "light" ? (
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
              ) : (
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
            </button>
          </div>
        </header>

        <main className="main-content">
          {mainTab === "guide" && <GuideTab onOpenExampleCase={handleOpenCase} />}
          {mainTab === "benchmark" && <BenchmarkPartATab initialCaseId={exampleCaseId} />}
          {mainTab === "scanners" && <ScannersTab onOpenCase={handleOpenCase} />}
          {mainTab === "dataset_quality" && <DatasetQualityTab />}
          {mainTab === "corpus" && <CorpusPartBTab />}
          {mainTab === "lab_operator" && <OperatorMutationLabPage />}
          {mainTab === "lab_custom" && <CustomFreeEditPage />}
          {mainTab === "lab_upload" && <UploadWorkflowPage />}
          {mainTab === "ai" && <AiInsightsTab />}
          {mainTab === "about" && <AboutTab />}
        </main>
      </div>
      <FloatingLauncher />
      <AssistantSidebar />
    </div>
  );
}

export default function App() {
  return (
    <AIAssistantProvider>
      <AppShell />
    </AIAssistantProvider>
  );
}
