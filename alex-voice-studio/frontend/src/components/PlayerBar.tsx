import { useEffect, useRef, useState } from "react";
import type { Output } from "../api";
import { api } from "../api";
import { formatDuration } from "../utils";
import { IconPause, IconPlay } from "./Icons";
import { Waveform } from "./Waveform";

export function PlayerBar({ output }: { output: Output | null }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);

  useEffect(() => {
    const a = audio.current;
    if (!a || !output) return;
    a.src = api.outputAudioUrl(output.id);
    a.play().catch(() => setPlaying(false));
  }, [output?.id]);

  if (!output) {
    return (
      <div className="panel flex h-[92px] items-center justify-center text-xs text-ink-400">
        Select a narration from History to preview it here.
      </div>
    );
  }

  const toggle = () => {
    const a = audio.current;
    if (!a) return;
    if (a.paused) a.play();
    else a.pause();
  };

  return (
    <div className="panel flex items-center gap-4 px-4 py-3">
      <audio
        ref={audio}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
      />
      <button className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-amber-glow text-ink-950" onClick={toggle} aria-label={playing ? "Pause" : "Play"}>
        {playing ? <IconPause width={20} height={20} /> : <IconPlay width={20} height={20} />}
      </button>
      <div className="min-w-0 flex-1">
        <div className="mb-1 flex justify-between text-xs">
          <span className="truncate font-medium">{output.title}</span>
          <span className="font-mono text-ink-300">{formatDuration(time)} / {formatDuration(duration || output.duration)}</span>
        </div>
        <Waveform
          peaks={output.peaks}
          height={48}
          progress={duration ? time / duration : 0}
          onSeek={(f) => { if (audio.current && duration) audio.current.currentTime = f * duration; }}
        />
      </div>
    </div>
  );
}
