import type { ExportFormat, JobSettings, SrtMode } from "../api";

export type StudioSettings = Pick<JobSettings,
  "chunk_chars" | "speed" | "format" | "normalize" | "target_lufs" | "srt" | "temperature" | "top_p" | "repetition_penalty" | "seed">;

export const DEFAULT_SETTINGS: StudioSettings = {
  chunk_chars: 400,
  speed: 1,
  format: "mp3",
  normalize: true,
  target_lufs: -16,
  srt: "alignment",
  temperature: 0.7,
  top_p: 1,
  repetition_penalty: 1.05,
  seed: 1234,
};

function Segmented<T extends string>({ value, options, onChange }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="inline-flex rounded-lg border border-ink-600 bg-ink-850 p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
            value === o.value ? "bg-ink-600 text-ink-100" : "text-ink-300 hover:text-ink-100"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function GenerationSettings({ value, onChange }: { value: StudioSettings; onChange: (v: StudioSettings) => void }) {
  const set = <K extends keyof StudioSettings>(k: K, v: StudioSettings[K]) => onChange({ ...value, [k]: v });
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-x-5 gap-y-4 sm:grid-cols-2">
        <div>
          <label className="label">Speaking speed · <span className="font-mono text-ink-100">{value.speed.toFixed(2)}×</span></label>
          <input type="range" min={0.7} max={1.4} step={0.05} value={value.speed} onChange={(e) => set("speed", +e.target.value)} className="w-full" />
        </div>
        <div>
          <label className="label">Chunk length · <span className="font-mono text-ink-100">{value.chunk_chars} chars</span></label>
          <input type="range" min={120} max={900} step={20} value={value.chunk_chars} onChange={(e) => set("chunk_chars", +e.target.value)} className="w-full" />
        </div>
        <div>
          <label className="label">Output format</label>
          <Segmented<ExportFormat> value={value.format} onChange={(v) => set("format", v)}
            options={[{ value: "mp3", label: "MP3" }, { value: "wav", label: "WAV" }, { value: "flac", label: "FLAC" }]} />
        </div>
        <div>
          <label className="label">Subtitles (SRT)</label>
          <Segmented<SrtMode> value={value.srt} onChange={(v) => set("srt", v)}
            options={[{ value: "none", label: "Off" }, { value: "alignment", label: "Align" }, { value: "transcription", label: "Whisper" }]} />
        </div>
        <div>
          <label className="flex items-center gap-2 text-xs text-ink-300">
            <input type="checkbox" checked={value.normalize} onChange={(e) => set("normalize", e.target.checked)} />
            Loudness normalise (EBU R128)
          </label>
          <select className="field mt-1.5 py-1.5" disabled={!value.normalize} value={value.target_lufs} onChange={(e) => set("target_lufs", +e.target.value)}>
            <option value={-14}>−14 LUFS · YouTube / streaming</option>
            <option value={-16}>−16 LUFS · Podcast (Apple)</option>
            <option value={-19}>−19 LUFS · Mono podcast</option>
            <option value={-23}>−23 LUFS · Broadcast (EBU)</option>
          </select>
        </div>
      </div>
      <details className="group rounded-lg border border-ink-700 bg-ink-850/60 px-3 py-2">
        <summary className="cursor-pointer select-none text-xs font-medium text-ink-300">Advanced sampling</summary>
        <div className="mt-3 grid grid-cols-1 gap-x-5 gap-y-3 sm:grid-cols-2">
          <div>
            <label className="label">Temperature · <span className="font-mono text-ink-100">{value.temperature.toFixed(2)}</span></label>
            <input type="range" min={0.3} max={1.1} step={0.05} value={value.temperature} onChange={(e) => set("temperature", +e.target.value)} className="w-full" />
            <p className="mt-1 text-[11px] text-ink-400">Lower = steadier voice across chunks.</p>
          </div>
          <div>
            <label className="label">Top-p · <span className="font-mono text-ink-100">{value.top_p.toFixed(2)}</span></label>
            <input type="range" min={0.5} max={1} step={0.05} value={value.top_p} onChange={(e) => set("top_p", +e.target.value)} className="w-full" />
          </div>
          <div>
            <label className="label">Repetition penalty · <span className="font-mono text-ink-100">{value.repetition_penalty.toFixed(2)}</span></label>
            <input type="range" min={1} max={1.5} step={0.01} value={value.repetition_penalty} onChange={(e) => set("repetition_penalty", +e.target.value)} className="w-full" />
          </div>
          <div>
            <label className="label">Seed</label>
            <input type="number" className="field py-1.5 font-mono" value={value.seed} onChange={(e) => set("seed", Math.trunc(+e.target.value) || 0)} />
          </div>
        </div>
      </details>
    </div>
  );
}
