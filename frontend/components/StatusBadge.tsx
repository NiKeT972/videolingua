const STYLES: Record<string, string> = {
  queued: "bg-slate-100 text-muted",
  running: "bg-action/10 text-action",
  completed: "bg-ok/10 text-ok",
  failed: "bg-bad/10 text-bad",
};

const LABELS: Record<string, string> = {
  queued: "Waiting",
  running: "Dubbing",
  completed: "Ready",
  failed: "Failed",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`shrink-0 rounded px-2 py-0.5 text-xs font-medium ${STYLES[status] ?? STYLES.queued}`}>
      {LABELS[status] ?? status}
    </span>
  );
}
