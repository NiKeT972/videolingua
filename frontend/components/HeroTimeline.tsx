/**
 * A miniature editing timeline: the original English track, the Hindi dub underneath it,
 * a playhead sweeping across once, and the subtitle switching to the dubbed line.
 * Waveforms are deterministic so server and client render the same SVG.
 */
function wave(seed: number, n: number, quiet: [number, number][]): number[] {
  let x = seed;
  return Array.from({ length: n }, (_, i) => {
    x = (x * 9301 + 49297) % 233280;
    const silent = quiet.some(([a, b]) => i >= a && i < b);
    const envelope = 0.45 + 0.55 * Math.abs(Math.sin(i / 5.3));
    return silent ? 0.05 : Math.max(0.12, (x / 233280) * envelope);
  });
}

const BARS = 88;
const ORIGINAL = wave(7, BARS, [[0, 3], [30, 36], [61, 66], [84, 88]]);
const DUB = wave(19, BARS, [[0, 4], [32, 37], [63, 67], [86, 88]]);

function Track({ label, color, values }: { label: string; color: string; values: number[] }) {
  return (
    <div className="grid grid-cols-[64px_1fr] items-center gap-3">
      <span className="text-[12px] text-muted">{label}</span>
      <svg viewBox={`0 0 ${BARS * 4} 40`} preserveAspectRatio="none" className="h-10 w-full" aria-hidden="true">
        {values.map((v, i) => (
          <rect key={i} x={i * 4} y={20 - v * 18} width="2.4" height={Math.max(1.5, v * 36)} rx="1" fill={color} />
        ))}
      </svg>
    </div>
  );
}

export function HeroTimeline() {
  return (
    <figure className="relative rounded-xl border border-edge bg-panel p-4 shadow-[0_30px_60px_-30px_rgba(0,0,0,0.8)]">
      <div className="mb-3 flex items-center justify-between text-[12px] text-muted">
        <span>product_launch.mp4</span>
        <span>00:00 to 00:24</span>
      </div>
      <div className="relative space-y-2">
        <Track label="English" color="#8b7cf6" values={ORIGINAL} />
        <Track label="हिन्दी dub" color="#f5a524" values={DUB} />
        <span
          aria-hidden="true"
          className="playhead absolute top-[-6px] bottom-[-6px] w-px bg-fg"
          style={{ left: "calc(64px + 12px + (100% - 76px) * 0.72)" }}
        >
          <span className="absolute -top-1 -left-[4px] h-2 w-2 rotate-45 bg-fg" />
        </span>
      </div>
      <figcaption className="mt-5 space-y-1.5 rounded-lg bg-canvas/70 px-4 py-3 text-center">
        <p className="text-[13px] text-muted">We built this for every language you speak.</p>
        <p lang="hi" className="caption-dub text-lg font-semibold">
          हमने इसे आपकी हर भाषा के लिए बनाया है।
        </p>
      </figcaption>
    </figure>
  );
}
