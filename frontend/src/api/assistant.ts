import type { RenderedMetricClaim } from "./explain";
import type {
  AnalyticalReport,
  AssistantAnswerMode,
  AssistantCitation,
  AssistantMessage,
  AssistantRetrievalMode,
  DashboardContext,
  FollowUpSuggestion,
} from "../types/assistant";

export interface ChatApiCitation {
  id: string;
  kind: string;
  label: string;
  source_ref: string;
  route: string | null;
}

export interface ChatApiResponse {
  status:
    | "answered"
    | "clarification"
    | "unsupported"
    | "evidence_unavailable"
    | "capability_unavailable"
    | "provider_unavailable"
    | "rate_limited"
    | "error";
  answer: string;
  intent: string;
  answer_mode: AssistantAnswerMode;
  evidence_status: "verified" | "not_applicable" | "unavailable";
  citations: ChatApiCitation[];
  follow_up_suggestions?: FollowUpSuggestion[];
  rendered_metrics: RenderedMetricClaim[];
  resolved_context: Record<string, unknown>;
  limitations: string[];
  retrieval_mode?: AssistantRetrievalMode | null;
  report?: AnalyticalReport | null;
  call_id: number | null;
  error: { code?: string; message?: string } | null;
}

export class ChatApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function serializeContext(ctx: DashboardContext): Record<string, unknown> {
  const out: Record<string, unknown> = {
    dashboard_id: ctx.dashboardId,
    route: ctx.route,
  };
  if (ctx.part) out.part = ctx.part;
  if (ctx.activeTab) out.active_tab = ctx.activeTab;
  if (ctx.experimentId !== undefined) out.experiment_id = ctx.experimentId;
  if (ctx.workflowId !== undefined) out.workflow_id = ctx.workflowId;
  if (ctx.caseId !== undefined) out.case_id = ctx.caseId;
  if (ctx.variantId !== undefined) out.variant_id = ctx.variantId;
  if (ctx.findingId !== undefined) out.finding_id = ctx.findingId;
  if (ctx.scannerId !== undefined) out.scanner_id = ctx.scannerId;
  if (ctx.scannerIds && ctx.scannerIds.length > 0) out.scanner_ids = ctx.scannerIds;
  if (ctx.tolerance) out.tolerance = ctx.tolerance;
  if (ctx.modal) {
    out.modal = { kind: ctx.modal.kind, finding_id: ctx.modal.findingId };
  }
  if (ctx.activeFilters) {
    const f: Record<string, unknown> = {};
    if (ctx.activeFilters.search) f.search = ctx.activeFilters.search;
    if (ctx.activeFilters.weaknessClass) f.weakness_class = ctx.activeFilters.weaknessClass;
    if (ctx.activeFilters.archetype) f.archetype = ctx.activeFilters.archetype;
    if (ctx.activeFilters.source) f.source = ctx.activeFilters.source;
    if (ctx.activeFilters.org) f.org = ctx.activeFilters.org;
    if (ctx.activeFilters.trigger) f.trigger = ctx.activeFilters.trigger;
    if (ctx.activeFilters.licence) f.licence = ctx.activeFilters.licence;
    if (ctx.activeFilters.dedup) f.dedup = ctx.activeFilters.dedup;
    if (ctx.activeFilters.selectedClasses?.length) {
      f.selected_classes = ctx.activeFilters.selectedClasses;
    }
    if (ctx.activeFilters.scannerA) f.scanner_a = ctx.activeFilters.scannerA;
    if (ctx.activeFilters.scannerB) f.scanner_b = ctx.activeFilters.scannerB;
    if (ctx.activeFilters.disClass) f.dis_class = ctx.activeFilters.disClass;
    if (Object.keys(f).length > 0) out.active_filters = f;
  }
  return out;
}

function serializeHistory(history: AssistantMessage[]): Array<Record<string, unknown>> {
  return history
    .filter((m) => (m.role === "user" || m.role === "assistant") && m.status === "complete")
    .slice(-6)
    .map((m) => ({
      role: m.role,
      content: m.content.slice(0, 2000),
      context_dashboard_id: m.contextSnapshot?.dashboardId ?? null,
      entity_refs: (m.citations || []).map((c) => c.ref).slice(0, 10),
    }));
}

export interface SubmitAssistantOptions {
  conversationId?: string | null;
  uploadSessionToken?: string | null;
  uploadIds?: string[];
  externalConsent?: boolean;
}

export async function submitAssistantMessage(
  question: string,
  context: DashboardContext,
  history: AssistantMessage[],
  clientRequestId: string,
  signal: AbortSignal,
  options?: SubmitAssistantOptions,
): Promise<{
  data: ChatApiResponse;
  citations: AssistantCitation[];
}> {
  const payload: Record<string, unknown> = {
    message: question.trim(),
    context: serializeContext(context),
    history: serializeHistory(history),
    client_request_id: clientRequestId,
  };
  if (options?.conversationId) {
    payload.conversation_id = options.conversationId;
  }
  if (options?.uploadSessionToken) {
    payload.upload_session_token = options.uploadSessionToken;
  }
  if (options?.uploadIds && options.uploadIds.length > 0) {
    payload.upload_ids = options.uploadIds;
  }
  if (options?.externalConsent) {
    payload.external_consent = true;
  }

  const resp = await fetch("/api/v1/ai/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify(payload),
  });

  if (!resp.ok) {
    let code = `http_${resp.status}`;
    let msg = `Chat request failed (HTTP ${resp.status}).`;
    try {
      const body = (await resp.json()) as {
        error?: { code?: string; message?: string };
        detail?: { code?: string; message?: string };
      };
      const errObj = body.error || body.detail;
      if (errObj?.code) code = errObj.code;
      if (errObj?.message) msg = errObj.message;
    } catch {
      // keep fallback
    }
    throw new ChatApiError(resp.status, code, msg);
  }

  const data = (await resp.json()) as ChatApiResponse;
  const citations: AssistantCitation[] = (data.citations || []).map((c) => ({
    ref: c.source_ref,
    label: c.label,
    sourceType: c.kind,
    route: c.route ?? undefined,
  }));
  return { data, citations };
}

export function normalizeSuggestions(raw: unknown): FollowUpSuggestion[] {
  if (!Array.isArray(raw)) return [];
  const out: FollowUpSuggestion[] = [];
  const seen = new Set<string>();
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const rec = item as Record<string, unknown>;
    const sid = typeof rec.suggestion_id === "string" ? rec.suggestion_id.trim() : "";
    const label = typeof rec.label === "string" ? rec.label.trim() : "";
    const question = typeof rec.question === "string" ? rec.question.trim() : "";
    const intent = typeof rec.intent === "string" ? rec.intent.trim() : "";
    if (!sid || !label || !question || !intent || seen.has(sid)) continue;
    seen.add(sid);
    out.push({
      suggestion_id: sid.slice(0, 64),
      label: label.slice(0, 80),
      question: question.slice(0, 240),
      dashboard:
        typeof rec.dashboard === "string"
          ? (rec.dashboard as FollowUpSuggestion["dashboard"])
          : null,
      intent,
      grounding_level:
        rec.grounding_level === "evidence" ||
        rec.grounding_level === "capability" ||
        rec.grounding_level === "app_help"
          ? rec.grounding_level
          : "capability",
      entity_refs: Array.isArray(rec.entity_refs)
        ? rec.entity_refs.filter((v): v is string => typeof v === "string").slice(0, 4)
        : [],
      evidence_refs: Array.isArray(rec.evidence_refs)
        ? rec.evidence_refs.filter((v): v is string => typeof v === "string").slice(0, 4)
        : [],
    });
    if (out.length >= 3) break;
  }
  return out;
}

export async function fetchInitialSuggestions(
  ctx: DashboardContext,
  signal?: AbortSignal,
): Promise<FollowUpSuggestion[]> {
  const params = new URLSearchParams({
    dashboard_id: ctx.dashboardId,
    route: ctx.route || "/",
  });
  if (ctx.caseId !== undefined) params.set("case_id", String(ctx.caseId));
  if (ctx.workflowId !== undefined) params.set("workflow_id", String(ctx.workflowId));
  if (ctx.experimentId !== undefined) params.set("experiment_id", String(ctx.experimentId));

  try {
    const resp = await fetch(`/api/v1/ai/suggestions?${params.toString()}`, {
      method: "GET",
      signal,
    });
    if (!resp.ok) return [];
    const body = (await resp.json()) as { suggestions?: unknown };
    return normalizeSuggestions(body.suggestions);
  } catch {
    return [];
  }
}
