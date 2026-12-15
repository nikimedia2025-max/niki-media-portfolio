import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { countWords, estimateSeconds, formatDuration, formatNumber } from "../utils";
import { IconFile } from "./Icons";

export function ScriptEditor({ title, text, chunkChars, speed, onTitle, onText }: {
  title: string;
  text: string;
  chunkChars: number;
  speed: number;
  onTitle: (t: string) => void;
  onText: (t: string) => void;
}) {
  const [chunks, setChunks] = useState<number | null>(null);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // Debounced server-side chunk count (the same chunker the generator uses).
  useEffect(() => {
    if (!text.trim()) {
      setChunks(0);
      return;
    }
    const t = window.setTimeout(() => {
      api.chunkPreview(text, chunkChars).then((r) => setChunks(r.count)).catch(() => setChunks(null));
    }, 500);
    return () => window.clearTimeout(t);
  }, [text, chunkChars]);

  const importFile = async (f: File | undefined) => {
    if (!f) return;
    setImporting(true);
    setError(null);
    try {
      const r = await api.importScript(f);
      onText(r.text);
      if (!title) onTitle(f.name.replace(/\.[^.]+$/, ""));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setImporting(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const words = countWords(text);
  return (
    <section className="panel flex min-h-[320px] flex-1 flex-col lg:min-h-0">
      <div className="flex items-center gap-3 border-b border-ink-700 px-4 py-2.5">
        <input
          className="min-w-0 flex-1 bg-transparent text-base font-semibold placeholder:text-ink-500 focus:outline-none"
          placeholder="Untitled narration"
          value={title}
          onChange={(e) => onTitle(e.target.value)}
        />
        <input ref={fileRef} type="file" accept=".txt,.md,.docx" className="hidden" onChange={(e) => importFile(e.target.files?.[0])} />
        <button className="btn-outline py-1" onClick={() => fileRef.current?.click()} disabled={importing}>
          <IconFile /> {importing ? "Importing…" : "Import TXT / DOCX"}
        </button>
      </div>
      <textarea
        className="scroll-thin min-h-0 flex-1 resize-none bg-transparent px-5 py-4 font-serif text-[15px] leading-7 text-ink-100 placeholder:text-ink-500 focus:outline-none"
        placeholder="Paste or write your script here. There is no length limit — long scripts are split into sentence-aware chunks, generated one by one, and merged."
        value={text}
        onChange={(e) => onText(e.target.value)}
        spellCheck
      />
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-ink-700 px-4 py-2 font-mono text-[11px] text-ink-300">
        <span><b className="text-ink-100">{formatNumber(text.length)}</b> characters</span>
        <span><b className="text-ink-100">{formatNumber(words)}</b> words</span>
        <span>≈ <b className="text-ink-100">{formatDuration(estimateSeconds(text, speed))}</b> narration</span>
        <span><b className="text-ink-100">{chunks ?? "…"}</b> chunks @ {chunkChars}</span>
        {error && <span className="text-danger">{error}</span>}
      </div>
    </section>
  );
}
