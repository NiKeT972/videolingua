"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, formatTime, timeAgo, type JobSummary, type Language } from "@/lib/api";
import { NATIVE, STAGE_HELP, VOICE_LABELS } from "@/lib/languages";
import { useHealth } from "@/lib/useHealth";
import { StatusBadge } from "@/components/StatusBadge";

const GREETINGS = [
  { text: "Hello", lang: "en" },
  { text: "नमस्ते", lang: "hi" },
  { text: "ನಮಸ್ಕಾರ", lang: "kn" },
  { text: "வணக்கம்", lang: "ta" },
  { text: "নমস্কার", lang: "bn" },
  { text: "Bonjour", lang: "fr" },
];

const MAX_SECONDS = 600;

export default function Home() {
  const router = useRouter();
  const server = useHealth();
  const health = server.phase === "ready" ? server.health : null;

  const [languages, setLanguages] = useState<Language[]>([]);
  const [jobs, setJobs] = useState<JobSummary[]>([]);

  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [videoSeconds, setVideoSeconds] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const [source, setSource] = useState("auto");
  const [target, setTarget] = useState("hi");
  const [gender, setGender] = useState<"female" | "male">("female");
  const [voice, setVoice] = useState("auto");
  const [subtitles, setSubtitles] = useState(true);
  const [lipsync, setLipsync] = useState(false);
  const [background, setBackground] = useState(0);
  const [glossary, setGlossary] = useState("");
  const [accessCode, setAccessCode] = useState("");

  const [uploading, setUploading] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    try {
      setAccessCode(localStorage.getItem("vl-access-code") ?? "");
    } catch {
      /* storage unavailable */
    }
  }, []);

  useEffect(() => {
    if (!health) return;
    api.languages().then(setLanguages).catch(() => {});
    api.jobs().then(setJobs).catch(() => {});
  }, [health]);

  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview]);

  const targetLang = languages.find((l) => l.code === target);
  useEffect(() => {
    if (targetLang && voice !== "auto" && !targetLang.voices.includes(voice)) setVoice("auto");
  }, [targetLang, voice]);

  const groups = useMemo(() => {
    const usable = languages.filter((l) => l.code !== source);
    return {
      indian: usable.filter((l) => l.indic),
      other: usable.filter((l) => !l.indic),
    };
  }, [languages, source]);

  function pickFile(f: File | undefined | null) {
    if (!f) return;
    if (!f.type.startsWith("video/")) {
      setError("That file is not a video. Choose an MP4, MOV, MKV or WebM file.");
      return;
    }
    setError(null);
    setVideoSeconds(null);
    setFile(f);
    setPreview(URL.createObjectURL(f));
  }

  const tooLong = videoSeconds !== null && videoSeconds > MAX_SECONDS;
  const needsCode = Boolean(health?.access_code_required);
  const canSubmit =
    !!file && !!health && !tooLong && uploading === null && (!needsCode || accessCode.trim().length > 0);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !canSubmit) return;
    setError(null);
    setUploading(0);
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
      localStorage.setItem("vl-access-code", accessCode);
    } catch {
      /* storage unavailable */
    }
    try {
      const job = await api.createJob(form, accessCode.trim() || undefined, setUploading);
      router.push(`/jobs/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The upload failed. Try again.");
      setUploading(null);
    }
  }

  return (
    <>
      {/* Hero */}
      <section className="bg-ink text-white">
        <div className="mx-auto grid max-w-6xl gap-10 px-5 pt-14 pb-28 sm:px-8 md:grid-cols-[1.2fr_1fr] md:pt-20">
          <div>
            <h1 className="max-w-xl text-4xl leading-[1.1] font-semibold tracking-tight sm:text-5xl">
              Dub a video into the language your audience speaks.
            </h1>
            <p className="mt-5 max-w-lg text-[17px] leading-relaxed text-white/70">
              Upload a clip. VideoLingua transcribes it, translates every line, checks the translation and
              records it in a new voice, timed to the original speaker. 10 Indian languages and 5 more.
            </p>
          </div>
          <ul aria-label="Greetings in supported languages" className="hidden select-none md:block">
            {GREETINGS.map((g, i) => (
              <li
                key={g.lang}
                lang={g.lang}
                className="script-rise text-right text-[42px] leading-[1.25] font-semibold"
                style={{ animationDelay: `${i * 90}ms`, opacity: 1 - i * 0.14 }}
              >
                {g.text}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <div className="mx-auto -mt-16 grid max-w-6xl gap-8 px-5 pb-16 sm:px-8 lg:grid-cols-[1fr_300px]">
        {/* Form */}
        <form onSubmit={submit} className="rounded-xl border border-line bg-white shadow-[0_1px_2px_rgba(10,27,51,0.06),0_12px_32px_-12px_rgba(10,27,51,0.18)]">
          <Step n={1} title="Choose a video">
            {!file ? (
              <label
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  pickFile(e.dataTransfer.files[0]);
                }}
                className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors ${
                  dragging ? "border-action bg-action/5" : "border-line hover:border-navy-soft"
                }`}
              >
                <input
                  ref={inputRef}
                  type="file"
                  accept="video/*"
                  className="sr-only"
                  onChange={(e) => pickFile(e.target.files?.[0])}
                />
                <UploadIcon />
                <span className="mt-3 text-[15px] font-medium">Drop a video here, or click to browse</span>
                <span className="hint">MP4, MOV, MKV or WebM. Up to 10 minutes and 100 MB. Clear speech works best.</span>
              </label>
            ) : (
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
                <video
                  src={preview ?? undefined}
                  muted
                  playsInline
                  className="aspect-video w-full rounded-md bg-ink object-cover sm:w-56"
                  onLoadedMetadata={(e) => setVideoSeconds(e.currentTarget.duration)}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{file.name}</p>
                  <p className="text-sm text-muted">
                    {(file.size / 1024 / 1024).toFixed(1)} MB
                    {videoSeconds !== null && `, ${formatTime(videoSeconds)} long`}
                  </p>
                  {tooLong && (
                    <p className="mt-1 text-sm text-bad">
                      This video is longer than 10 minutes. Trim it and choose it again.
                    </p>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setFile(null);
                      setPreview(null);
                      setVideoSeconds(null);
                    }}
                    className="mt-2 text-sm font-medium text-action hover:underline"
                  >
                    Choose a different video
                  </button>
                </div>
              </div>
            )}
          </Step>

          <Step n={2} title="Choose the languages">
            <div className="grid gap-5 sm:grid-cols-[220px_1fr]">
              <div>
                <label className="field-label" htmlFor="source">
                  Spoken in the video
                </label>
                <select id="source" className="field" value={source} onChange={(e) => setSource(e.target.value)}>
                  <option value="auto">Detect it for me</option>
                  {languages.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.name}
                    </option>
                  ))}
                </select>
                <fieldset className="mt-5">
                  <legend className="field-label">Voice</legend>
                  <div className="grid grid-cols-2 rounded-md border border-line p-0.5">
                    {(["female", "male"] as const).map((g) => (
                      <button
                        key={g}
                        type="button"
                        aria-pressed={gender === g}
                        onClick={() => setGender(g)}
                        className={`rounded px-3 py-2 text-sm font-medium capitalize ${
                          gender === g ? "bg-navy text-white" : "text-muted hover:text-ink"
                        }`}
                      >
                        {g}
                      </button>
                    ))}
                  </div>
                </fieldset>
              </div>

              <fieldset>
                <legend className="field-label">Dub into</legend>
                {languages.length === 0 ? (
                  <p className="hint">Languages appear once the server is ready.</p>
                ) : (
                  <div className="space-y-4">
                    <LanguageGroup title="Indian languages" langs={groups.indian} value={target} onChange={setTarget} />
                    <LanguageGroup title="Other languages" langs={groups.other} value={target} onChange={setTarget} />
                  </div>
                )}
              </fieldset>
            </div>

            <details className="group mt-6 rounded-lg border border-line">
              <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3 text-sm font-medium">
                More options
                <span className="text-muted transition-transform group-open:rotate-180" aria-hidden="true">
                  ▾
                </span>
              </summary>
              <div className="grid gap-5 border-t border-line px-4 py-5 sm:grid-cols-2">
                <div>
                  <label className="field-label" htmlFor="engine">
                    Voice engine
                  </label>
                  <select id="engine" className="field" value={voice} onChange={(e) => setVoice(e.target.value)}>
                    <option value="auto">{VOICE_LABELS.auto}</option>
                    {targetLang?.voices.map((v) => (
                      <option key={v} value={v}>
                        {VOICE_LABELS[v] ?? v}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="field-label" htmlFor="bg">
                    Keep the original audio underneath ({background}%)
                  </label>
                  <input
                    id="bg"
                    type="range"
                    min={0}
                    max={30}
                    step={5}
                    value={background}
                    onChange={(e) => setBackground(Number(e.target.value))}
                    className="mt-2 w-full accent-navy"
                  />
                  <p className="hint">Keeps music and ambience, but the original voice stays faintly audible.</p>
                </div>
                <div className="sm:col-span-2">
                  <label className="field-label" htmlFor="glossary">
                    Words to translate a fixed way
                  </label>
                  <textarea
                    id="glossary"
                    rows={3}
                    className="field"
                    placeholder={"One per line, like:\nVideoLingua = VideoLingua\nquarterly report = तिमाही रिपोर्ट"}
                    value={glossary}
                    onChange={(e) => setGlossary(e.target.value)}
                  />
                  <p className="hint">Use it for brand names and terms. The check flags lines that ignore it.</p>
                </div>
                <label className="flex items-start gap-2.5 text-sm">
                  <input
                    type="checkbox"
                    checked={subtitles}
                    onChange={(e) => setSubtitles(e.target.checked)}
                    className="mt-0.5 accent-navy"
                  />
                  <span>
                    Add subtitles
                    <span className="block text-muted">Embedded in the video, plus SRT and VTT files</span>
                  </span>
                </label>
                <label className={`flex items-start gap-2.5 text-sm ${health?.providers.lipsync ? "" : "opacity-50"}`}>
                  <input
                    type="checkbox"
                    checked={lipsync}
                    disabled={!health?.providers.lipsync}
                    onChange={(e) => setLipsync(e.target.checked)}
                    className="mt-0.5 accent-navy"
                  />
                  <span>
                    Lip-sync the speaker
                    <span className="block text-muted">
                      {health?.providers.lipsync ? "Runs in the cloud and is billed per minute" : "Not set up on this server"}
                    </span>
                  </span>
                </label>
              </div>
            </details>
          </Step>

          <Step n={3} title="Start" last>
            {needsCode && (
              <div className="mb-4 max-w-sm">
                <label className="field-label" htmlFor="code">
                  Access code
                </label>
                <input
                  id="code"
                  type="password"
                  autoComplete="off"
                  className="field"
                  placeholder="From Niket"
                  value={accessCode}
                  onChange={(e) => setAccessCode(e.target.value)}
                />
                <p className="hint">This demo uses paid APIs, so new dubs need a code. You only enter it once.</p>
              </div>
            )}

            {server.phase !== "ready" && (
              <p className="mb-4 rounded-md bg-saffron/10 px-3.5 py-2.5 text-sm text-ink">
                {server.phase === "down"
                  ? "The server did not respond. Try again in a few minutes."
                  : "The server sleeps when nobody is using it and takes up to a minute to start. You can choose your video meanwhile."}
              </p>
            )}

            {error && (
              <p role="alert" className="mb-4 rounded-md bg-bad/10 px-3.5 py-2.5 text-sm text-bad">
                {error}
              </p>
            )}

            {uploading !== null ? (
              <div aria-live="polite">
                <div className="h-2 overflow-hidden rounded-full bg-line">
                  <div className="h-full bg-action transition-[width]" style={{ width: `${Math.round(uploading * 100)}%` }} />
                </div>
                <p className="mt-2 text-sm text-muted">
                  {uploading < 1 ? `Uploading ${Math.round(uploading * 100)}%` : "Upload done. Starting the dub."}
                </p>
              </div>
            ) : (
              <button
                type="submit"
                disabled={!canSubmit}
                className="w-full rounded-md bg-action px-5 py-3 text-[15px] font-semibold text-white hover:bg-action-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-muted sm:w-auto"
              >
                Start dubbing{targetLang ? ` into ${targetLang.name}` : ""}
              </button>
            )}
          </Step>
        </form>

        {/* Sidebar */}
        <aside className="space-y-10 lg:pt-20">
          <section>
            <h2 className="text-sm font-semibold">Your recent dubs</h2>
            {jobs.length === 0 ? (
              <p className="mt-2 text-sm text-muted">Dubs you start appear here.</p>
            ) : (
              <ul className="mt-2 divide-y divide-line border-y border-line">
                {jobs.slice(0, 6).map((j) => (
                  <li key={j.id}>
                    <Link href={`/jobs/${j.id}`} className="flex items-center justify-between gap-3 py-2.5 text-sm hover:text-action">
                      <span className="min-w-0">
                        <span className="block truncate font-medium">{j.filename}</span>
                        <span className="text-xs text-muted">
                          Into {NATIVE[j.target_language] ?? j.target_language}, {timeAgo(j.created_at)}
                        </span>
                      </span>
                      <StatusBadge status={j.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section>
            <h2 className="text-sm font-semibold">What happens to your video</h2>
            <ol className="mt-3 space-y-3 border-l-2 border-line pl-4 text-sm">
              {["transcribe", "translate", "qa", "voice", "assemble", "mux"].map((k) => (
                <li key={k} className="text-muted">
                  {STAGE_HELP[k]}
                </li>
              ))}
            </ol>
          </section>
        </aside>
      </div>
    </>
  );
}

function Step({ n, title, last, children }: { n: number; title: string; last?: boolean; children: React.ReactNode }) {
  return (
    <section className={`px-5 py-6 sm:px-8 sm:py-7 ${last ? "" : "border-b border-line"}`}>
      <h2 className="mb-4 flex items-center gap-3 text-lg font-semibold tracking-tight">
        <span className="grid h-7 w-7 place-items-center rounded-full bg-navy text-sm text-white">{n}</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

function LanguageGroup({
  title,
  langs,
  value,
  onChange,
}: {
  title: string;
  langs: Language[];
  value: string;
  onChange: (code: string) => void;
}) {
  if (langs.length === 0) return null;
  return (
    <div>
      <p className="mb-2 text-[13px] text-muted">{title}</p>
      <div className="flex flex-wrap gap-2">
        {langs.map((l) => {
          const selected = value === l.code;
          const disabled = !l.available_as_target;
          return (
            <button
              key={l.code}
              type="button"
              disabled={disabled}
              aria-pressed={selected}
              title={disabled ? `${l.name} needs a Sarvam key on the server` : undefined}
              onClick={() => onChange(l.code)}
              className={`rounded-md border px-3 py-1.5 text-left transition-colors ${
                selected
                  ? "border-navy bg-navy text-white"
                  : "border-line bg-white hover:border-navy-soft disabled:cursor-not-allowed disabled:opacity-40"
              }`}
            >
              <span lang={l.code} className="block text-[15px] leading-tight font-medium">
                {NATIVE[l.code] ?? l.name}
              </span>
              {NATIVE[l.code] !== l.name && (
                <span className={`block text-[11px] ${selected ? "text-white/70" : "text-muted"}`}>{l.name}</span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function UploadIcon() {
  return (
    <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <rect x="3" y="8" width="30" height="20" rx="3" stroke="#132c52" strokeWidth="1.8" />
      <path d="M15 14.5v7l6-3.5-6-3.5Z" fill="#e8a33d" />
    </svg>
  );
}
