"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, formatTime, type Job, type QAIssue, type Stage } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

const TIMING_LABELS: Record<string, string> = {
  segments: "Lines voiced",
  sped_up: "Lines sped up",
  mean_tempo: "Average speed",
  max_tempo: "Fastest line",
  max_drift_seconds: "Max delay (s)",
  late_lines: "Lines > 0.25 s late",
};

export default function JobPage() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);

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
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load job.");
      }
    };
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [id]);

  if (error) return <p className="text-red-700">{error}</p>;
  if (!job) return <p className="text-slate-500">Loading…</p>;

  const video = job.artifacts["Lip-synced video"] ?? job.artifacts["Dubbed video"];
  const target = job.options.target_language;
  const vtt = job.artifacts[`Subtitles ${target} (VTT)`];
  const issuesBySegment = new Map<number, QAIssue[]>();
  job.qa?.issues.forEach((i) => {
    if (i.segment_id !== null) issuesBySegment.set(i.segment_id, [...(issuesBySegment.get(i.segment_id) ?? []), i]);
  });

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link href="/" className="text-sm text-slate-500 hover:text-navy-700">← New dub</Link>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-900">{job.filename}</h1>
          <p className="mt-1 text-sm text-slate-600">
            {job.detected_language ?? job.options.source_language} → {target}
            {job.duration_seconds ? ` · ${formatTime(job.duration_seconds)}` : ""}
            {Object.keys(job.providers).length > 0 &&
              ` · ${Object.entries(job.providers).map(([k, v]) => `${k}: ${v}`).join(", ")}`}
          </p>
        </div>
        <StatusBadge status={job.status} />
      </div>

      {job.status === "failed" && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <p className="font-semibold">The job failed.</p>
          <p className="mt-1 whitespace-pre-wrap">{job.error}</p>
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-[1fr_300px]">
        <div className="space-y-8">
          {video ? (
            <div className="card overflow-hidden">
              <video controls crossOrigin="anonymous" className="aspect-video w-full bg-black" src={api.fileUrl(job.id, video)}>
                {vtt && <track kind="subtitles" srcLang={target} label={target} src={api.fileUrl(job.id, vtt)} default />}
              </video>
            </div>
          ) : (
            job.status !== "failed" && (
              <div className="card grid aspect-video place-items-center text-sm text-slate-500">
                <div className="w-2/3">
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full bg-navy-700 transition-all" style={{ width: `${Math.round(job.progress * 100)}%` }} />
                  </div>
                  <p className="mt-3 text-center">Working… {Math.round(job.progress * 100)}%</p>
                </div>
              </div>
            )
          )}

          {job.segments.length > 0 && (
            <div className="card overflow-hidden">
              <div className="border-b border-slate-200 px-5 py-3">
                <h2 className="text-sm font-semibold text-navy-900">Transcript and translation</h2>
              </div>
              <div className="max-h-[480px] overflow-y-auto">
                <table className="w-full text-sm">
                  <tbody className="divide-y divide-slate-100">
                    {job.segments.map((s) => (
                      <tr key={s.id} className="align-top">
                        <td className="w-20 px-4 py-3 font-mono text-xs text-slate-400">{formatTime(s.start)}</td>
                        <td className="px-4 py-3 text-slate-600">{s.text}</td>
                        <td className="px-4 py-3">
                          {s.translation || <span className="text-slate-400">—</span>}
                          {issuesBySegment.get(s.id)?.map((i, n) => (
                            <p key={n} className={`mt-1 text-xs ${i.severity === "error" ? "text-red-600" : i.severity === "warning" ? "text-amber-700" : "text-slate-500"}`}>
                              {i.message}
                            </p>
                          ))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        <aside className="space-y-6">
          <div className="card p-5">
            <h2 className="text-sm font-semibold text-navy-900">Pipeline</h2>
            <ol className="mt-3 space-y-2">
              {job.stages.map((s) => <StageRow key={s.key} stage={s} />)}
            </ol>
          </div>

          {job.qa && (
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-navy-900">Translation QA</h2>
              <p className="mt-2 text-3xl font-semibold text-navy-900">
                {job.qa.score}
                <span className="text-base font-normal text-slate-400">/100</span>
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {job.qa.counts.error ?? 0} errors · {job.qa.counts.warning ?? 0} warnings · {job.qa.counts.info ?? 0} notes
              </p>
            </div>
          )}

          {Object.keys(job.timing).length > 1 && (
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-navy-900">Timing fit</h2>
              <dl className="mt-3 space-y-1.5 text-sm">
                {Object.entries(TIMING_LABELS).map(([k, label]) =>
                  k in job.timing ? (
                    <div key={k} className="flex justify-between">
                      <dt className="text-slate-500">{label}</dt>
                      <dd className="font-medium">{k.includes("tempo") ? `${job.timing[k]}x` : job.timing[k]}</dd>
                    </div>
                  ) : null,
                )}
              </dl>
            </div>
          )}

          {Object.keys(job.artifacts).length > 0 && (
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-navy-900">Downloads</h2>
              <ul className="mt-3 space-y-1.5 text-sm">
                {Object.entries(job.artifacts).map(([label, name]) => (
                  <li key={name}>
                    <a href={api.fileUrl(job.id, name)} className="text-navy-700 hover:underline" download>
                      {label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

const DOT: Record<Stage["status"], string> = {
  pending: "border-slate-300 bg-white",
  running: "border-navy-700 bg-navy-700 animate-pulse",
  done: "border-emerald-500 bg-emerald-500",
  skipped: "border-slate-300 bg-slate-200",
  failed: "border-red-500 bg-red-500",
};

function StageRow({ stage }: { stage: Stage }) {
  return (
    <li className="flex items-center justify-between gap-3 text-sm">
      <span className="flex items-center gap-2.5">
        <span className={`h-2.5 w-2.5 rounded-full border-2 ${DOT[stage.status]}`} />
        <span className={stage.status === "pending" || stage.status === "skipped" ? "text-slate-400" : "text-slate-800"}>
          {stage.label}
        </span>
      </span>
      <span className="text-xs text-slate-400">
        {stage.status === "skipped" ? stage.detail || "skipped" : stage.seconds !== null ? `${stage.seconds}s` : ""}
      </span>
    </li>
  );
}
