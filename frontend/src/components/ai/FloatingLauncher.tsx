import { useRef, useState } from "react";
import {
  LAUNCHER_SIZE,
  LAUNCHER_VIEWPORT_MARGIN,
  useAIAssistant,
} from "../../context/AIAssistantContext";

const DRAG_THRESHOLD_PX = 5;
const KEYBOARD_STEP_PX = 16;
const KEYBOARD_FAST_STEP_PX = 48;

export default function FloatingLauncher() {
  const {
    isOpen,
    launcherPosition,
    toggleAssistant,
    moveLauncher,
    launcherButtonRef,
  } = useAIAssistant();

  const [isDragging, setIsDragging] = useState(false);
  const dragStateRef = useRef<{
    pointerId: number;
    startX: number;
    startY: number;
    originLeft: number;
    originTop: number;
    moved: boolean;
  } | null>(null);
  const suppressNextClickRef = useRef(false);

  function getCurrentOrigin(el: HTMLButtonElement): { left: number; top: number } {
    if (launcherPosition.mode === "custom") {
      return { left: launcherPosition.x, top: launcherPosition.y };
    }
    const rect = el.getBoundingClientRect();
    return { left: rect.left, top: rect.top };
  }

  function handlePointerDown(e: React.PointerEvent<HTMLButtonElement>) {
    if (e.button !== 0 && e.pointerType === "mouse") return;
    const el = e.currentTarget;
    const origin = getCurrentOrigin(el);
    dragStateRef.current = {
      pointerId: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      originLeft: origin.left,
      originTop: origin.top,
      moved: false,
    };
    try {
      el.setPointerCapture(e.pointerId);
    } catch {
      // Ignore if pointer capture is unsupported in synthetic test environments.
    }
  }

  function handlePointerMove(e: React.PointerEvent<HTMLButtonElement>) {
    const st = dragStateRef.current;
    if (!st || st.pointerId !== e.pointerId) return;
    const dx = e.clientX - st.startX;
    const dy = e.clientY - st.startY;
    if (!st.moved && Math.hypot(dx, dy) >= DRAG_THRESHOLD_PX) {
      st.moved = true;
      setIsDragging(true);
    }
    if (st.moved) {
      moveLauncher(st.originLeft + dx, st.originTop + dy);
    }
  }

  function endPointerDrag(e: React.PointerEvent<HTMLButtonElement>, cancelled: boolean) {
    const st = dragStateRef.current;
    if (!st || st.pointerId !== e.pointerId) return;
    if (st.moved && !cancelled) {
      suppressNextClickRef.current = true;
    }
    dragStateRef.current = null;
    setIsDragging(false);
    try {
      if (e.currentTarget.hasPointerCapture(e.pointerId)) {
        e.currentTarget.releasePointerCapture(e.pointerId);
      }
    } catch {
      // Ignore release errors.
    }
  }

  function handleClick() {
    if (suppressNextClickRef.current) {
      suppressNextClickRef.current = false;
      return;
    }
    toggleAssistant();
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLButtonElement>) {
    const step = e.shiftKey ? KEYBOARD_FAST_STEP_PX : KEYBOARD_STEP_PX;
    if (
      e.key === "ArrowLeft" ||
      e.key === "ArrowRight" ||
      e.key === "ArrowUp" ||
      e.key === "ArrowDown"
    ) {
      e.preventDefault();
      const origin = getCurrentOrigin(e.currentTarget);
      let nextX = origin.left;
      let nextY = origin.top;
      if (e.key === "ArrowLeft") nextX -= step;
      if (e.key === "ArrowRight") nextX += step;
      if (e.key === "ArrowUp") nextY -= step;
      if (e.key === "ArrowDown") nextY += step;
      moveLauncher(nextX, nextY);
    }
  }

  const posStyle: React.CSSProperties =
    launcherPosition.mode === "custom"
      ? {
          left: `${launcherPosition.x}px`,
          top: `${launcherPosition.y}px`,
          right: "auto",
          bottom: "auto",
          width: `${LAUNCHER_SIZE}px`,
          height: `${LAUNCHER_SIZE}px`,
        }
      : {
          right: `${LAUNCHER_VIEWPORT_MARGIN + 8}px`,
          bottom: `${LAUNCHER_VIEWPORT_MARGIN + 8}px`,
          width: `${LAUNCHER_SIZE}px`,
          height: `${LAUNCHER_SIZE}px`,
        };

  return (
    <button
      ref={launcherButtonRef}
      type="button"
      className={`ai-floating-launcher ${isOpen ? "is-open" : ""} ${isDragging ? "is-dragging" : ""}`}
      style={posStyle}
      data-testid="ai-floating-launcher"
      aria-label={isOpen ? "Close GAMuT AI Assistant" : "Open GAMuT AI Assistant"}
      aria-expanded={isOpen}
      aria-controls="gamut-ai-sidebar"
      title="GAMuT AI Assistant (drag or use arrow keys to move)"
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={(e) => endPointerDrag(e, false)}
      onPointerCancel={(e) => endPointerDrag(e, true)}
      onClick={handleClick}
      onKeyDown={handleKeyDown}
    >
      <svg
        width="22"
        height="22"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z" />
        <path d="M5 17l.9 2.1L8 20l-2.1.9L5 23l-.9-2.1L2 20l2.1-.9L5 17z" />
      </svg>
    </button>
  );
}
