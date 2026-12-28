import { useRef, useState } from "react";
import { useAIAssistant } from "../../context/AIAssistantContext";
import { MAX_ASSISTANT_QUESTION_LENGTH } from "../../types/assistant";

const ACCEPTED_UPLOAD_TYPES =
  ".yaml,.yml,.json,.sarif,.md,.markdown,.txt,.log,.pdf,.png,.jpg,.jpeg,.webp";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function AssistantComposer() {
  const {
    requestStatus,
    submitQuestion,
    cancelActiveRequest,
    uploads,
    uploading,
    uploadError,
    externalConsentRequired,
    externalConsent,
    setExternalConsent,
    attachFiles,
    removeUpload,
  } = useAIAssistant();
  const [draft, setDraft] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const isPending = requestStatus === "pending";
  const trimmed = draft.trim();

  async function handleSubmit(e?: React.FormEvent) {
    if (e) e.preventDefault();
    if (isPending) return;
    if (!trimmed) {
      setValidationError("Enter a question before sending.");
      return;
    }
    if (trimmed.length > MAX_ASSISTANT_QUESTION_LENGTH) {
      setValidationError(
        `Question exceeds ${MAX_ASSISTANT_QUESTION_LENGTH} characters.`,
      );
      return;
    }
    setValidationError(null);
    const toSend = trimmed;
    setDraft("");
    await submitQuestion(toSend);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSubmit();
    }
  }

  return (
    <form
      className="ai-sidebar-composer"
      onSubmit={handleSubmit}
      data-testid="ai-sidebar-composer"
    >
      <div className="ai-composer-box">
        <label htmlFor="gamut-ai-composer-input" className="sr-only">
          Ask GAMuT AI about the current dashboard
        </label>
        <textarea
          id="gamut-ai-composer-input"
          className="ai-composer-textarea"
          rows={2}
          maxLength={MAX_ASSISTANT_QUESTION_LENGTH}
          placeholder="Ask GAMuT AI about this page..."
          value={draft}
          onChange={(e) => {
            setDraft(e.target.value);
            if (validationError) setValidationError(null);
          }}
          onKeyDown={handleKeyDown}
          disabled={isPending}
          data-testid="ai-composer-input"
        />
      {uploads.length > 0 && (
        <div className="ai-upload-tray" data-testid="ai-upload-tray">
          {uploads.map((item) => (
            <div
              key={item.uploadUid}
              className="ai-upload-chip"
              data-testid={`ai-upload-chip-${item.uploadUid}`}
            >
              {item.previewUrl && (
                <img
                  src={item.previewUrl}
                  alt={item.displayName}
                  className="ai-upload-thumb"
                />
              )}
              <span className="ai-upload-name" title={item.displayName}>
                {item.displayName}
              </span>
              <span className="muted ai-upload-size">{formatBytes(item.sizeBytes)}</span>
              <button
                type="button"
                className="ai-upload-remove"
                aria-label={`Remove ${item.displayName}`}
                onClick={() => void removeUpload(item.uploadUid)}
                disabled={isPending || uploading}
                data-testid={`ai-upload-remove-${item.uploadUid}`}
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}
      {externalConsentRequired && uploads.length > 0 && (
        <label className="ai-upload-consent" data-testid="ai-upload-consent-label">
          <input
            type="checkbox"
            checked={externalConsent}
            onChange={(e) => setExternalConsent(e.target.checked)}
            disabled={isPending}
            data-testid="ai-upload-consent-checkbox"
          />
          <span>
            Allow sending attached session files/images to the configured external AI provider
          </span>
        </label>
      )}
      {(validationError || uploadError) && (
        <div className="ai-composer-error" role="alert" data-testid="ai-upload-error">
          {validationError || uploadError}
        </div>
      )}
      <div className="ai-composer-actions">
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept={ACCEPTED_UPLOAD_TYPES}
          className="sr-only"
          aria-label="Attach files or images"
          data-testid="ai-attachment-input"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) {
              void attachFiles(e.target.files);
              e.target.value = "";
            }
          }}
        />
        <button
          type="button"
          className="btn btn-sm"
          disabled={isPending || uploading}
          onClick={() => fileInputRef.current?.click()}
          title="Attach YAML, JSON, SARIF, Markdown, TXT, PDF, or image files (session-scoped)"
          data-testid="ai-attachment-btn"
        >
          {uploading ? "Uploading..." : "Attach"}
        </button>
        <div className="ai-composer-right">
          <span className="muted ai-char-count">
            {draft.length}/{MAX_ASSISTANT_QUESTION_LENGTH}
          </span>
          {isPending ? (
            <button
              type="button"
              className="btn btn-sm"
              onClick={cancelActiveRequest}
              data-testid="ai-composer-cancel-btn"
            >
              Stop
            </button>
          ) : (
            <button
              type="submit"
              className="btn btn-sm btn-primary ai-send-btn"
              disabled={!trimmed}
              data-testid="ai-composer-send-btn"
            >
              Send
            </button>
          )}
        </div>
      </div>
      </div>
    </form>
  );
}
