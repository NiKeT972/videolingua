"use client";

import type { Placement, Segment } from "@/lib/api";
import { formatTime } from "@/lib/api";

/**
 * Two lanes on a shared time axis: where the original speaker talked, and where each dubbed
 * line landed. Lines that had to be sped up are drawn in orange; lines that start late show a
 * thin connector back to where they should have started. Click any line to jump the video.
 */
export function Timeline({
  segments,
  placements,
  duration,
  onSeek,
}: {
  segments: Segment[];
  placements: Placement[];
  duration: number;
  onSeek?: (seconds: number) => void;
}) {
  if (!duration || segments.length === 0) return null;
  const pct = (t: number) => `${Math.min(100, (t / duration) * 100)}%`;
  const byId = new Map(segments.map((s) => [s.id, s]));
  const step = duration > 300 ? 60 : duration > 90 ? 15 : duration > 30 ? 5 : 2;
  const ticks = Array.from({ length: Math.floor(duration / step) + 1 }, (_, i) => i * step);

  return (
    <figure className="rounded-xl border border-edge bg-panel p-5">
      <figcaption className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-semibold">How the dub lines up with the original</span>
        <span className="flex gap-4 text-[13px] text-muted">
          <Legend className="bg-violet" label="Original speech" />
          <Legend className="bg-amber" label="Dubbed line" />
          <Legend className="bg-hot" label="Sped up to fit" />
        </span>
      </figcaption>

      <div className="grid grid-cols-[72px_1fr] items-center gap-y-2 text-[13px]">
        <span className="text-muted">Original</span>
        <Lane>
          {segments.map((s) => (
            <Bar
              key={s.id}
              left={pct(s.start)}
              width={pct(s.end - s.start)}
              className="bg-violet hover:brightness-110"
              label={`${formatTime(s.start)}  ${s.text}`}
              onClick={() => onSeek?.(s.start)}
            />
          ))}
        </Lane>

        <span className="text-muted">Dubbed</span>
        <Lane>
          {placements.map((p) => {
            const seg = byId.get(p.segment_id);
            const fast = p.tempo > 1.12;
            return (
              <span key={p.segment_id}>
                {p.drift > 0.25 && seg && (
                  <span
                    aria-hidden="true"
                    className="absolute top-1/2 h-px bg-bad/60"
                    style={{ left: pct(seg.start), width: pct(p.drift) }}
                  />
                )}
                <Bar
                  left={pct(p.start)}
                  width={pct(p.duration)}
                  className={fast ? "bg-hot hover:brightness-110" : "bg-amber hover:brightness-110"}
                  label={`${formatTime(p.start)}  ${seg?.translation ?? ""}${
                    p.tempo > 1.001 ? `  (played at ${p.tempo.toFixed(2)}x)` : ""
                  }${p.drift > 0.25 ? `  (${p.drift.toFixed(1)} s late)` : ""}`}
                  onClick={() => onSeek?.(p.start)}
                />
              </span>
            );
          })}
        </Lane>

        <span />
        <div className="relative h-4 text-[11px] text-muted">
          {ticks.map((t) => (
            <span key={t} className="absolute -translate-x-1/2" style={{ left: pct(t) }}>
              {formatTime(t).replace(/\.\d$/, "")}
            </span>
          ))}
        </div>
      </div>
    </figure>
  );
}

function Lane({ children }: { children: React.ReactNode }) {
  return <div className="relative h-7 rounded bg-raised">{children}</div>;
}

function Bar({
  left,
  width,
  className,
  label,
  onClick,
}: {
  left: string;
  width: string;
  className: string;
  label: string;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      className={`absolute top-1 bottom-1 min-w-[3px] rounded-sm ${className}`}
      style={{ left, width }}
    />
  );
}

function Legend({ className, label }: { className: string; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={`h-2.5 w-2.5 rounded-sm ${className}`} />
      {label}
    </span>
  );
}
