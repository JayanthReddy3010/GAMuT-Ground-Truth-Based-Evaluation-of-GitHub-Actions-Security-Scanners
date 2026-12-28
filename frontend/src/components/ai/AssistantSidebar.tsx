import { useEffect, useRef } from "react";
import { useAIAssistant } from "../../context/AIAssistantContext";
import AssistantCapabilityNotice from "./AssistantCapabilityNotice";
import AssistantComposer from "./AssistantComposer";
import AssistantContextHeader from "./AssistantContextHeader";
import AssistantMessageList from "./AssistantMessageList";

export default function AssistantSidebar() {
  const {
    isOpen,
    dashboardContext,
    messages,
    closeAssistant,
    clearConversation,
    resetLauncherPosition,
    launcherButtonRef,
  } = useAIAssistant();

  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    closeBtnRef.current?.focus();

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        // Yield Escape to higher-priority modal dialogs (e.g., FindingModal).
        if (document.querySelector(".modal-backdrop")) {
          return;
        }
        e.preventDefault();
        closeAssistant();
        launcherButtonRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, closeAssistant, launcherButtonRef]);

  if (!isOpen) return null;

  return (
    <aside
      id="gamut-ai-sidebar"
      className="ai-assistant-sidebar"
      role="complementary"
      aria-label="GAMuT AI Assistant"
      data-testid="ai-assistant-sidebar"
    >
      <div className="ai-sidebar-header">
        <div className="ai-sidebar-title-wrap">
          <span className="ai-sparkle-badge" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <defs>
                <linearGradient id="gamutSparkleGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#7aa7ff" />
                  <stop offset="50%" stopColor="#a78bfa" />
                  <stop offset="100%" stopColor="#f28bc3" />
                </linearGradient>
              </defs>
              <path
                d="M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4L12 2Z"
                fill="url(#gamutSparkleGrad)"
              />
            </svg>
          </span>
          <div>
            <h2 className="ai-sidebar-title">GAMuT AI</h2>
            <div className="ai-sidebar-subtitle">Research Assistant</div>
          </div>
        </div>
        <div className="ai-sidebar-header-actions">
          <button
            type="button"
            className="btn btn-sm ai-header-btn"
            onClick={resetLauncherPosition}
            title="Reset floating launcher to bottom-right"
            aria-label="Reset floating launcher position"
            data-testid="ai-reset-launcher-btn"
          >
            Reset pin
          </button>
          <button
            type="button"
            className="btn btn-sm ai-header-btn"
            onClick={clearConversation}
            disabled={messages.length === 0}
            data-testid="ai-clear-chat-btn"
          >
            Clear
          </button>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn btn-sm ai-header-btn ai-close-btn"
            aria-label="Close GAMuT AI Assistant"
            onClick={() => {
              closeAssistant();
              launcherButtonRef.current?.focus();
            }}
            data-testid="ai-close-sidebar-btn"
          >
            ✕
          </button>
        </div>
      </div>

      <AssistantContextHeader context={dashboardContext} />
      <AssistantCapabilityNotice />
      <AssistantMessageList messages={messages} />
      <AssistantComposer />
    </aside>
  );
}
