export interface UploadItemDto {
  upload_uid: string;
  display_name: string;
  media_kind: "yaml" | "json" | "sarif" | "markdown" | "text" | "pdf" | "image";
  declared_mime: string;
  detected_mime: string;
  size_bytes: number;
  sha256: string;
  status: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface UploadSessionDto {
  session_token: string;
  status: string;
  total_bytes: number;
  file_count: number;
  expires_at: string;
  external_provider_configured: boolean;
  external_consent_required: boolean;
  limits: Record<string, number>;
  items: UploadItemDto[];
}

export class UploadApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function parseError(resp: Response, fallback: string): Promise<UploadApiError> {
  let code = `http_${resp.status}`;
  let message = fallback;
  try {
    const body = (await resp.json()) as {
      error?: { code?: string; message?: string };
      detail?: { code?: string; message?: string };
    };
    const errObj = body.error || body.detail;
    if (errObj?.code) code = errObj.code;
    if (errObj?.message) message = errObj.message;
  } catch {
    // keep fallback
  }
  return new UploadApiError(resp.status, code, message);
}

export async function createOrResumeUploadSession(
  existingToken?: string | null,
): Promise<UploadSessionDto> {
  const resp = await fetch("/api/v1/ai/uploads/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(existingToken ? { session_token: existingToken } : {}),
  });
  if (!resp.ok) {
    throw await parseError(resp, `Failed to initialize upload session (HTTP ${resp.status}).`);
  }
  return (await resp.json()) as UploadSessionDto;
}

export async function uploadAssistantFile(
  sessionToken: string,
  file: File,
): Promise<UploadItemDto> {
  const form = new FormData();
  form.append("file", file);
  const resp = await fetch("/api/v1/ai/uploads", {
    method: "POST",
    headers: { "X-Upload-Session-Token": sessionToken },
    body: form,
  });
  if (!resp.ok) {
    throw await parseError(resp, `Failed to upload ${file.name} (HTTP ${resp.status}).`);
  }
  return (await resp.json()) as UploadItemDto;
}

export async function deleteAssistantUpload(
  sessionToken: string,
  uploadUid: string,
): Promise<void> {
  const resp = await fetch(`/api/v1/ai/uploads/${encodeURIComponent(uploadUid)}`, {
    method: "DELETE",
    headers: { "X-Upload-Session-Token": sessionToken },
  });
  if (!resp.ok && resp.status !== 404) {
    throw await parseError(resp, `Failed to remove upload (HTTP ${resp.status}).`);
  }
}

export async function deleteAssistantUploadSession(sessionToken: string): Promise<void> {
  const resp = await fetch("/api/v1/ai/uploads/sessions/current", {
    method: "DELETE",
    headers: { "X-Upload-Session-Token": sessionToken },
  });
  if (!resp.ok && resp.status !== 404) {
    throw await parseError(resp, `Failed to clear upload session (HTTP ${resp.status}).`);
  }
}

export function sendUploadSessionExpireBeacon(sessionToken: string): void {
  if (typeof navigator === "undefined" || typeof navigator.sendBeacon !== "function") {
    return;
  }
  try {
    const blob = new Blob([JSON.stringify({ session_token: sessionToken })], {
      type: "application/json",
    });
    navigator.sendBeacon("/api/v1/ai/uploads/sessions/expire", blob);
  } catch {
    // best-effort browser-close cleanup
  }
}
