import { useEffect, useState } from "react";
import type { EngineStatus, Job, MemorySnapshot } from "./api";
import { api } from "./api";

/** Live job + memory state over Server-Sent Events, with polling fallback. */
export function useLive() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [memory, setMemory] = useState<MemorySnapshot | null>(null);
  const [engine, setEngine] = useState<EngineStatus | null>(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let es: EventSource | null = null;
    let poll: number | undefined;
    let closed = false;

    const startPolling = () => {
      if (poll) return;
      poll = window.setInterval(async () => {
        try {
          const [j, s] = await Promise.all([api.jobs(), api.system()]);
          setJobs(j);
          setMemory(s.memory);
          setEngine(s.engine);
          setConnected(true);
        } catch {
          setConnected(false);
        }
      }, 2000);
    };

    const connect = () => {
      es = new EventSource("/api/events");
      es.addEventListener("jobs", (e) => {
        const data = JSON.parse((e as MessageEvent).data);
        setJobs(data.jobs);
        setEngine(data.engine);
        setConnected(true);
      });
      es.addEventListener("memory", (e) => setMemory(JSON.parse((e as MessageEvent).data)));
      es.onerror = () => {
        setConnected(false);
        es?.close();
        if (!closed) {
          startPolling();
          window.setTimeout(() => {
            if (!closed) {
              window.clearInterval(poll);
              poll = undefined;
              connect();
            }
          }, 4000);
        }
      };
    };
    connect();
    return () => {
      closed = true;
      es?.close();
      window.clearInterval(poll);
    };
  }, []);

  return { jobs, memory, engine, connected };
}
