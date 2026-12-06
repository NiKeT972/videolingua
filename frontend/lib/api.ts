export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export type StageStatus = "pending" | "running" | "done" | "skipped" | "failed";

export interface Stage {
  key: string;
  label: string;
  status: StageStatus;
  detail: string;
  seconds: number | null;
}

export interface Segment {
  id: number;
  start: number;
  end: number;
  text: string;
  translation: string;
}

export interface QAIssue {
  segment_id: number | null;
  check: string;
  severity: "error" | "warning" | "info";
  message: string;
}

export interface QAReport {
  score: number;
  passed: boolean;
  counts: Record<string, number>;
  issues: QAIssue[];
}

export interface Job {
  id: string;
  created_at: number;
  status: "queued" | "running" | "completed" | "failed";
  filename: string;
  options: {
    target_language: string;
    source_language: string;
    voice_gender: string;
    tts_provider: string;
    subtitles: boolean;
    lipsync: boolean;
  };
  stages: Stage[];
  progress: number;
  error: string | null;
  detected_language: string | null;
  providers: Record<string, string>;
  duration_seconds: number | null;
  artifacts: Record<string, string>;
  qa: QAReport | null;
  timing: Record<string, number>;
  segments: Segment[];
  placements: Placement[];
  updated_at: number;
}

export interface Placement {
  segment_id: number;
  start: number;
  duration: number;
  tempo: number;
  drift: number;
}

export interface JobSummary {
  id: string;
  filename: string;
  status: Job["status"];
  progress: number;
  target_language: string;
  created_at: number;
}

export interface Language {
  code: string;
  name: string;
  indic: boolean;
  voices: string[];
  available_as_target: boolean;
}

export interface Health {
  status: string;
  ffmpeg: boolean;
  access_code_required: boolean;
  engines?: { transcribe: string; translate: string; voice_clone: boolean };
  providers: { groq: boolean; sarvam: boolean; lipsync: boolean; edge_tts: boolean };
}

async function getJSON<T>(path: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(await errorText(res));
  return res.json() as Promise<T>;
}

async function errorText(res: Response): Promise<string> {
  try {
    const body = await res.json();
    return typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
  } catch {
    return `${res.status} ${res.statusText}`;
  }
}

export const api = {
  health: () => getJSON<Health>("/api/health"),
  languages: () => getJSON<Language[]>("/api/languages"),
  jobs: () => getJSON<JobSummary[]>("/api/jobs"),
  job: (id: string) => getJSON<Job>(`/api/jobs/${id}`),
  fileUrl: (id: string, name: string) => `${API_URL}/api/jobs/${id}/files/${encodeURIComponent(name)}`,
  /** Upload with progress reporting (fetch cannot report upload progress). */
  createJob(form: FormData, accessCode: string | undefined, onProgress: (fraction: number) => void): Promise<Job> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_URL}/api/jobs`);
      if (accessCode) xhr.setRequestHeader("X-Access-Code", accessCode);
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
      xhr.onload = () => {
        let body: { detail?: unknown } & Partial<Job> = {};
        try {
          body = JSON.parse(xhr.responseText);
        } catch {
          /* non-JSON error page */
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(body as Job);
        else reject(new Error(typeof body.detail === "string" ? body.detail : `Upload failed (${xhr.status}).`));
      };
      xhr.onerror = () => reject(new Error("The upload was interrupted. Check your connection and try again."));
      xhr.send(form);
    });
  },
};

export function timeAgo(epochSeconds: number): string {
  const s = Math.max(0, Date.now() / 1000 - epochSeconds);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

export function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = (seconds % 60).toFixed(1).padStart(4, "0");
  return `${m}:${s}`;
}
