import type { Output } from "../api";
import { api } from "../api";
import { formatBytes, formatDuration, timeAgo } from "../utils";
import { IconDownload, IconFolder, IconPlay, IconSubtitle, IconTrash } from "./Icons";

export function History({ outputs, current, onPlay, onChanged, onError, isMac }: {
  outputs: Output[];
  current: string | null;
  onPlay: (o: Output) => void;
  onChanged: () => void;
  onError: (m: string) => void;
  isMac: boolean;
}) {
  const act = (fn: () => Promise<unknown>) => fn().then(onChanged).catch((e) => onError((e as Error).message));
  return (
    <section className="panel flex max-h-[28rem] min-h-0 flex-col lg:max-h-none">
      <div className="flex items-center justify-between border-b border-ink-700 px-4 py-3">
        <h2 className="panel-title">History</h2>
        {isMac && (
          <button className="btn-ghost px-2 py-1 text-xs" onClick={() => act(() => api.revealFolder())}>
            <IconFolder /> Outputs folder
          </button>
        )}
      </div>
      <ul className="scroll-thin min-h-0 flex-1 divide-y divide-ink-700/70 overflow-y-auto">
        {outputs.length === 0 && <li className="px-4 py-6 text-center text-xs text-ink-400">Finished narrations appear here.</li>}
        {outputs.map((o) => (
          <li key={o.id} className={`px-4 py-3 ${current === o.id ? "bg-amber-glow/5" : ""}`}>
            <div className="flex items-start gap-3">
              <button
                className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-ink-700 hover:bg-amber-glow hover:text-ink-950 disabled:opacity-30"
                onClick={() => onPlay(o)}
                disabled={!o.exists}
                title="Play"
              >
                <IconPlay />
              </button>
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium" title={o.title}>{o.title}</div>
                <div className="mt-0.5 font-mono text-[11px] text-ink-400">
                  {formatDuration(o.duration)} · {o.format.toUpperCase()} · {formatBytes(o.size_bytes)}
                  {o.loudness_lufs != null ? ` · ${o.loudness_lufs.toFixed(1)} LUFS` : ""} · {o.voice_name} · {timeAgo(o.created_at)}
                </div>
                {!o.exists && <div className="text-[11px] text-danger">File was moved or deleted</div>}
              </div>
            </div>
            <div className="mt-2 flex flex-wrap gap-1 pl-11">
              <a className="btn-ghost px-2 py-1 text-xs" href={api.outputDownloadUrl(o.id)} download><IconDownload /> Download</a>
              {o.srt_path && <a className="btn-ghost px-2 py-1 text-xs" href={api.outputSrtUrl(o.id)} download><IconSubtitle /> SRT</a>}
              {isMac && <button className="btn-ghost px-2 py-1 text-xs" onClick={() => act(() => api.reveal(o.id))}><IconFolder /> Reveal in Finder</button>}
              <button className="btn-ghost px-2 py-1 text-xs text-danger" onClick={() => confirm(`Delete "${o.title}" and its files?`) && act(() => api.deleteOutput(o.id))}>
                <IconTrash />
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
