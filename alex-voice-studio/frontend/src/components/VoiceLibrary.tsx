import { useRef, useState } from "react";
import type { Voice } from "../api";
import { api } from "../api";
import { IconPause, IconPlay, IconPlus, IconStar, IconTrash } from "./Icons";
import { NewVoiceDialog } from "./NewVoiceDialog";

export function VoiceLibrary({ voices, selected, onSelect, onChanged }: {
  voices: Voice[];
  selected: string | null;
  onSelect: (id: string) => void;
  onChanged: () => void;
}) {
  const [adding, setAdding] = useState(false);
  const [playing, setPlaying] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  const play = (v: Voice) => {
    if (playing === v.id) {
      audio.current?.pause();
      setPlaying(null);
      return;
    }
    audio.current?.pause();
    const a = new Audio(api.voiceAudioUrl(v.id));
    a.onended = () => setPlaying(null);
    a.play();
    audio.current = a;
    setPlaying(v.id);
  };

  const act = async (fn: () => Promise<unknown>) => {
    setError(null);
    try {
      await fn();
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <aside className="panel flex max-h-80 min-h-0 flex-col lg:max-h-none">
      <div className="flex items-center justify-between border-b border-ink-700 px-4 py-3">
        <h2 className="panel-title">Voice library</h2>
        <button className="btn-ghost px-2 py-1" onClick={() => setAdding(true)} title="Clone a new voice">
          <IconPlus /> New
        </button>
      </div>
      <ul className="scroll-thin min-h-0 flex-1 space-y-1 overflow-y-auto p-2">
        {voices.map((v) => {
          const active = v.id === selected;
          return (
            <li key={v.id}>
              <div
                role="button"
                tabIndex={0}
                onClick={() => onSelect(v.id)}
                onKeyDown={(e) => e.key === "Enter" && onSelect(v.id)}
                className={`group w-full cursor-pointer rounded-lg border px-3 py-2.5 text-left transition-colors ${
                  active ? "border-amber-glow/60 bg-amber-glow/10" : "border-transparent hover:bg-ink-800"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <button
                    className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${active ? "bg-amber-glow text-ink-950" : "bg-ink-700 text-ink-100"}`}
                    onClick={(e) => { e.stopPropagation(); play(v); }}
                    title="Play reference audio"
                  >
                    {playing === v.id ? <IconPause /> : <IconPlay />}
                  </button>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5 text-sm font-semibold">
                      <span className="truncate">{v.name}</span>
                      {v.is_default ? <IconStar className="shrink-0 text-amber-glow" width={12} height={12} /> : null}
                    </div>
                    <div className="truncate text-xs text-ink-300">
                      {v.style || "Custom voice"} · {v.language} · {v.ref_seconds.toFixed(1)}s ref
                    </div>
                  </div>
                </div>
                {active && (
                  <div className="mt-2.5 space-y-2" onClick={(e) => e.stopPropagation()}>
                    {editing === v.id ? (
                      <>
                        <textarea className="field h-28 text-xs" value={draft} onChange={(e) => setDraft(e.target.value)} />
                        <div className="flex gap-2">
                          <button className="btn-primary px-2 py-1 text-xs" onClick={() => act(() => api.updateVoice(v.id, { ref_text: draft })).then(() => setEditing(null))}>Save transcript</button>
                          <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setEditing(null)}>Cancel</button>
                        </div>
                      </>
                    ) : (
                      <p className="line-clamp-4 text-xs leading-relaxed text-ink-300" title="Reference transcript used for voice conditioning">
                        “{v.ref_text || "No transcript"}”
                      </p>
                    )}
                    <div className="flex flex-wrap gap-1">
                      {editing !== v.id && (
                        <button className="btn-ghost px-2 py-1 text-xs" onClick={() => { setDraft(v.ref_text); setEditing(v.id); }}>Edit transcript</button>
                      )}
                      {!v.is_default && (
                        <button className="btn-ghost px-2 py-1 text-xs" onClick={() => act(() => api.updateVoice(v.id, { is_default: true }))}>Make default</button>
                      )}
                      <button
                        className="btn-ghost px-2 py-1 text-xs text-danger"
                        onClick={() => confirm(`Delete voice "${v.name}"?`) && act(() => api.deleteVoice(v.id))}
                      >
                        <IconTrash width={12} height={12} /> Delete
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </li>
          );
        })}
        {voices.length === 0 && (
          <li className="px-3 py-6 text-center text-xs text-ink-400">No voices yet. Add an authorised reference recording.</li>
        )}
      </ul>
      {error && <p className="border-t border-ink-700 px-4 py-2 text-xs text-danger">{error}</p>}
      {adding && <NewVoiceDialog onClose={() => setAdding(false)} onCreated={(v) => { setAdding(false); onChanged(); onSelect(v.id); }} />}
    </aside>
  );
}
