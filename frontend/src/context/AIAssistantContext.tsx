import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  ChatApiError,
  fetchInitialSuggestions,
  normalizeSuggestions,
  submitAssistantMessage,
} from "../api/assistant";
import type { ExplainResponse } from "../api/explain";
import {
  UploadApiError,
  createOrResumeUploadSession,
  deleteAssistantUpload,
  deleteAssistantUploadSession,
  sendUploadSessionExpireBeacon,
  uploadAssistantFile,
} from "../api/uploads";
import {
  MAX_ASSISTANT_QUESTION_LENGTH,
  type AssistantCitation,
  type AssistantMessage,
  type AssistantRequestStatus,
  type DashboardContext,
  type FollowUpSuggestion,
  type LauncherPosition,
  type UploadedAttachment,
} from "../types/assistant";

export const LAUNCHER_STORAGE_KEY = "gamut-ai-launcher-pos";
export const LAUNCHER_SIZE = 52;
export const LAUNCHER_VIEWPORT_MARGIN = 16;

const DEFAULT_CONTEXT: DashboardContext = {
  dashboardId: "guide",
  dashboardLabel: "Overview",
  route: "/",
  part: "reference",
};

function generateConversationId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `conv-${crypto.randomUUID()}`;
  }
  return `conv-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function clampLauncherCoords(
  x: number,
  y: number,
  viewportWidth: number,
  viewportHeight: number,
): { x: number; y: number } {
  const maxX = Math.max(
    LAUNCHER_VIEWPORT_MARGIN,
    viewportWidth - LAUNCHER_SIZE - LAUNCHER_VIEWPORT_MARGIN,
  );
  const maxY = Math.max(
    LAUNCHER_VIEWPORT_MARGIN,
    viewportHeight - LAUNCHER_SIZE - LAUNCHER_VIEWPORT_MARGIN,
  );
  const safeX = Number.isFinite(x) ? x : maxX;
  const safeY = Number.isFinite(y) ? y : maxY;
  return {
    x: Math.round(Math.min(Math.max(safeX, LAUNCHER_VIEWPORT_MARGIN), maxX)),
    y: Math.round(Math.min(Math.max(safeY, LAUNCHER_VIEWPORT_MARGIN), maxY)),
  };
}

function loadInitialLauncherPosition(): LauncherPosition {
  if (typeof window === "undefined") {
    return { mode: "default" };
  }
  try {
    const raw = window.localStorage.getItem(LAUNCHER_STORAGE_KEY);
    if (!raw) return { mode: "default" };
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed !== "object" ||
      parsed === null ||
      !("x" in parsed) ||
      !("y" in parsed)
    ) {
      return { mode: "default" };
    }
    const rec = parsed as { x: unknown; y: unknown; v?: unknown };
    if (typeof rec.x !== "number" || typeof rec.y !== "number") {
      return { mode: "default" };
    }
    if (!Number.isFinite(rec.x) || !Number.isFinite(rec.y)) {
      return { mode: "default" };
    }
    const clamped = clampLauncherCoords(
      rec.x,
      rec.y,
      window.innerWidth,
      window.innerHeight,
    );
    return { mode: "custom", x: clamped.x, y: clamped.y };
  } catch {
    return { mode: "default" };
  }
}

function saveLauncherPosition(pos: LauncherPosition): void {
  if (typeof window === "undefined") return;
  try {
    if (pos.mode === "default") {
      window.localStorage.removeItem(LAUNCHER_STORAGE_KEY);
    } else {
      window.localStorage.setItem(
        LAUNCHER_STORAGE_KEY,
        JSON.stringify({ v: 1, x: pos.x, y: pos.y }),
      );
    }
  } catch {
    // Ignore storage quota or privacy-mode errors.
  }
}

interface AIAssistantContextValue {
  isOpen: boolean;
  launcherPosition: LauncherPosition;
  dashboardContext: DashboardContext;
  messages: AssistantMessage[];
  initialSuggestions: FollowUpSuggestion[];
  requestStatus: AssistantRequestStatus;
  activeRequestId: string | null;
  openAssistant: () => void;
  closeAssistant: () => void;
  toggleAssistant: () => void;
  moveLauncher: (x: number, y: number) => void;
  resetLauncherPosition: () => void;
  setDashboardContext: (next: DashboardContext) => void;
  updateDashboardContext: (patch: Partial<DashboardContext>) => void;
  appendMessage: (msg: AssistantMessage) => void;
  submitQuestion: (rawQuestion: string) => Promise<void>;
  executeSuggestion: (
    suggestion: FollowUpSuggestion,
    sourceMessageId?: string,
  ) => Promise<void>;
  importExplanationToSidebar: (
    title: string,
    data: ExplainResponse,
    snapshot?: DashboardContext,
  ) => void;
  cancelActiveRequest: () => void;
  clearConversation: () => void;
  launcherButtonRef: React.RefObject<HTMLButtonElement>;
  uploads: UploadedAttachment[];
  uploading: boolean;
  uploadError: string | null;
  externalConsentRequired: boolean;
  externalConsent: boolean;
  setExternalConsent: (next: boolean) => void;
  attachFiles: (files: FileList | File[]) => Promise<void>;
  removeUpload: (uploadUid: string) => Promise<void>;
  clearUploads: () => Promise<void>;
}

const AIAssistantContext = createContext<AIAssistantContextValue | null>(null);

export function AIAssistantProvider({ children }: { children: ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);
  const [launcherPosition, setLauncherPosition] = useState<LauncherPosition>(
    loadInitialLauncherPosition,
  );
  const [dashboardContext, setDashboardContextState] =
    useState<DashboardContext>(DEFAULT_CONTEXT);
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [requestStatus, setRequestStatus] =
    useState<AssistantRequestStatus>("idle");
  const [activeRequestId, setActiveRequestId] = useState<string | null>(null);
  const [uploads, setUploads] = useState<UploadedAttachment[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [externalConsentRequired, setExternalConsentRequired] = useState(false);
  const [externalConsent, setExternalConsent] = useState(false);

  const launcherButtonRef = useRef<HTMLButtonElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const reqSeqRef = useRef<number>(0);
  const conversationIdRef = useRef<string>(generateConversationId());
  const mountedRef = useRef<boolean>(true);
  const [initialSuggestions, setInitialSuggestions] = useState<FollowUpSuggestion[]>([]);
  const contextRef = useRef<DashboardContext>(DEFAULT_CONTEXT);
  const messagesRef = useRef<AssistantMessage[]>([]);
  messagesRef.current = messages;
  const uploadSessionTokenRef = useRef<string | null>(null);
  const uploadsRef = useRef<UploadedAttachment[]>([]);
  uploadsRef.current = uploads;
  const externalConsentRef = useRef<boolean>(false);
  externalConsentRef.current = externalConsent;

  useEffect(() => {
    mountedRef.current = true;
    const handleUnload = () => {
      if (uploadSessionTokenRef.current) {
        sendUploadSessionExpireBeacon(uploadSessionTokenRef.current);
      }
    };
    window.addEventListener("pagehide", handleUnload);
    window.addEventListener("beforeunload", handleUnload);
    return () => {
      mountedRef.current = false;
      window.removeEventListener("pagehide", handleUnload);
      window.removeEventListener("beforeunload", handleUnload);
      for (const u of uploadsRef.current) {
        if (u.previewUrl) URL.revokeObjectURL(u.previewUrl);
      }
      if (abortRef.current) {
        abortRef.current.abort();
        abortRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (messages.length > 0) return;
    const ac = new AbortController();
    void fetchInitialSuggestions(dashboardContext, ac.signal).then((items) => {
      if (mountedRef.current && !ac.signal.aborted) {
        setInitialSuggestions(items);
      }
    });
    return () => ac.abort();
  }, [
    dashboardContext.dashboardId,
    dashboardContext.route,
    dashboardContext.caseId,
    dashboardContext.workflowId,
    dashboardContext.experimentId,
    messages.length,
  ]);

  // Re-clamp custom launcher position on viewport resize / orientation change.
  useEffect(() => {
    function handleResize() {
      setLauncherPosition((prev) => {
        if (prev.mode !== "custom") return prev;
        const clamped = clampLauncherCoords(
          prev.x,
          prev.y,
          window.innerWidth,
          window.innerHeight,
        );
        if (clamped.x === prev.x && clamped.y === prev.y) return prev;
        const next: LauncherPosition = {
          mode: "custom",
          x: clamped.x,
          y: clamped.y,
        };
        saveLauncherPosition(next);
        return next;
      });
    }
    window.addEventListener("resize", handleResize);
    window.addEventListener("orientationchange", handleResize);
    return () => {
      window.removeEventListener("resize", handleResize);
      window.removeEventListener("orientationchange", handleResize);
    };
  }, []);

  useEffect(() => {
    if (messages.length > 0) return;
    const ac = new AbortController();
    void fetchInitialSuggestions(dashboardContext, ac.signal).then((items) => {
      if (mountedRef.current && !ac.signal.aborted) {
        setInitialSuggestions(items);
      }
    });
    return () => ac.abort();
  }, [
    dashboardContext.dashboardId,
    dashboardContext.route,
    dashboardContext.caseId,
    dashboardContext.workflowId,
    dashboardContext.experimentId,
    messages.length,
  ]);

  const cancelActiveRequest = useCallback(() => {
    reqSeqRef.current += 1;
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (!mountedRef.current) return;
    setActiveRequestId(null);
    setRequestStatus((prev) => (prev === "pending" ? "cancelled" : prev));
    setMessages((prev) =>
      prev.map((m) =>
        m.status === "pending"
          ? {
              ...m,
              status: "cancelled",
              content: m.content || "Request cancelled.",
            }
          : m,
      ),
    );
  }, []);

  const openAssistant = useCallback(() => setIsOpen(true), []);

  const closeAssistant = useCallback(() => {
    setIsOpen(false);
    cancelActiveRequest();
  }, [cancelActiveRequest]);

  const toggleAssistant = useCallback(() => {
    setIsOpen((prev) => {
      if (prev) {
        cancelActiveRequest();
      }
      return !prev;
    });
  }, [cancelActiveRequest]);

  const moveLauncher = useCallback((x: number, y: number) => {
    const vw = typeof window !== "undefined" ? window.innerWidth : 1280;
    const vh = typeof window !== "undefined" ? window.innerHeight : 800;
    const clamped = clampLauncherCoords(x, y, vw, vh);
    const next: LauncherPosition = {
      mode: "custom",
      x: clamped.x,
      y: clamped.y,
    };
    setLauncherPosition(next);
    saveLauncherPosition(next);
  }, []);

  const resetLauncherPosition = useCallback(() => {
    const next: LauncherPosition = { mode: "default" };
    setLauncherPosition(next);
    saveLauncherPosition(next);
  }, []);

  const setDashboardContext = useCallback(
    (next: DashboardContext) => {
      const prev = contextRef.current;
      const prevJson = JSON.stringify(prev);
      const nextJson = JSON.stringify(next);
      if (prevJson === nextJson) return;

      const entityOrRouteChanged =
        prev.dashboardId !== next.dashboardId ||
        prev.route !== next.route ||
        prev.workflowId !== next.workflowId ||
        prev.caseId !== next.caseId ||
        prev.findingId !== next.findingId ||
        prev.experimentId !== next.experimentId;

      if (entityOrRouteChanged && abortRef.current) {
        cancelActiveRequest();
      }

      contextRef.current = next;
      setDashboardContextState(next);
    },
    [cancelActiveRequest],
  );

  const updateDashboardContext = useCallback(
    (patch: Partial<DashboardContext>) => {
      const merged: DashboardContext = {
        ...contextRef.current,
        ...patch,
      };
      setDashboardContext(merged);
    },
    [setDashboardContext],
  );

  const appendMessage = useCallback((msg: AssistantMessage) => {
    setMessages((prev) => [...prev, msg]);
  }, []);

  const attachFiles = useCallback(async (files: FileList | File[]) => {
    const list = Array.from(files);
    if (list.length === 0) return;
    setUploading(true);
    setUploadError(null);
    try {
      const sess = await createOrResumeUploadSession(uploadSessionTokenRef.current);
      uploadSessionTokenRef.current = sess.session_token;
      setExternalConsentRequired(Boolean(sess.external_consent_required));
      for (const file of list) {
        const dto = await uploadAssistantFile(sess.session_token, file);
        if (!mountedRef.current) return;
        const previewUrl =
          dto.media_kind === "image" ? URL.createObjectURL(file) : undefined;
        setUploads((prev) => [
          ...prev,
          {
            uploadUid: dto.upload_uid,
            displayName: dto.display_name,
            mediaKind: dto.media_kind,
            detectedMime: dto.detected_mime,
            sizeBytes: dto.size_bytes,
            previewUrl,
            metadata: dto.metadata,
          },
        ]);
      }
    } catch (err: unknown) {
      if (!mountedRef.current) return;
      const msg =
        err instanceof UploadApiError
          ? `${err.message} (${err.code})`
          : err instanceof Error
            ? err.message
            : "File upload failed.";
      setUploadError(msg);
    } finally {
      if (mountedRef.current) setUploading(false);
    }
  }, []);

  const removeUpload = useCallback(async (uploadUid: string) => {
    const token = uploadSessionTokenRef.current;
    setUploadError(null);
    setUploads((prev) => {
      const target = prev.find((u) => u.uploadUid === uploadUid);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((u) => u.uploadUid !== uploadUid);
    });
    if (token) {
      try {
        await deleteAssistantUpload(token, uploadUid);
      } catch (err: unknown) {
        if (mountedRef.current && err instanceof Error) {
          setUploadError(err.message);
        }
      }
    }
  }, []);

  const clearUploads = useCallback(async () => {
    const token = uploadSessionTokenRef.current;
    uploadSessionTokenRef.current = null;
    setUploadError(null);
    setExternalConsent(false);
    setUploads((prev) => {
      for (const u of prev) {
        if (u.previewUrl) URL.revokeObjectURL(u.previewUrl);
      }
      return [];
    });
    if (token) {
      try {
        await deleteAssistantUploadSession(token);
      } catch {
        // best-effort cleanup
      }
    }
  }, []);

  const clearConversation = useCallback(() => {
    cancelActiveRequest();
    conversationIdRef.current = generateConversationId();
    setMessages([]);
    setRequestStatus("idle");
    void clearUploads();
  }, [cancelActiveRequest, clearUploads]);

  const submitQuestion = useCallback(
    async (rawQuestion: string) => {
      const trimmed = rawQuestion.trim();
      if (!trimmed || trimmed.length > MAX_ASSISTANT_QUESTION_LENGTH) {
        return;
      }
      if (abortRef.current) {
        return;
      }

      const seq = reqSeqRef.current + 1;
      reqSeqRef.current = seq;
      const reqId = `req-${seq}-${Date.now()}`;
      const snapshot: DashboardContext = JSON.parse(
        JSON.stringify(contextRef.current),
      ) as DashboardContext;
      const controller = new AbortController();
      abortRef.current = controller;

      const nowIso = new Date().toISOString();
      const userMsg: AssistantMessage = {
        id: `u-${seq}-${Date.now()}`,
        role: "user",
        content: trimmed,
        createdAt: nowIso,
        status: "complete",
        contextSnapshot: snapshot,
      };
      const pendingId = `a-${seq}-${Date.now()}`;
      const pendingMsg: AssistantMessage = {
        id: pendingId,
        role: "assistant",
        content: "Checking dashboard context and assistant capabilities...",
        createdAt: nowIso,
        status: "pending",
        contextSnapshot: snapshot,
      };

      const historySnapshot = messagesRef.current;
      setActiveRequestId(reqId);
      setRequestStatus("pending");
      setMessages((prev) => [...prev, userMsg, pendingMsg]);

      try {
        const { data, citations } = await submitAssistantMessage(
          trimmed,
          snapshot,
          historySnapshot,
          reqId,
          controller.signal,
          {
            conversationId: conversationIdRef.current,
            uploadSessionToken: uploadSessionTokenRef.current,
            uploadIds: uploadsRef.current.map((u) => u.uploadUid),
            externalConsent: externalConsentRef.current,
          },
        );
        if (
          !mountedRef.current ||
          controller.signal.aborted ||
          seq !== reqSeqRef.current
        ) {
          return;
        }
        const isErr = data.status === "error" || data.status === "rate_limited";
        setRequestStatus(isErr ? "error" : "idle");
        setActiveRequestId(null);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === pendingId
              ? {
                  ...m,
                  role: "assistant",
                  status: isErr ? "error" : "complete",
                  content: data.answer,
                  intent: data.intent,
                  answerMode: data.answer_mode,
                  retrievalMode: data.retrieval_mode ?? undefined,
                  limitations: data.limitations,
                  contextSnapshot: snapshot,
                  citations,
                  followUpSuggestions: normalizeSuggestions(data.follow_up_suggestions),
                  renderedMetrics: data.rendered_metrics,
                  report: data.report ?? undefined,
                }
              : m,
          ),
        );
      } catch (err: unknown) {
        if (!mountedRef.current || seq !== reqSeqRef.current) {
          return;
        }
        if (err instanceof DOMException && err.name === "AbortError") {
          setRequestStatus("cancelled");
          setActiveRequestId(null);
          return;
        }
        const errText =
          err instanceof ChatApiError
            ? `${err.message} (${err.code})`
            : err instanceof Error
              ? err.message
              : "Assistant request failed.";
        setRequestStatus("error");
        setActiveRequestId(null);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === pendingId
              ? {
                  ...m,
                  role: "system",
                  status: "error",
                  content: errText,
                }
              : m,
          ),
        );
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
        }
      }
    },
    [],
  );

  const executeSuggestion = useCallback(
    async (suggestion: FollowUpSuggestion, sourceMessageId?: string) => {
      if (abortRef.current !== null) return;
      if (
        suggestion.dashboard !== null &&
        suggestion.dashboard !== contextRef.current.dashboardId
      ) {
        return;
      }
      if (sourceMessageId) {
        const lastAssistant = [...messagesRef.current]
          .reverse()
          .find((m) => m.role === "assistant" && m.status === "complete");
        if (!lastAssistant || lastAssistant.id !== sourceMessageId) {
          return;
        }
        const exists = (lastAssistant.followUpSuggestions || []).some(
          (s) => s.suggestion_id === suggestion.suggestion_id,
        );
        if (!exists) {
          return;
        }
      }
      await submitQuestion(suggestion.question);
    },
    [submitQuestion],
  );

  const importExplanationToSidebar = useCallback(
    (title: string, data: ExplainResponse, snapshot?: DashboardContext) => {
      const citations: AssistantCitation[] = (data.evidence?.evidence_refs || []).map(
        (ref) => ({
          ref,
          sourceType: ref.split(":")[0] || "evidence",
        }),
      );
      const summary =
        data.ai_status === "validated" &&
        data.validation_status === "passed" &&
        data.explanation
          ? data.explanation.summary
          : data.error?.message ||
            `Explanation status: ${data.ai_status} (${data.validation_status}).`;

      const msg: AssistantMessage = {
        id: `exp-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        role: "assistant",
        content: `${title}: ${summary}`,
        createdAt: new Date().toISOString(),
        status: data.ai_status === "validated" ? "complete" : "error",
        contextSnapshot: snapshot ?? contextRef.current,
        citations,
        explainData: data,
      };
      setMessages((prev) => [...prev, msg]);
      setIsOpen(true);
    },
    [],
  );

  const value = useMemo<AIAssistantContextValue>(
    () => ({
      isOpen,
      launcherPosition,
      dashboardContext,
      messages,
      initialSuggestions,
      requestStatus,
      activeRequestId,
      openAssistant,
      closeAssistant,
      toggleAssistant,
      moveLauncher,
      resetLauncherPosition,
      setDashboardContext,
      updateDashboardContext,
      appendMessage,
      submitQuestion,
      executeSuggestion,
      importExplanationToSidebar,
      cancelActiveRequest,
      clearConversation,
      launcherButtonRef,
      uploads,
      uploading,
      uploadError,
      externalConsentRequired,
      externalConsent,
      setExternalConsent,
      attachFiles,
      removeUpload,
      clearUploads,
    }),
    [
      isOpen,
      launcherPosition,
      dashboardContext,
      messages,
      initialSuggestions,
      requestStatus,
      activeRequestId,
      openAssistant,
      closeAssistant,
      toggleAssistant,
      moveLauncher,
      resetLauncherPosition,
      setDashboardContext,
      updateDashboardContext,
      appendMessage,
      submitQuestion,
      executeSuggestion,
      importExplanationToSidebar,
      cancelActiveRequest,
      clearConversation,
      uploads,
      uploading,
      uploadError,
      externalConsentRequired,
      externalConsent,
      attachFiles,
      removeUpload,
      clearUploads,
    ],
  );

  return (
    <AIAssistantContext.Provider value={value}>
      {children}
    </AIAssistantContext.Provider>
  );
}

export function useOptionalAIAssistant(): AIAssistantContextValue | null {
  return useContext(AIAssistantContext);
}

export function useAIAssistant(): AIAssistantContextValue {
  const ctx = useContext(AIAssistantContext);
  if (!ctx) {
    throw new Error("useAIAssistant must be used within AIAssistantProvider");
  }
  return ctx;
}
