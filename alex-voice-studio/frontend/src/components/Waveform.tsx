import { useEffect, useRef } from "react";

/** Canvas waveform from precomputed peaks with playback progress and click-to-seek. */
export function Waveform({ peaks, progress, onSeek, height = 64 }: {
  peaks: number[];
  progress: number; // 0..1
  onSeek?: (fraction: number) => void;
  height?: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth;
    canvas.width = w * dpr;
    canvas.height = height * dpr;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, height);
    const n = peaks.length || 1;
    const barW = Math.max(1, w / n);
    const max = Math.max(0.05, ...peaks);
    const mid = height / 2;
    for (let i = 0; i < peaks.length; i++) {
      const x = (i / n) * w;
      const h = Math.max(1, (peaks[i] / max) * (height - 6));
      ctx.fillStyle = i / n <= progress ? "#f5a524" : "#3a4350";
      ctx.fillRect(x, mid - h / 2, Math.max(1, barW - 0.6), h);
    }
  }, [peaks, progress, height]);

  return (
    <canvas
      ref={ref}
      className="w-full cursor-pointer"
      style={{ height }}
      onClick={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        onSeek?.((e.clientX - r.left) / r.width);
      }}
    />
  );
}
