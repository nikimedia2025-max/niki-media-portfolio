// Shared client for the local Alex AI Voice Studio backend.
export const DEFAULTS = {
  backend: "http://127.0.0.1:8765",
  voiceId: null,
  modelId: "qwen3-1.7b",
  format: "mp3",
  speed: 1,
  srt: "none",
  autoPlay: true,
};

export async function getPrefs() {
  const stored = await chrome.storage.local.get("prefs");
  return { ...DEFAULTS, ...(stored.prefs || {}) };
}

export async function setPrefs(patch) {
  const prefs = { ...(await getPrefs()), ...patch };
  await chrome.storage.local.set({ prefs });
  return prefs;
}

export function isLocalBackend(url) {
  try {
    const u = new URL(url);
    return u.protocol === "http:" && (u.hostname === "127.0.0.1" || u.hostname === "localhost");
  } catch {
    return false;
  }
}

export async function call(path, init = {}) {
  const { backend } = await getPrefs();
  if (!isLocalBackend(backend)) throw new Error("Backend must be on 127.0.0.1 or localhost");
  let res;
  try {
    res = await fetch(backend.replace(/\/$/, "") + path, init);
  } catch {
    throw new Error("Studio is not running. Start it on your Mac with ./start.sh");
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* not json */ }
    throw new Error(detail);
  }
  return res.json();
}

export const post = (path, body) =>
  call(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });

export async function urlFor(path) {
  const { backend } = await getPrefs();
  return backend.replace(/\/$/, "") + path;
}

/** Queue a narration job with the user's saved preferences. */
export async function queueNarration({ text, title, preview = false }) {
  const prefs = await getPrefs();
  let voiceId = prefs.voiceId;
  if (!voiceId) {
    const voices = await call("/api/voices");
    voiceId = (voices.find((v) => v.is_default) || voices[0] || {}).id;
    if (!voiceId) throw new Error("No voices in the studio yet");
  }
  const job = await post("/api/jobs", {
    title: (title || text.slice(0, 60)).trim(),
    text,
    voice_id: voiceId,
    model_id: prefs.modelId,
    priority: preview,
    settings: { format: prefs.format, speed: prefs.speed, srt: preview ? "none" : prefs.srt, preview },
  });
  const { watched = [] } = await chrome.storage.local.get("watched");
  await chrome.storage.local.set({ watched: [...watched.filter((id) => id !== job.id), job.id] });
  return job;
}

export function cleanTitle(s) {
  return (s || "").replace(/\s+/g, " ").trim().slice(0, 80);
}
