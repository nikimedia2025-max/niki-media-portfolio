import { useState } from "react";
import type { Voice } from "../api";
import { api } from "../api";
import { IconUpload, IconX } from "./Icons";

export function NewVoiceDialog({ onClose, onCreated }: { onClose: () => void; onCreated: (v: Voice) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [style, setStyle] = useState("Documentary narration");
  const [language, setLanguage] = useState("english");
  const [transcript, setTranscript] = useState("");
  const [maxRef, setMaxRef] = useState(15);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);

  const pick = (f: File | undefined) => {
    if (!f) return;
    setFile(f);
    if (!name) setName(f.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").slice(0, 40));
  };

  const submit = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("file", file);
    form.append("name", name);
    form.append("style", style);
    form.append("language", language);
    form.append("ref_text", transcript);
    form.append("max_ref_seconds", String(maxRef));
    form.append("consent", String(consent));
    try {
      onCreated(await api.createVoice(form));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6 backdrop-blur-sm" onClick={onClose}>
      <div className="panel w-full max-w-lg p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold">Clone a voice</h3>
          <button className="btn-ghost p-1" onClick={onClose} aria-label="Close"><IconX /></button>
        </div>

        <label
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
          className={`mb-4 flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors ${
            drag ? "border-amber-glow bg-amber-glow/5" : "border-ink-600 hover:border-ink-500"
          }`}
        >
          <IconUpload width={22} height={22} className="text-ink-300" />
          <span className="text-sm">{file ? file.name : "Drop an MP3 or WAV reference, or click to browse"}</span>
          <span className="text-xs text-ink-400">Best results: 8–15 s of clean speech, one speaker, no music.</span>
          <input type="file" accept=".mp3,.wav,.m4a,.flac,audio/*" className="hidden" onChange={(e) => pick(e.target.files?.[0])} />
        </label>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Name</label>
            <input className="field" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label className="label">Style</label>
            <input className="field" value={style} onChange={(e) => setStyle(e.target.value)} />
          </div>
          <div>
            <label className="label">Language</label>
            <select className="field" value={language} onChange={(e) => setLanguage(e.target.value)}>
              {["english", "chinese", "japanese", "korean", "german", "french", "russian", "portuguese", "spanish", "italian"].map((l) => (
                <option key={l} value={l}>{l[0].toUpperCase() + l.slice(1)}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Max reference length: {maxRef}s</label>
            <input type="range" min={5} max={30} value={maxRef} onChange={(e) => setMaxRef(+e.target.value)} className="w-full" />
          </div>
        </div>
        <div className="mt-3">
          <label className="label">Exact transcript (optional — leave empty to transcribe with Whisper and auto-trim)</label>
          <textarea className="field h-20" value={transcript} onChange={(e) => setTranscript(e.target.value)}
            placeholder="If you paste a transcript it must match the whole recording word for word." />
        </div>
        <label className="mt-4 flex items-start gap-2 text-xs text-ink-200">
          <input type="checkbox" className="mt-0.5" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          I own this recording or have the speaker's permission to clone their voice.
        </label>
        {error && <p className="mt-3 text-sm text-danger">{error}</p>}
        <div className="mt-5 flex justify-end gap-2">
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={!file || !consent || !name.trim() || busy} onClick={submit}>
            {busy ? "Analysing reference…" : "Create voice"}
          </button>
        </div>
      </div>
    </div>
  );
}
