import { useEffect, useState } from "react";
import type { ModelInfo } from "../api";
import { api } from "../api";
import { IconDownload } from "./Icons";

export function ModelSelector({ value, onChange, busy }: { value: string; onChange: (id: string) => void; busy: boolean }) {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [error, setError] = useState<string | null>(null);

  const refresh = () => api.models().then((m) => setModels(m.tts)).catch((e) => setError(String(e.message ?? e)));
  useEffect(() => {
    refresh();
    const t = window.setInterval(refresh, 5000);
    return () => window.clearInterval(t);
  }, []);

  const current = models.find((m) => m.id === value);
  const downloading = current?.download?.status === "downloading";

  return (
    <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
      <select
        className="field w-full py-1.5 sm:w-72"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-label="TTS model"
      >
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {m.label}{m.downloaded ? "" : " — not downloaded"}
          </option>
        ))}
      </select>
      {current && !current.downloaded && (
        <button
          className="btn-outline"
          disabled={downloading || busy}
          onClick={() => api.downloadModel(current.id).then(refresh).catch((e) => setError(e.message))}
          title={`Download ${current.repo} (~${current.size_gb} GB) from Hugging Face`}
        >
          <IconDownload /> {downloading ? "Downloading…" : `Download ${current.size_gb} GB`}
        </button>
      )}
      {current?.download?.status === "error" && <span className="text-xs text-danger">{current.download.error}</span>}
      {error && <span className="text-xs text-danger">{error}</span>}
    </div>
  );
}
