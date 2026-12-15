// Service worker: context menus, keyboard shortcut, job watching,
// notifications and background playback (via an offscreen document).
import { call, cleanTitle, getPrefs, queueNarration, urlFor } from "./api.js";

const MENU = {
  selection: "alex-narrate-selection",
  preview: "alex-preview-selection",
  page: "alex-narrate-page",
};

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: MENU.selection, title: "Narrate “%s” with Alex", contexts: ["selection"] });
    chrome.contextMenus.create({ id: MENU.preview, title: "Quick preview with Alex", contexts: ["selection"] });
    chrome.contextMenus.create({ id: MENU.page, title: "Narrate this page with Alex", contexts: ["page"] });
  });
  chrome.alarms.create("alex-watch", { periodInMinutes: 0.5 });
});

chrome.alarms.onAlarm.addListener((a) => { if (a.name === "alex-watch") watch(); });

// ---- page text extraction (runs inside the tab) -------------------------
function extractPageText() {
  const pick = document.querySelector("article") || document.querySelector("main") || document.body;
  const clone = pick.cloneNode(true);
  clone.querySelectorAll("script,style,noscript,nav,footer,header,aside,form,button,figure figcaption,[aria-hidden=true]")
    .forEach((n) => n.remove());
  const blocks = [...clone.querySelectorAll("h1,h2,h3,p,li,blockquote")]
    .map((n) => n.innerText.replace(/\s+/g, " ").trim())
    .filter((t) => t.split(" ").length >= 3 || /[.!?]$/.test(t));
  const text = blocks.length ? blocks.join("\n\n") : clone.innerText;
  return { text, title: document.title };
}

async function selectionFromTab(tabId) {
  const [res] = await chrome.scripting.executeScript({ target: { tabId }, func: () => String(getSelection()) });
  return (res?.result || "").trim();
}

async function narrate(text, title, preview = false) {
  if (!text || !text.trim()) return notify("Nothing to narrate", "Select some text first.");
  try {
    const job = await queueNarration({ text, title: cleanTitle(title), preview });
    notify(preview ? "Preview queued" : "Narration queued",
      `${job.total_segments} segment(s) · ${job.title}`);
    setBadge();
    watch();
  } catch (e) {
    notify("Alex AI Voice Studio", e.message);
  }
}

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId === MENU.page && tab?.id) {
    try {
      const [res] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: extractPageText });
      await narrate(res.result.text, res.result.title || tab.title);
    } catch (e) {
      notify("Cannot read this page", e.message);
    }
    return;
  }
  // info.selectionText loses line breaks; read the live selection when possible.
  let text = info.selectionText || "";
  if (tab?.id) {
    try { text = (await selectionFromTab(tab.id)) || text; } catch { /* restricted page */ }
  }
  await narrate(text, tab?.title, info.menuItemId === MENU.preview);
});

chrome.commands.onCommand.addListener(async (command, tab) => {
  if (command !== "narrate-selection" || !tab?.id) return;
  try {
    await narrate(await selectionFromTab(tab.id), tab.title);
  } catch (e) {
    notify("Cannot read selection", e.message);
  }
});

// ---- job watching ----------------------------------------------------------
let watching = false;

async function watch() {
  if (watching) return;
  watching = true;
  try {
    for (let i = 0; i < 400; i++) {           // up to ~13 min per wake; alarms resume after
      const { watched = [] } = await chrome.storage.local.get("watched");
      if (!watched.length) break;
      let jobs;
      try { jobs = await call("/api/jobs"); } catch { break; }
      const remaining = [];
      for (const id of watched) {
        const job = jobs.find((j) => j.id === id);
        if (!job) continue;
        if (job.status === "completed") await onCompleted(job);
        else if (job.status === "failed") notify("Narration failed", `${job.title}: ${job.error || job.message || ""}`);
        else if (job.status !== "cancelled") remaining.push(id);
      }
      await chrome.storage.local.set({ watched: remaining });
      await setBadge(jobs.filter((j) => remaining.includes(j.id)));
      if (!remaining.length) break;
      await new Promise((r) => setTimeout(r, 2000));
    }
  } finally {
    watching = false;
  }
}

async function setBadge(active) {
  if (!active) {
    const { watched = [] } = await chrome.storage.local.get("watched");
    chrome.action.setBadgeText({ text: watched.length ? "…" : "" });
    chrome.action.setBadgeBackgroundColor({ color: "#f5a524" });
    return;
  }
  if (!active.length) return chrome.action.setBadgeText({ text: "" });
  const done = active.reduce((a, j) => a + j.done_segments, 0);
  const total = active.reduce((a, j) => a + j.total_segments, 0) || 1;
  chrome.action.setBadgeBackgroundColor({ color: "#f5a524" });
  chrome.action.setBadgeText({ text: `${Math.floor((done / total) * 100)}%` });
}

async function onCompleted(job) {
  const prefs = await getPrefs();
  if (job.output_id && prefs.autoPlay) await play(job.output_id, job.title);
  chrome.notifications.create(`done:${job.output_id}`, {
    type: "basic",
    iconUrl: "icons/icon128.png",
    title: "Narration ready",
    message: job.title,
    buttons: [{ title: "Play" }, { title: "Download" }],
  });
}

chrome.notifications.onButtonClicked.addListener(async (id, button) => {
  if (!id.startsWith("done:")) return;
  const outputId = id.slice(5);
  if (button === 0) await play(outputId);
  else await download(outputId);
});

function notify(title, message) {
  chrome.notifications.create({ type: "basic", iconUrl: "icons/icon128.png", title, message: message || "" });
}

// ---- playback & download -----------------------------------------------------
async function ensureOffscreen() {
  if (await chrome.offscreen.hasDocument()) return;
  await chrome.offscreen.createDocument({
    url: "offscreen.html",
    reasons: ["AUDIO_PLAYBACK"],
    justification: "Play narrations generated by the local studio",
  });
}

async function play(outputId, title) {
  await ensureOffscreen();
  const src = await urlFor(`/api/outputs/${outputId}/audio`);
  await chrome.storage.local.set({ nowPlaying: { outputId, title: title || "", src } });
  await chrome.runtime.sendMessage({ target: "offscreen", cmd: "play", src });
}

async function download(outputId) {
  await chrome.downloads.download({ url: await urlFor(`/api/outputs/${outputId}/download`) });
}

// Messages from the popup.
chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg?.target !== "background") return;
  (async () => {
    switch (msg.cmd) {
      case "narrate": return narrate(msg.text, msg.title, msg.preview);
      case "narratePage": {
        const [res] = await chrome.scripting.executeScript({ target: { tabId: msg.tabId }, func: extractPageText });
        return res.result;
      }
      case "play": return play(msg.outputId, msg.title);
      case "stop": {
        await chrome.storage.local.remove("nowPlaying");
        if (await chrome.offscreen.hasDocument()) await chrome.runtime.sendMessage({ target: "offscreen", cmd: "stop" });
        return true;
      }
      case "toggle":
        if (await chrome.offscreen.hasDocument()) return chrome.runtime.sendMessage({ target: "offscreen", cmd: "toggle" });
        return false;
      case "status":
        if (await chrome.offscreen.hasDocument()) return chrome.runtime.sendMessage({ target: "offscreen", cmd: "status" });
        return null;
      case "download": return download(msg.outputId);
      case "watch": return watch();
    }
  })().then((r) => reply({ ok: true, result: r }), (e) => reply({ ok: false, error: e.message }));
  return true;
});

chrome.runtime.onStartup.addListener(() => watch());
