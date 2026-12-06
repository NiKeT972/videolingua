"use client";

import { retryHealth, useHealth } from "@/lib/useHealth";

export function ServerStatus() {
  const s = useHealth();
  const view = {
    checking: { dot: "bg-white/40", text: "Connecting" },
    waking: { dot: "bg-saffron animate-pulse", text: "Server waking up" },
    ready: { dot: "bg-ok", text: "Ready" },
    down: { dot: "bg-bad", text: "Server offline" },
  }[s.phase];

  return (
    <span className="flex items-center gap-2 text-white/80" role="status" aria-live="polite">
      <span className={`h-2 w-2 rounded-full ${view.dot}`} />
      {view.text}
      {s.phase === "down" && (
        <button onClick={retryHealth} className="ml-1 text-white underline underline-offset-2">
          Retry
        </button>
      )}
    </span>
  );
}
