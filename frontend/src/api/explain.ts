/** Typed Phase 3 frontend client for POST /api/v1/ai/explain. */

export type ExplanationType =
  | "workflow"
  | "mutation"
  | "finding"
  | "detection_miss"
  | "metrics"
  | "comparison";

export type AiStatus =
  | "validated"
  | "unavailable"
  | "rate_limited"
  | "provider_error"
  | "validation_failed";

export type ValidationStatus = "passed" | "failed" | "skipped";

export type GroundTruthStatus =
  | "available"
  | "not_applicable"
  | "custom_unvalidated"
  | "needs_review"
  | "missing";

export interface ExplainRequest {
  explanation_type: ExplanationType;
  context: Record<string, unknown>;
}

export interface ProvenanceInfo {
  classification: string;
  allowed_for_ai: boolean;
  workflow_part: string | null;
  experiment_source: string | null;
  reason: string;
}

export interface ScopeMetadata {
  scope_ref: string;
  part: "A" | "B" | "synthetic";
  experiment_id: number | null;
  tolerance: string | null;
  ground_truth_status: GroundTruthStatus;
  metric_definitions: string[];
}

export interface EvidenceEntityRef {
  ref: string;
  entity_type: string;
  entity_id: number | string;
  label: string;
}

export interface MetricEvidence {
  metric_id: string;
  name: string;
  value: number | null;
  numerator: number | null;
  denominator: number | null;
  source: string;
  scope_ref: string;
  entity_ref: string | null;
  weakness_class: string | null;
}

export interface EvidenceBundle {
  evidence_status: "verified";
  explanation_type: ExplanationType;
  context: Record<string, unknown>;
  provenance: ProvenanceInfo;
  scope: ScopeMetadata;
  entities: EvidenceEntityRef[];
  metrics: MetricEvidence[];
  evidence_refs: string[];
  limitations: string[];
  truncated: boolean;
}

export interface MetricClaimRef {
  metric_id: string;
  metric_name: string;
  scanner_id: number | null;
  experiment_id: number | null;
  tolerance: string | null;
  weakness_class: string | null;
  claimed_value: number | null;
}

export interface ExplanationClaim {
  claim_id: string;
  claim_type: "evidence_observation" | "metric_statement" | "interpretation" | "limitation";
  statement: string;
  cited_refs: string[];
  entity_refs: string[];
  metric_ref: MetricClaimRef | null;
}

export interface ProviderExplanationOutput {
  summary: string;
  claims: ExplanationClaim[];
  limitations_acknowledged: string[];
  uncertainty: string | null;
}

export interface RenderedMetricClaim {
  metric_id: string;
  metric_name: string;
  scanner_id: number | null;
  experiment_id: number | null;
  tolerance: string | null;
  weakness_class: string | null;
  authoritative_value: number | null;
  numerator: number | null;
  denominator: number | null;
  source: string;
}

export interface ValidationCategoryResult {
  category:
    | "schema"
    | "citation"
    | "numerical"
    | "entity"
    | "scope"
    | "metric_association";
  passed: boolean;
  errors: string[];
}

export interface ValidationReport {
  passed: boolean;
  categories: ValidationCategoryResult[];
  note: string;
}

export interface ExplainResponse {
  evidence_status: "verified";
  ai_status: AiStatus;
  validation_status: ValidationStatus;
  explanation_type: ExplanationType;
  evidence: EvidenceBundle;
  explanation: ProviderExplanationOutput | null;
  rendered_metrics: RenderedMetricClaim[];
  validation: ValidationReport | null;
  limitations: string[];
  call_id: number | null;
  error: { code?: string; message?: string } | null;
}

export class ExplainApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ExplainApiError";
    this.status = status;
    this.code = code;
  }
}

const VALID_AI_STATUSES = new Set<string>([
  "validated",
  "unavailable",
  "rate_limited",
  "provider_error",
  "validation_failed",
]);

export async function explainEvidence(
  request: ExplainRequest,
  signal?: AbortSignal,
): Promise<ExplainResponse> {
  const resp = await fetch("/api/v1/ai/explain", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });

  let data: unknown = null;
  try {
    data = await resp.json();
  } catch {
    data = null;
  }

  if (!resp.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? (data as { detail?: { code?: string; message?: string } }).detail
        : undefined;
    const code =
      typeof detail?.code === "string" ? detail.code : `http_${resp.status}`;
    const message =
      typeof detail?.message === "string"
        ? detail.message
        : `Explanation request failed (HTTP ${resp.status}).`;
    throw new ExplainApiError(resp.status, code, message);
  }

  if (
    !data ||
    typeof data !== "object" ||
    (data as { evidence_status?: unknown }).evidence_status !== "verified" ||
    !VALID_AI_STATUSES.has(String((data as { ai_status?: unknown }).ai_status))
  ) {
    throw new ExplainApiError(
      502,
      "unexpected_response",
      "Received an unexpected or malformed explanation payload.",
    );
  }

  return data as ExplainResponse;
}
