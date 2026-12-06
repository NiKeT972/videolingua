"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Health, type JobSummary, type Language } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function Home() {
  const router = useRouter();
  const [languages, setLanguages] = useState<Language[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [offline, setOffline] = useState(false);

  const [file, setFile] = useState<File | null>(null);
  const [target, setTarget] = useState("hi");
  const [source, setSource] = useState("auto");
  const [gender, setGender] = useState("female");
  const [voice, setVoice] = useState("auto");
  const [subtitles, setSubtitles] = useState(true);
  const [lipsync, setLipsync] = useState(false);
  const [background, setBackground] = useState(0);
  const [glossary, setGlossary] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accessCode, setAccessCode] = useState("");

  useEffect(() => {
    try {
      setAccessCode(localStorage.getItem("vl-access-code") ?? "");
    } catch {
      /* storage unavailable */
    }
  }, []);

  useEffect(() => {
    Promise.all([api.health(), api.languages(), api.jobs()])
      .then(([h, l, j]) => {
        setHealth(h);
        setLanguages(l);
        setJobs(j);
      })
      .catch(() => setOffline(true));
  }, []);

  const targets = languages.filter((l) => l.available_as_target);
  const targetLang = languages.find((l) => l.code === target);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return setError("Choose a video first.");
    setSubmitting(true);
    setError(null);
    const form = new FormData();
    form.append("video", file);
    form.append("target_language", target);
    form.append("source_language", source);
    form.append("voice_gender", gender);
    form.append("tts_provider", voice);
    form.append("subtitles", String(subtitles));
    form.append("lipsync", String(lipsync));
    form.append("original_audio_volume", String(background / 100));
    form.append("glossary", glossary);
    try {
      try {
        localStorage.setItem("vl-access-code", accessCode);
      } catch {
        /* storage unavailable */
      }
      const job = await api.createJob(form, accessCode || undefined);
      router.push(`/jobs/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
      setSubmitting(false);
    }
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
      <section>
        <h1 className="text-3xl font-semibold tracking-tight text-navy-900">Dub a video</h1>
        <p className="mt-2 max-w-2xl text-slate-600">
          Upload a clip with speech. VideoLingua transcribes it, translates each line, checks the
          translation, voices it in the target language and fits it back to the original timing.
        </p>

        {offline && (
          <div className="mt-6 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
            The backend is not reachable. Start it with{" "}
            <code className="rounded bg-amber-100 px-1">uvicorn videolingua.main:app --port 8000</code>.
          </div>
        )}

        <form onSubmit={submit} className="card mt-6 space-y-6 p-6">
          <div>
            <span className="label">Video</span>
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 px-6 py-8 text-center hover:border-navy-700">
              <input
                type="file"
                accept="video/*"
                className="hidden"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
              {file ? (
                <span className="text-sm font-medium text-navy-900">
                  {file.name} · {(file.size / 1024 / 1024).toFixed(1)} MB
                </span>
              ) : (
                <>
                  <span className="text-sm font-medium text-navy-900">Click to choose a video</span>
                  <span className="mt-1 text-xs text-slate-500">MP4, MOV, MKV or WebM, up to 10 minutes</span>
                </>
              )}
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="source">Spoken language</label>
              <select id="source" className="input" value={source} onChange={(e) => setSource(e.target.value)}>
                <option value="auto">Detect automatically</option>
                {languages.map((l) => (
                  <option key={l.code} value={l.code}>{l.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="target">Dub into</label>
              <select id="target" className="input" value={target} onChange={(e) => setTarget(e.target.value)}>
                {targets.map((l) => (
                  <option key={l.code} value={l.code}>{l.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="gender">Voice</label>
              <select id="gender" className="input" value={gender} onChange={(e) => setGender(e.target.value)}>
                <option value="female">Female</option>
                <option value="male">Male</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="engine">Voice engine</label>
              <select id="engine" className="input" value={voice} onChange={(e) => setVoice(e.target.value)}>
                <option value="auto">Automatic</option>
                {targetLang?.voices.includes("edge") && <option value="edge">Microsoft Edge (free)</option>}
                {targetLang?.voices.includes("sarvam") && <option value="sarvam">Sarvam Bulbul</option>}
                {targetLang?.voices.includes("xtts") && (
                  <option value="xtts">Clone the original voice (XTTS, local)</option>
                )}
              </select>
            </div>
          </div>

          <div>
            <label className="label" htmlFor="bg">
              Keep original audio underneath: {background}%
            </label>
            <input
              id="bg"
              type="range"
              min={0}
              max={30}
              step={5}
              value={background}
              onChange={(e) => setBackground(Number(e.target.value))}
              className="w-full accent-navy-700"
            />
            <p className="mt-1 text-xs text-slate-500">
              0% replaces the audio fully. A little keeps music and ambience, but the original voice stays faintly audible.
            </p>
          </div>

          <div>
            <label className="label" htmlFor="glossary">Glossary (optional)</label>
            <textarea
              id="glossary"
              rows={3}
              className="input font-mono"
              placeholder={"One term per line, e.g.\nVideoLingua = VideoLingua\nquarterly report = तिमाही रिपोर्ट"}
              value={glossary}
              onChange={(e) => setGlossary(e.target.value)}
            />
          </div>

          <div className="flex flex-wrap gap-6 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={subtitles} onChange={(e) => setSubtitles(e.target.checked)} className="accent-navy-700" />
              Subtitles (SRT + VTT, embedded in the MP4)
            </label>
            <label className={`flex items-center gap-2 ${health?.providers.lipsync ? "" : "text-slate-400"}`}>
              <input
                type="checkbox"
                checked={lipsync}
                disabled={!health?.providers.lipsync}
                onChange={(e) => setLipsync(e.target.checked)}
                className="accent-navy-700"
              />
              Lip-sync (cloud, paid{health?.providers.lipsync ? "" : ", not configured"})
            </label>
          </div>

          {health?.access_code_required && (
            <div>
              <label className="label" htmlFor="code">Access code</label>
              <input
                id="code"
                type="password"
                className="input"
                placeholder="Ask Niket for the demo access code"
                value={accessCode}
                onChange={(e) => setAccessCode(e.target.value)}
              />
            </div>
          )}

          {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

          <button
            type="submit"
            disabled={submitting || offline}
            className="w-full rounded-lg bg-navy-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-50"
          >
            {submitting ? "Uploading…" : "Start dubbing"}
          </button>
        </form>
      </section>

      <aside className="space-y-6">
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-navy-900">Backend</h2>
          {health ? (
            <ul className="mt-3 space-y-1.5 text-sm">
              <Check ok={health.ffmpeg} label="FFmpeg" />
              <Check
                ok={health.providers.groq}
                label="Groq (speech + translation)"
                optional={health.engines?.transcribe === "local-whisper"}
              />
              <Check ok={health.providers.sarvam} label="Sarvam (Indian languages)" optional />
              <Check ok={health.providers.edge_tts} label="Edge voices" />
              <Check ok={health.providers.lipsync} label="Lip-sync (fal.ai)" optional />
              {health.engines && (
                <li className="pt-2 text-xs text-slate-500">
                  Speech: {health.engines.transcribe} · Translation: {health.engines.translate}
                  {health.engines.voice_clone ? " · Voice cloning on" : ""}
                </li>
              )}
            </ul>
          ) : (
            <p className="mt-3 text-sm text-slate-500">{offline ? "Offline" : "Checking…"}</p>
          )}
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold text-navy-900">Recent jobs</h2>
          {jobs.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No jobs yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {jobs.map((j) => (
                <li key={j.id}>
                  <Link href={`/jobs/${j.id}`} className="flex items-center justify-between gap-3 py-2.5 text-sm hover:text-navy-700">
                    <span className="truncate">
                      {j.filename} <span className="text-slate-400">→ {j.target_language}</span>
                    </span>
                    <StatusBadge status={j.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </aside>
    </div>
  );
}

function Check({ ok, label, optional }: { ok: boolean; label: string; optional?: boolean }) {
  return (
    <li className="flex items-center gap-2">
      <span className={`h-2 w-2 rounded-full ${ok ? "bg-emerald-500" : optional ? "bg-slate-300" : "bg-red-500"}`} />
      <span className={ok ? "text-slate-700" : "text-slate-400"}>
        {label}
        {!ok && optional && " (optional)"}
      </span>
    </li>
  );
}
