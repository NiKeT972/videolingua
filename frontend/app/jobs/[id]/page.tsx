"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, formatTime, type Job, type QAIssue, type Stage } from "@/lib/api";
import { NATIVE, STAGE_HELP } from "@/lib/languages";
import { StatusBadge } from "@/components/StatusBadge";
import { Timeline } from "@/components/Timeline";

const LANG_NAMES: Record<string, string> = {
  en: "English", hi: "Hindi", mr: "Marathi", bn: "Bengali", gu: "Gujarati", kn: "Kannada",
  ml: "Malayalam", ta: "Tamil", te: "Telugu", pa: "Punjabi", od: "Odia", fr: "French",
  es: "Spanish", de: "German", ja: "Japanese",
};

const PROVIDER_NAMES: Record<string, string> = {
  "groq-whisper": "Whisper (Groq)",
  "local-whisper": "Whisper (on this computer)",
  sarvam: "Sarvam Translate",
  "groq-llm": "GPT-OSS 120B (Groq)",
  "local-indictrans2": "IndicTrans2 (on this computer)",
  "edge-tts": "Microsoft neural voice",
  "sarvam-bulbul": "Sarvam Bulbul",
  "local-xtts-clone": "XTTS voice clone",
  "fal-sync-lipsync": "Sync Lipsync 2.0",
};

const DOWNLOAD_ORDER = ["Lip-synced video", "Dubbed video", "Dubbed audio"];

export default function JobPage() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now() / 1000);
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let cancelled = false;
    const poll = async () => {
      try {
        const j = await api.job(id);
        if (cancelled) return;
        setJob(j);
        if (j.status === "queued" || j.status === "running") timer = setTimeout(poll, 1500);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load this dub.");
      }
    };
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [id]);

  const active = job?.status === "queued" || job?.status === "running";
  useEffect(() => {
    if (!active) return;
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, [active]);

  if (error)
    return (
      <Shell>
        <p className="rounded-md bg-bad/10 p-4 text-bad">
          {error === "Job not found."
            ? "This dub no longer exists. The free server clears old dubs when it restarts."
            : error}
        </p>
        <Link href="/" className="mt-4 inline-block font-medium text-action hover:underline">
          Start a new dub
        </Link>
      </Shell>
    );
  if (!job)
    return (
      <Shell>
        <p className="text-muted">Loading the dub…</p>
      </Shell>
    );

  const target = job.options.target_language;
  const source = job.detected_language ?? (job.options.source_language === "auto" ? null : job.options.source_language);
  const video = job.artifacts["Lip-synced video"] ?? job.artifacts["Dubbed video"];
  const vtt = job.artifacts[`Subtitles ${target} (VTT)`];
  const current = job.stages.find((s) => s.status === "running") ?? job.stages.find((s) => s.status === "pending");
  const elapsed = (active ? now : job.updated_at) - job.created_at;

  const issues = new Map<number, QAIssue[]>();
  job.qa?.issues.forEach((i) => {
    if (i.segment_id !== null) issues.set(i.segment_id, [...(issues.get(i.segment_id) ?? []), i]);
  });

  const seek = (t: number) => {
    if (!videoRef.current) return;
    videoRef.current.currentTime = t;
    videoRef.current.play().catch(() => {});
  };

  const downloads = Object.entries(job.artifacts).sort(([a], [b]) => {
    const ia = DOWNLOAD_ORDER.indexOf(a);
    const ib = DOWNLOAD_ORDER.indexOf(b);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });

  return (
    <Shell>
      <Link href="/" className="text-sm text-muted hover:text-action">
        ← New dub
      </Link>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold tracking-tight sm:text-3xl">{job.filename}</h1>
          <p className="mt-1 text-muted">
            {source ? LANG_NAMES[source] ?? source : "Detecting language"} to{" "}
            <span lang={target} className="font-medium text-ink">
              {LANG_NAMES[target]} ({NATIVE[target]})
            </span>
            {job.duration_seconds ? `, ${formatTime(job.duration_seconds)} of video` : ""}
          </p>
        </div>
        <div className="flex items-center gap-3 text-sm text-muted">
          {elapsed > 0 && <span>{active ? "Running for" : "Took"} {Math.round(elapsed)} s</span>}
          <StatusBadge status={job.status} />
        </div>
      </div>

      <Stepper stages={job.stages} />

      {job.status === "failed" && (
        <div role="alert" className="mt-6 rounded-lg border border-bad/30 bg-bad/5 p-4 text-sm">
          <p className="font-semibold text-bad">The dub stopped at “{job.stages.find((s) => s.status === "failed")?.label ?? "a step"}”.</p>
          <p className="mt-1 whitespace-pre-wrap text-ink">{job.error}</p>
          <Link href="/" className="mt-3 inline-block font-medium text-action hover:underline">
            Try another video
          </Link>
        </div>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_300px]">
        <div className="min-w-0 space-y-6">
          {video ? (
            <video
              ref={videoRef}
              controls
              crossOrigin="anonymous"
              className="aspect-video w-full rounded-xl bg-ink"
              src={api.fileUrl(job.id, video)}
            >
              {vtt && <track kind="subtitles" srcLang={target} label={LANG_NAMES[target]} src={api.fileUrl(job.id, vtt)} default />}
            </video>
          ) : (
            active && (
              <div className="grid aspect-video place-items-center rounded-xl bg-ink px-6 text-center text-white">
                <div className="w-full max-w-sm">
                  <p className="text-lg font-semibold">{current?.label ?? "Starting"}</p>
                  <p className="mt-1 text-sm text-white/60">{current ? STAGE_HELP[current.key] : "Queued"}</p>
                  <div className="mt-5 h-1.5 overflow-hidden rounded-full bg-white/15">
                    <div
                      className="h-full bg-saffron transition-[width] duration-700"
                      style={{ width: `${Math.max(4, Math.round(job.progress * 100))}%` }}
                    />
                  </div>
                  <p className="mt-2 text-xs text-white/50">Short clips usually take 1 to 3 minutes</p>
                </div>
              </div>
            )
          )}

          {job.placements?.length > 0 && job.duration_seconds && (
            <Timeline segments={job.segments} placements={job.placements} duration={job.duration_seconds} onSeek={seek} />
          )}

          {job.segments.length > 0 && (
            <section className="overflow-hidden rounded-xl border border-line bg-white">
              <h2 className="border-b border-line px-5 py-3.5 font-semibold">Line by line</h2>
              <div className="max-h-[520px] overflow-y-auto">
                <table className="w-full text-[15px]">
                  <thead className="sticky top-0 bg-paper text-left text-[13px] text-muted">
                    <tr>
                      <th className="w-16 px-4 py-2 font-medium">Time</th>
                      <th className="px-4 py-2 font-medium">{source ? LANG_NAMES[source] : "Original"}</th>
                      <th className="px-4 py-2 font-medium">{LANG_NAMES[target]}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {job.segments.map((s) => (
                      <tr key={s.id} className="align-top">
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => seek(s.start)}
                            disabled={!video}
                            className="text-sm text-action enabled:hover:underline disabled:text-muted"
                          >
                            {formatTime(s.start)}
                          </button>
                        </td>
                        <td className="px-4 py-3 text-muted">{s.text}</td>
                        <td className="px-4 py-3" lang={target}>
                          {s.translation || <span className="text-muted">Not translated</span>}
                          {issues.get(s.id)?.map((i, n) => (
                            <p
                              key={n}
                              className={`mt-1 text-[13px] ${
                                i.severity === "error" ? "text-bad" : i.severity === "warning" ? "text-[#9a5b06]" : "text-muted"
                              }`}
                            >
                              {i.message}
                            </p>
                          ))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>

        <aside className="space-y-8">
          {job.qa && <QaPanel job={job} />}

          {Object.keys(job.timing).length > 1 && (
            <section>
              <h2 className="font-semibold">Timing</h2>
              <p className="mt-1 text-sm text-muted">
                {job.timing.sped_up
                  ? `${job.timing.sped_up} of ${job.timing.segments} lines were sped up to fit, at most ${job.timing.max_tempo}x.`
                  : "Every line fit without speeding up."}{" "}
                {job.timing.late_lines
                  ? `${job.timing.late_lines} started late, by up to ${job.timing.max_drift_seconds} s.`
                  : "None started late."}
              </p>
            </section>
          )}

          {downloads.length > 0 && (
            <section>
              <h2 className="font-semibold">Downloads</h2>
              <ul className="mt-2 space-y-1.5">
                {downloads.map(([label, name], i) => (
                  <li key={name}>
                    <a
                      href={api.fileUrl(job.id, name)}
                      download
                      className={
                        i === 0
                          ? "flex w-full items-center justify-center rounded-md bg-action px-4 py-2.5 text-sm font-semibold text-white hover:bg-action-dark"
                          : "text-sm text-action hover:underline"
                      }
                    >
                      {i === 0 ? `Download ${label.toLowerCase()}` : label}
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {Object.keys(job.providers).length > 0 && (
            <section>
              <h2 className="font-semibold">Made with</h2>
              <dl className="mt-2 space-y-1 text-sm">
                {Object.entries(job.providers).map(([stage, p]) => (
                  <div key={stage} className="flex justify-between gap-3">
                    <dt className="text-muted capitalize">{stage === "voice" ? "Voice" : stage}</dt>
                    <dd className="text-right">{PROVIDER_NAMES[p] ?? p}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
        </aside>
      </div>
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-10">{children}</div>;
}

function Stepper({ stages }: { stages: Stage[] }) {
  return (
    <ol className="mt-6 grid grid-cols-4 gap-x-2 gap-y-4 sm:grid-cols-8" aria-label="Progress">
      {stages.map((s) => {
        const tone = {
          done: "bg-ok",
          running: "bg-action animate-pulse",
          failed: "bg-bad",
          skipped: "bg-line",
          pending: "bg-line",
        }[s.status];
        return (
          <li key={s.key} className="min-w-0">
            <span className={`block h-1.5 rounded-full ${tone}`} />
            <span
              className={`mt-2 block truncate text-[13px] ${
                s.status === "running" ? "font-semibold text-ink" : s.status === "pending" || s.status === "skipped" ? "text-muted" : "text-ink"
              }`}
            >
              {s.label}
            </span>
            <span className="block text-[11px] text-muted">
              {s.status === "skipped" ? "Off" : s.status === "done" && s.seconds !== null ? `${s.seconds.toFixed(1)} s` : s.status === "running" ? "Working" : " "}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function QaPanel({ job }: { job: Job }) {
  const qa = job.qa!;
  const errors = qa.counts.error ?? 0;
  const warnings = qa.counts.warning ?? 0;
  const color = qa.score >= 90 ? "text-ok" : qa.score >= 70 ? "text-[#9a5b06]" : "text-bad";
  return (
    <section>
      <h2 className="font-semibold">Translation check</h2>
      <p className={`mt-1 text-4xl font-semibold tracking-tight ${color}`}>
        {qa.score}
        <span className="text-lg font-normal text-muted"> / 100</span>
      </p>
      <p className="mt-1 text-sm text-muted">
        {errors === 0 && warnings === 0
          ? "No problems found."
          : `${errors ? `${errors} line${errors > 1 ? "s" : ""} need fixing` : ""}${errors && warnings ? ", " : ""}${
              warnings ? `${warnings} to review` : ""
            }. They are marked in the table.`}
      </p>
    </section>
  );
}
