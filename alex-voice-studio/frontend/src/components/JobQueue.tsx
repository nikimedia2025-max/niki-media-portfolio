import type { Job, Voice } from "../api";
import { api } from "../api";
import { formatDuration, timeAgo } from "../utils";
import { IconPause, IconPlay, IconRetry, IconStop, IconTrash } from "./Icons";

const statusStyle: Record<string, string> = {
  queued: "bg-ink-700 text-ink-200",
  running: "bg-amber-glow/15 text-amber-glow",
  paused: "bg-warn/15 text-warn",
  completed: "bg-signal/15 text-signal",
  failed: "bg-danger/15 text-danger",
  cancelled: "bg-ink-700 text-ink-400",
};

export function JobQueue({ jobs, voices, onError }: { jobs: Job[]; voices: Voice[]; onError: (m: string) => void }) {
  const voiceName = (id: string) => voices.find((v) => v.id === id)?.name ?? "?";
  const act = (fn: () => Promise<unknown>) => fn().catch((e) => onError((e as Error).message));
  const visible = jobs.filter((j) => j.status !== "completed" || Date.now() / 1000 - (j.finished_at ?? 0) < 600);

  return (
    <section className="panel flex max-h-96 min-h-0 flex-col lg:max-h-none">
      <div className="flex items-center justify-between border-b border-ink-700 px-4 py-3">
        <h2 className="panel-title">Job queue</h2>
        <span className="font-mono text-[11px] text-ink-400">
          {jobs.filter((j) => j.status === "queued" || j.status === "running").length} active
        </span>
      </div>
      <ul className="scroll-thin min-h-0 flex-1 divide-y divide-ink-700/70 overflow-y-auto">
        {visible.length === 0 && <li className="px-4 py-6 text-center text-xs text-ink-400">Queue is empty.</li>}
        {visible.map((j) => {
          const pct = j.total_segments ? (j.done_segments / j.total_segments) * 100 : 0;
          return (
            <li key={j.id} className="px-4 py-3">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium" title={j.title}>{j.settings.preview ? "▸ Preview · " : ""}{j.title}</div>
                  <div className="mt-0.5 font-mono text-[11px] text-ink-400">
                    {voiceName(j.voice_id)} · {j.model_id} · {j.settings.format.toUpperCase()} · {timeAgo(j.created_at)}
                  </div>
                </div>
                <span className={`chip shrink-0 ${statusStyle[j.status]}`}>{j.status}</span>
              </div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-ink-700">
                <div
                  className={`h-full transition-all duration-500 ${j.status === "failed" ? "bg-danger" : j.status === "completed" ? "bg-signal" : "bg-amber-glow"}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
              <div className="mt-1.5 flex items-center justify-between gap-2">
                <span className="truncate font-mono text-[11px] text-ink-300" title={j.error ?? j.message ?? ""}>
                  {j.done_segments}/{j.total_segments} segments
                  {j.eta_seconds != null ? ` · ETA ${formatDuration(j.eta_seconds)}` : ""}
                  {j.message ? ` · ${j.message}` : ""}
                </span>
                <div className="flex shrink-0 gap-0.5">
                  {(j.status === "running" || j.status === "queued") && (
                    <button className="btn-ghost p-1" title="Pause" onClick={() => act(() => api.jobAction(j.id, "pause"))}><IconPause /></button>
                  )}
                  {j.status === "paused" && (
                    <button className="btn-ghost p-1" title="Resume" onClick={() => act(() => api.jobAction(j.id, "resume"))}><IconPlay /></button>
                  )}
                  {(j.status === "failed" || j.status === "cancelled") && (
                    <button className="btn-ghost p-1" title="Retry from checkpoint" onClick={() => act(() => api.jobAction(j.id, "retry"))}><IconRetry /></button>
                  )}
                  {["running", "queued", "paused", "failed"].includes(j.status) && (
                    <button className="btn-ghost p-1" title="Cancel" onClick={() => act(() => api.jobAction(j.id, "cancel"))}><IconStop /></button>
                  )}
                  {j.status !== "running" && (
                    <button className="btn-ghost p-1" title="Remove from queue (keeps finished audio)" onClick={() => act(() => api.deleteJob(j.id))}><IconTrash /></button>
                  )}
                </div>
              </div>
              {j.status === "failed" && j.error && <p className="mt-1.5 line-clamp-3 text-[11px] text-danger">{j.error}</p>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
