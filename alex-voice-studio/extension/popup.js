import { call, getPrefs, isLocalBackend, setPrefs, urlFor } from "./api.js";

const $ = (id) => document.getElementById(id);
const bg = (msg) => chrome.runtime.sendMessage({ target: "background", ...msg });

const fmt = (s) => {
  s = Math.max(0, Math.round(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}` : `${m}:${String(x).padStart(2, "0")}`;
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let prefs;
let timer;

function showError(msg) {
  $("error").hidden = !msg;
  $("error").textContent = msg || "";
}

function updateCounts() {
  const words = $("text").value.trim() ? $("text").value.trim().split(/\s+/).length : 0;
  const speed = Number($("speed").value);
  $("counts").textContent = `${words.toLocaleString()} words · ${$("text").value.length.toLocaleString()} chars · ≈ ${fmt((words / 150) * 60 / speed)}`;
  $("speedVal").textContent = `${speed.toFixed(2)}×`;
  $("generate").disabled = $("preview").disabled = !words;
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab;
}

async function readSelection() {
  const tab = await activeTab();
  if (!tab?.id) return "";
  try {
    const [res] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => String(getSelection()) });
    return (res?.result || "").trim();
  } catch {
    return ""; // chrome:// pages and the Web Store cannot be scripted
  }
}

async function connect() {
  try {
    const [system, voices, models] = await Promise.all([call("/api/system"), call("/api/voices"), call("/api/models")]);
    $("offline").hidden = true;
    $("online").hidden = false;
    const p = system.memory.pressure;
    const color = p === "critical" ? "var(--bad)" : p === "warning" ? "var(--warn)" : "var(--ok)";
    $("status").innerHTML = `<span class="dot" style="background:${color}"></span>Connected · memory ${esc(p)} · ${system.memory.used_gb.toFixed(1)}/${system.memory.total_gb.toFixed(0)} GB`;

    $("voice").innerHTML = voices.map((v) => `<option value="${esc(v.id)}">${esc(v.name)}${v.is_default ? " ★" : ""}</option>`).join("");
    const voiceId = voices.some((v) => v.id === prefs.voiceId) ? prefs.voiceId : (voices.find((v) => v.is_default) || voices[0] || {}).id;
    if (voiceId) $("voice").value = voiceId;
    $("model").innerHTML = models.tts.map((m) =>
      `<option value="${esc(m.id)}"${m.downloaded ? "" : " disabled"}>${esc(m.label)}${m.downloaded ? "" : " (not downloaded)"}</option>`).join("");
    $("model").value = models.tts.some((m) => m.id === prefs.modelId && m.downloaded) ? prefs.modelId
      : (models.tts.find((m) => m.downloaded) || models.tts[0]).id;
    await refreshLists();
    clearInterval(timer);
    timer = setInterval(refreshLists, 1500);
  } catch (e) {
    $("online").hidden = true;
    $("offline").hidden = false;
    $("status").textContent = "Offline";
    $("offline").querySelector("p:nth-of-type(2)").textContent =
      e.message.startsWith("Studio is not running") ? "Start it on your Mac:" : `${e.message}. Start it on your Mac:`;
  }
}

async function refreshLists() {
  let jobs, outputs;
  try {
    [jobs, outputs] = await Promise.all([call("/api/jobs"), call("/api/outputs")]);
  } catch {
    return connect();
  }
  const active = jobs.filter((j) => ["queued", "running", "paused", "failed"].includes(j.status)).slice(0, 6);
  $("jobs").innerHTML = active.length ? active.map((j) => {
    const pct = j.total_segments ? (j.done_segments / j.total_segments) * 100 : 0;
    const eta = j.eta_seconds != null ? ` · ETA ${fmt(j.eta_seconds)}` : "";
    const btn = j.status === "running" || j.status === "queued" ? ["pause", "Pause"]
      : j.status === "paused" ? ["resume", "Resume"] : ["retry", "Retry"];
    return `<li><div class="row between gap"><span class="ellipsis grow">${esc(j.title)}</span><span class="chip ${esc(j.status)}">${esc(j.status)}</span></div>
      <div class="bar"><i style="width:${pct}%"></i></div>
      <div class="row between"><span class="sub">${j.done_segments}/${j.total_segments} segments${eta}</span>
      <span><button class="ghost sm" data-job="${esc(j.id)}" data-act="${btn[0]}">${btn[1]}</button><button class="ghost sm" data-job="${esc(j.id)}" data-act="cancel">Cancel</button></span></div>
      ${j.status === "failed" && j.error ? `<div class="sub" style="color:var(--bad)">${esc(j.error)}</div>` : ""}</li>`;
  }).join("") : `<li class="empty">Nothing in progress</li>`;

  const recent = outputs.filter((o) => o.exists).slice(0, 5);
  $("outputs").innerHTML = recent.length ? recent.map((o) => `<li class="row gap">
      <button class="round" data-play="${esc(o.id)}" data-title="${esc(o.title)}" title="Play">▶</button>
      <div class="grow"><div class="ellipsis">${esc(o.title)}</div><div class="sub">${fmt(o.duration)} · ${esc(o.format.toUpperCase())} · ${esc(o.voice_name)}</div></div>
      <button class="ghost sm" data-dl="${esc(o.id)}" title="Download">⬇</button>
      ${o.srt_path ? `<a class="ghost sm" href="${esc(srtUrl(o.id))}" target="_blank" title="Subtitles">SRT</a>` : ""}
    </li>`).join("") : `<li class="empty">No narrations yet</li>`;

  await refreshPlayer();
}

// Built synchronously from the cached backend address.
function srtUrl(id) {
  return `${prefs.backend.replace(/\/$/, "")}/api/outputs/${id}/srt`;
}

async function refreshPlayer() {
  const { nowPlaying } = await chrome.storage.local.get("nowPlaying");
  if (!nowPlaying) { $("player").hidden = true; return; }
  const res = await bg({ cmd: "status" });
  const st = res?.result;
  if (!st || !st.src) { $("player").hidden = true; return; }
  $("player").hidden = false;
  $("npTitle").textContent = nowPlaying.title || "Narration";
  $("toggle").textContent = st.playing ? "❚❚" : "▶";
  $("npBar").style.width = st.duration ? `${(st.time / st.duration) * 100}%` : "0";
}

async function submit(preview) {
  showError("");
  const text = $("text").value.trim();
  if (!text) return;
  await setPrefs({ voiceId: $("voice").value, modelId: $("model").value, format: $("format").value, speed: Number($("speed").value) });
  $("generate").disabled = $("preview").disabled = true;
  const res = await bg({ cmd: "narrate", text, title: $("title").value || (await activeTab())?.title, preview });
  if (!res?.ok) showError(res?.error || "Could not queue narration");
  updateCounts();
  refreshLists();
}

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button,a");
  if (!t) return;
  if (t.dataset.job) {
    try { await call(`/api/jobs/${t.dataset.job}/${t.dataset.act}`, { method: "POST" }); } catch (err) { showError(err.message); }
    if (t.dataset.act === "resume" || t.dataset.act === "retry") bg({ cmd: "watch" });
    refreshLists();
  } else if (t.dataset.play) {
    await bg({ cmd: "play", outputId: t.dataset.play, title: t.dataset.title });
    setTimeout(refreshPlayer, 300);
  } else if (t.dataset.dl) {
    await bg({ cmd: "download", outputId: t.dataset.dl });
  }
});

async function init() {
  prefs = await getPrefs();
  $("backend").value = prefs.backend;
  $("autoPlay").checked = prefs.autoPlay;
  $("srt").checked = prefs.srt !== "none";
  $("format").value = prefs.format;
  $("speed").value = String(prefs.speed);

  const { draft } = await chrome.storage.local.get("draft");
  const selection = await readSelection();
  $("text").value = selection || draft || "";
  updateCounts();

  $("text").addEventListener("input", () => { updateCounts(); chrome.storage.local.set({ draft: $("text").value }); });
  $("speed").addEventListener("input", updateCounts);
  $("generate").addEventListener("click", () => submit(false));
  $("preview").addEventListener("click", () => submit(true));
  $("useSelection").addEventListener("click", async () => {
    const s = await readSelection();
    if (s) { $("text").value = s; updateCounts(); } else showError("No text is selected on this page.");
  });
  $("usePage").addEventListener("click", async () => {
    const tab = await activeTab();
    const res = await bg({ cmd: "narratePage", tabId: tab?.id });
    if (res?.ok && res.result?.text) {
      $("text").value = res.result.text;
      $("title").value = res.result.title || "";
      updateCounts();
    } else showError("This page cannot be read (browser pages and the Web Store are protected).");
  });
  $("toggle").addEventListener("click", async () => { await bg({ cmd: "toggle" }); refreshPlayer(); });
  $("stop").addEventListener("click", async () => { await bg({ cmd: "stop" }); refreshPlayer(); });
  $("retry").addEventListener("click", connect);
  $("openStudio").addEventListener("click", async (e) => { e.preventDefault(); chrome.tabs.create({ url: await urlFor("/") }); });
  for (const [id, key] of [["voice", "voiceId"], ["model", "modelId"], ["format", "format"]]) {
    $(id).addEventListener("change", () => setPrefs({ [key]: $(id).value }));
  }
  $("speed").addEventListener("change", () => setPrefs({ speed: Number($("speed").value) }));
  $("autoPlay").addEventListener("change", () => setPrefs({ autoPlay: $("autoPlay").checked }));
  $("srt").addEventListener("change", () => setPrefs({ srt: $("srt").checked ? "alignment" : "none" }));
  $("backend").addEventListener("change", async () => {
    const v = $("backend").value.trim();
    if (!isLocalBackend(v)) return showError("Only http://127.0.0.1:<port> or http://localhost:<port> is allowed.");
    prefs = await setPrefs({ backend: v });
    connect();
  });
  connect();
}

init();
