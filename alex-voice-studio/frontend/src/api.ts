// Typed client for the local FastAPI backend (same origin in production,
// proxied by Vite in development).

export type JobStatus = "queued" | "running" | "paused" | "completed" | "failed" | "cancelled";
export type ExportFormat = "mp3" | "wav" | "flac";
export type SrtMode = "none" | "alignment" | "transcription";

export interface Voice {
  id: string;
  name: string;
  language: string;
  style: string;
  description: string;
  ref_text: string;
  ref_seconds: number;
  is_default: number;
  created_at: number;
}

export interface ModelInfo {
  id: string;
  repo: string;
  label: string;
  size_gb: number;
  description: string;
  kind: "tts" | "stt";
  downloaded: boolean;
  loaded: boolean;
  download?: { status: "downloading" | "done" | "error"; error?: string } | null;
}

export interface JobSettings {
  chunk_chars: number;
  speed: number;
  format: ExportFormat;
  normalize: boolean;
  target_lufs: number;
  srt: SrtMode;
  language: string;
  temperature: number;
  top_k: number;
  top_p: number;
  repetition_penalty: number;
  seed: number;
  trim_silence: boolean;
  keep_segments: boolean;
  preview: boolean;
}

export interface Job {
  id: string;
  title: string;
  voice_id: string;
  model_id: string;
  status: JobStatus;
  settings: JobSettings;
  total_segments: number;
  done_segments: number;
  error: string | null;
  message: string | null;
  created_at: number;
  started_at: number | null;
  finished_at: number | null;
  output_id: string | null;
  eta_seconds: number | null;
  stage: string | null;
  text_chars?: number;
}

export interface Output {
  id: string;
  job_id: string;
  title: string;
  voice_name: string;
  model_id: string;
  format: ExportFormat;
  path: string;
  srt_path: string | null;
  duration: number;
  size_bytes: number;
  loudness_lufs: number | null;
  peaks: number[];
  created_at: number;
  exists: boolean;
}

export interface MemorySnapshot {
  total_gb: number;
  used_gb: number;
  available_gb: number;
  percent: number;
  swap_used_gb: number;
  process_rss_gb: number;
  pressure: "normal" | "warning" | "critical" | "unknown";
  mlx: { active_gb: number; peak_gb: number; cache_gb: number } | null;
}

export interface EngineStatus {
  engine: string;
  loaded_model: string | null;
  load_seconds: number | null;
}

export interface ChunkPreview {
  chunk_chars: number;
  count: number;
  estimated_seconds: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (res.status === 401) {
    // LAN mode: this device has not entered the access key yet.
    window.location.href = "/login";
    throw new Error("Access key required");
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  system: () => request<{ memory: MemorySnapshot; engine: EngineStatus; bootstrap_error: string | null; data_dir: string; platform: { system: string }; client_is_local: boolean; access_protected: boolean }>("/api/system"),
  models: () => request<{ tts: ModelInfo[]; stt: ModelInfo[]; default: string }>("/api/models"),
  downloadModel: (id: string) => request(`/api/models/${id}/download`, json("POST")),
  unloadModel: () => request<EngineStatus>("/api/models/unload", json("POST")),

  voices: () => request<Voice[]>("/api/voices"),
  createVoice: (form: FormData) => request<Voice>("/api/voices", { method: "POST", body: form }),
  updateVoice: (id: string, patch: Partial<Pick<Voice, "name" | "style" | "description" | "ref_text">> & { is_default?: boolean }) =>
    request<Voice>(`/api/voices/${id}`, json("PATCH", patch)),
  deleteVoice: (id: string) => request(`/api/voices/${id}`, json("DELETE")),
  voiceAudioUrl: (id: string) => `/api/voices/${id}/audio`,

  importScript: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ text: string; filename: string; chars: number; words: number }>("/api/scripts/import", { method: "POST", body: form });
  },
  chunkPreview: (text: string, chunk_chars: number) => request<ChunkPreview>("/api/chunks/preview", json("POST", { text, chunk_chars })),

  jobs: () => request<Job[]>("/api/jobs"),
  createJob: (body: { title: string; text: string; voice_id: string; model_id: string; settings: Partial<JobSettings>; priority?: boolean }) =>
    request<Job>("/api/jobs", json("POST", body)),
  createBatch: (files: File[], voice_id: string, model_id: string, settings: Partial<JobSettings>) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    form.append("voice_id", voice_id);
    form.append("model_id", model_id);
    form.append("settings_json", JSON.stringify(settings));
    return request<Job[]>("/api/jobs/batch", { method: "POST", body: form });
  },
  jobAction: (id: string, action: "pause" | "resume" | "cancel" | "retry") => request<Job>(`/api/jobs/${id}/${action}`, json("POST")),
  deleteJob: (id: string) => request(`/api/jobs/${id}`, json("DELETE")),

  outputs: () => request<Output[]>("/api/outputs"),
  outputAudioUrl: (id: string) => `/api/outputs/${id}/audio`,
  outputDownloadUrl: (id: string) => `/api/outputs/${id}/download`,
  outputSrtUrl: (id: string) => `/api/outputs/${id}/srt`,
  reveal: (id: string) => request(`/api/outputs/${id}/reveal`, json("POST")),
  revealFolder: () => request(`/api/reveal-outputs`, json("POST")),
  deleteOutput: (id: string) => request(`/api/outputs/${id}`, json("DELETE")),
};
