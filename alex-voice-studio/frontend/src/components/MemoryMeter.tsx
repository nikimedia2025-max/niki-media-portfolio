import type { EngineStatus, MemorySnapshot } from "../api";
import { IconChip } from "./Icons";

const pressureStyle: Record<string, string> = {
  normal: "bg-signal/15 text-signal",
  warning: "bg-warn/15 text-warn",
  critical: "bg-danger/15 text-danger",
  unknown: "bg-ink-700 text-ink-300",
};

export function MemoryMeter({ memory, engine }: { memory: MemorySnapshot | null; engine: EngineStatus | null }) {
  if (!memory) return <div className="text-xs text-ink-400">Memory: —</div>;
  const pct = Math.min(100, (memory.used_gb / memory.total_gb) * 100);
  const bar = memory.pressure === "critical" ? "bg-danger" : memory.pressure === "warning" ? "bg-warn" : "bg-signal";
  return (
    <div className="flex items-center gap-3" title={`Swap used ${memory.swap_used_gb.toFixed(2)} GB · backend RSS ${memory.process_rss_gb.toFixed(2)} GB`}>
      <IconChip className="text-ink-400" />
      <div className="w-36 sm:w-44">
        <div className="mb-1 flex justify-between font-mono text-[11px] text-ink-300">
          <span>Unified memory</span>
          <span>{memory.used_gb.toFixed(1)} / {memory.total_gb.toFixed(0)} GB</span>
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-ink-700">
          <div className={`h-full ${bar} transition-all duration-700`} style={{ width: `${pct}%` }} />
        </div>
      </div>
      <span className={`chip ${pressureStyle[memory.pressure] ?? pressureStyle.unknown}`}>{memory.pressure}</span>
      {memory.mlx && (
        <span className="hidden font-mono text-[11px] text-ink-300 xl:inline" title="MLX active / peak / cache">
          MLX {memory.mlx.active_gb.toFixed(1)}G · peak {memory.mlx.peak_gb.toFixed(1)}G
        </span>
      )}
      <span className="hidden font-mono text-[11px] text-ink-400 lg:inline">
        {engine?.loaded_model ? `● ${engine.loaded_model}` : "○ no model loaded"}
      </span>
    </div>
  );
}
