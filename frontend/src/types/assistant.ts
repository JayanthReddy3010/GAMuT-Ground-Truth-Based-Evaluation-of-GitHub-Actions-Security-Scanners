import type { ExplainResponse, RenderedMetricClaim } from "../api/explain";

export type DashboardId =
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

export type Tolerance = "exact" | "lines_2" | "overlap";

export type LauncherPosition =
  | { mode: "default" }
  | { mode: "custom"; x: number; y: number };

export interface DashboardModalContext {
  kind: "finding";
  findingId: number;
}

export interface DashboardFilters {
  search?: string;
  weaknessClass?: string;
  archetype?: string;
  source?: string;
  org?: string;
  trigger?: string;
  licence?: string;
  dedup?: string;
  selectedClasses?: string[];
  scannerA?: string;
  scannerB?: string;
  disClass?: string;
}

export interface DashboardContext {
  dashboardId: DashboardId;
  dashboardLabel: string;
  route: string;
  part?: "A" | "B" | "lab" | "reference";
  activeTab?: string;
  experimentId?: number;
  workflowId?: number;
  caseId?: number;
  variantId?: number;
  findingId?: number;
  scannerId?: number;
  scannerIds?: number[];
  tolerance?: Tolerance;
  activeFilters?: DashboardFilters;
  modal?: DashboardModalContext;
}

export interface AssistantCitation {
  ref: string;
  label?: string;
  sourceType?: string;
  route?: string;
}

export type AssistantAnswerMode =
  | "grounded_evidence"
  | "deterministic_app_help"
  | "general_security_knowledge"
  | "clarification"
  | "evidence_unavailable"
  | "capability_unavailable"
  | "provider_unavailable"
  | "rate_limited"
  | "unsupported";

export type AssistantRetrievalMode =
  | "hybrid"
  | "lexical"
  | "semantic"
  | "exact_only"
  | "unavailable";

export interface UploadedAttachment {
  uploadUid: string;
  displayName: string;
  mediaKind: "yaml" | "json" | "sarif" | "markdown" | "text" | "pdf" | "image";
  detectedMime: string;
  sizeBytes: number;
  previewUrl?: string;
  metadata?: Record<string, unknown>;
}

export type AssistantMessageStatus = "pending" | "complete" | "cancelled" | "error";

export type SuggestionGroundingLevel = "evidence" | "capability" | "app_help";

export interface FollowUpSuggestion {
  suggestion_id: string;
  label: string;
  question: string;
  dashboard: DashboardId | null;
  intent: string;
  grounding_level: SuggestionGroundingLevel;
  entity_refs: string[];
  evidence_refs: string[];
}

export interface ReportTable {
  caption: string;
  columns: string[];
  rows: string[][];
}

export interface ReportSection {
  section_id: string;
  heading: string;
  kind:
    | "executive_summary"
    | "scope_and_methodology"
    | "deterministic_findings"
    | "comparative_analysis"
    | "ground_truth_interpretation"
    | "limitations"
    | "evidence_references"
    | "conclusion";
  content: string;
  citations: string[];
  table?: ReportTable | null;
}

export interface AnalyticalReport {
  report_id: string;
  title: string;
  analytical_question: string;
  scope:
    | "part_a"
    | "part_b"
    | "cross_dashboard"
    | "case_analysis"
    | "scanner_comparison"
    | "methodology";
  experiment_id?: number | null;
  tolerance?: string | null;
  partial: boolean;
  sections: ReportSection[];
  evidence_refs: string[];
  limitations: string[];
  generated_by: "orchestrator_llm" | "deterministic_fallback";
}

export interface AssistantMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  createdAt: string;
  status?: AssistantMessageStatus;
  intent?: string;
  answerMode?: AssistantAnswerMode;
  retrievalMode?: AssistantRetrievalMode;
  limitations?: string[];
  contextSnapshot?: DashboardContext;
  citations?: AssistantCitation[];
  followUpSuggestions?: FollowUpSuggestion[];
  renderedMetrics?: RenderedMetricClaim[];
  report?: AnalyticalReport;
  explainData?: ExplainResponse;
}

export type AssistantRequestStatus = "idle" | "pending" | "cancelled" | "error";

export const MAX_ASSISTANT_QUESTION_LENGTH = 2000;
