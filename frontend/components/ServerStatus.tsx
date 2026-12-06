"use client";

import { retryHealth, useHealth } from "@/lib/useHealth";

export function ServerStatus() {
  const s = useHealth();
  const view = {
    checking: { dot: "bg-muted", text: "Connecting" },
    waking: { dot: "bg-amber animate-pulse", text: "Server waking up" },
    ready: { dot: "bg-ok", text: "Ready" },
    down: { dot: "bg-bad", text: "Server offline" },
  }[s.phase];

  return (
    <span className="flex items-center gap-2 text-muted" role="status" aria-live="polite">
      <span className={`h-2 w-2 rounded-full ${view.dot}`} />
      {view.text}
      {s.phase === "down" && (
        <button onClick={retryHealth} className="ml-1 text-fg underline underline-offset-2">
          Retry
        </button>
      )}
    </span>
  );
}
