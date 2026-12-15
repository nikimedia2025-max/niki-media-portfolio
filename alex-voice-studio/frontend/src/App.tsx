import { useCallback, useEffect, useRef, useState } from "react";
import type { Output, Voice } from "./api";
import { api } from "./api";
import { DEFAULT_SETTINGS, GenerationSettings, type StudioSettings } from "./components/GenerationSettings";
import { History } from "./components/History";
import { IconSparkle, IconUpload, IconWave } from "./components/Icons";
import { JobQueue } from "./components/JobQueue";
import { MemoryMeter } from "./components/MemoryMeter";
import { ModelSelector } from "./components/ModelSelector";
import { PlayerBar } from "./components/PlayerBar";
import { ScriptEditor } from "./components/ScriptEditor";
import { VoiceLibrary } from "./components/VoiceLibrary";
import { useLive } from "./useLive";
import { previewSnippet } from "./utils";

const LS_KEY = "alex-studio-draft-v1";

function loadDraft() {
  try {
    return JSON.parse(localStorage.getItem(LS_KEY) ?? "{}");
  } catch {
    return {};
  }
}

export default function App() {
  const draft = useRef(loadDraft()).current;
  const { jobs, memory, engine, connected } = useLive();
  const [voices, setVoices] = useState<Voice[]>([]);
  const [voiceId, setVoiceId] = useState<string | null>(draft.voiceId ?? null);
  const [modelId, setModelId] = useState<string>(draft.modelId ?? "qwen3-1.7b");
  const [title, setTitle] = useState<string>(draft.title ?? "");
  const [text, setText] = useState<string>(draft.text ?? "");
  const [settings, setSettings] = useState<StudioSettings>({ ...DEFAULT_SETTINGS, ...(draft.settings ?? {}) });
  const [outputs, setOutputs] = useState<Output[]>([]);
  const [playing, setPlaying] = useState<Output | null>(null);
  const [toast, setToast] = useState<{ kind: "error" | "info"; text: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [isMac, setIsMac] = useState(false);
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);
  const batchRef = useRef<HTMLInputElement>(null);

  const notify = useCallback((text: string, kind: "error" | "info" = "error") => {
    setToast({ kind, text });
    window.setTimeout(() => setToast(null), 6000);
  }, []);

  const refreshVoices = useCallback(async () => {
    const v = await api.voices();
    setVoices(v);
    setVoiceId((cur) => (cur && v.some((x) => x.id === cur) ? cur : v.find((x) => x.is_default)?.id ?? v[0]?.id ?? null));
  }, []);
  const refreshOutputs = useCallback(() => api.outputs().then(setOutputs).catch(() => undefined), []);

  useEffect(() => {
    refreshVoices().catch((e) => notify(`Backend unreachable: ${e.message}`));
    refreshOutputs();
    api.system().then((s) => { setIsMac(s.platform.system === "Darwin" && s.client_is_local); setBootstrapError(s.bootstrap_error); }).catch(() => undefined);
  }, [refreshVoices, refreshOutputs, notify]);

  // Refresh history whenever a job completes.
  const completedKey = jobs.filter((j) => j.status === "completed").map((j) => j.id).join(",");
  useEffect(() => { refreshOutputs(); }, [completedKey, refreshOutputs]);

  // Persist the draft locally so nothing is lost on reload.
  useEffect(() => {
    const t = window.setTimeout(() => localStorage.setItem(LS_KEY, JSON.stringify({ voiceId, modelId, title, text, settings })), 400);
    return () => window.clearTimeout(t);
  }, [voiceId, modelId, title, text, settings]);

  const running = jobs.some((j) => j.status === "running");

  const generate = async (preview: boolean) => {
    if (!voiceId) return notify("Choose a voice first");
    const body = preview ? previewSnippet(text) : text;
    if (!body.trim()) return notify("The script is empty");
    setSubmitting(true);
    try {
      await api.createJob({
        title: preview ? `${title || "Untitled"} (preview)` : title || "Untitled narration",
        text: body,
        voice_id: voiceId,
        model_id: modelId,
        priority: preview,
        settings: preview ? { ...settings, format: "mp3", srt: "none", preview: true } : settings,
      });
      notify(preview ? "Preview queued at the front of the queue" : "Narration queued", "info");
    } catch (e) {
      notify((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  const batch = async (files: FileList | null) => {
    if (!files?.length || !voiceId) return;
    try {
      const created = await api.createBatch(Array.from(files), voiceId, modelId, settings);
      notify(`${created.length} script(s) queued`, "info");
    } catch (e) {
      notify((e as Error).message);
    } finally {
      if (batchRef.current) batchRef.current.value = "";
    }
  };

  return (
    <div className="flex min-h-full flex-col gap-3 p-2 sm:p-3 lg:h-full">
      <header className="panel flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-amber-glow/15 text-amber-glow"><IconWave width={18} height={18} /></div>
          <div className="leading-tight">
            <div className="text-sm font-bold tracking-[0.18em]">ALEX AI VOICE STUDIO</div>
            <div className="text-[10px] uppercase tracking-[0.2em] text-ink-400">Local · Qwen3-TTS · MLX</div>
          </div>
        </div>
        <ModelSelector value={modelId} onChange={setModelId} busy={running} />
        <div className="flex items-center gap-4 lg:ml-auto">
          <MemoryMeter memory={memory} engine={engine} />
          <span className={`h-2 w-2 rounded-full ${connected ? "bg-signal" : "bg-danger"}`} title={connected ? "Live" : "Reconnecting to backend…"} />
        </div>
      </header>

      {bootstrapError && <div className="rounded-lg border border-warn/40 bg-warn/10 px-4 py-2 text-xs text-warn">{bootstrapError}</div>}

      <main className="grid flex-1 grid-cols-1 gap-3 lg:min-h-0 lg:grid-cols-[240px_minmax(0,1fr)_340px] xl:grid-cols-[260px_minmax(0,1fr)_360px]">
        <VoiceLibrary voices={voices} selected={voiceId} onSelect={setVoiceId} onChanged={() => refreshVoices().catch(() => undefined)} />

        <div className="order-first flex min-h-0 flex-col gap-3 lg:order-none">
          <ScriptEditor title={title} text={text} chunkChars={settings.chunk_chars} speed={settings.speed} onTitle={setTitle} onText={setText} />
          <div className="panel p-4">
            <GenerationSettings value={settings} onChange={setSettings} />
            <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-ink-700 pt-4">
              <button className="btn-primary px-5 py-2" disabled={submitting || !text.trim() || !voiceId} onClick={() => generate(false)}>
                <IconWave /> Generate narration
              </button>
              <button className="btn-outline py-2" disabled={submitting || !text.trim() || !voiceId} onClick={() => generate(true)} title="Generate just the opening sentences to check the voice">
                <IconSparkle /> Quick preview
              </button>
              <input ref={batchRef} type="file" multiple accept=".txt,.md,.docx" className="hidden" onChange={(e) => batch(e.target.files)} />
              <button className="btn-ghost py-2" disabled={!voiceId} onClick={() => batchRef.current?.click()} title="Queue several TXT/DOCX scripts with the current settings">
                <IconUpload /> Batch files…
              </button>
              <span className="ml-auto text-[11px] text-ink-400">Voice: <b className="text-ink-200">{voices.find((v) => v.id === voiceId)?.name ?? "—"}</b></span>
            </div>
          </div>
          <PlayerBar output={playing} />
        </div>

        <div className="grid gap-3 lg:min-h-0 lg:grid-rows-2">
          <JobQueue jobs={jobs} voices={voices} onError={notify} />
          <History outputs={outputs} current={playing?.id ?? null} onPlay={setPlaying} onChanged={refreshOutputs} onError={notify} isMac={isMac} />
        </div>
      </main>

      {toast && (
        <div className={`fixed bottom-5 left-1/2 z-50 -translate-x-1/2 rounded-lg px-4 py-2.5 text-sm shadow-2xl ${
          toast.kind === "error" ? "bg-danger text-ink-950" : "bg-ink-100 text-ink-950"}`}>
          {toast.text}
        </div>
      )}
    </div>
  );
}
