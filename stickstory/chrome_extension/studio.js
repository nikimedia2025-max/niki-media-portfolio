import { MOTIONS, timeline, drawFrame, mixVoiceFile, exportMp4, srt } from "./render.js";
import { POSES, putBlob, getBlob, clearBlobs, settings, planStoryboard, transcribeWords, generateImage, flowSend, findFlowTab, ensureFlowAccess } from "./providers.js";
import { analyse, alignByPauses, alignByWords, splitSentences } from "./align.js";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mmss = t => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0")}`;

// ------------------------------------------------------------------ project state
let P = { text: "", title: "", shots: [], voiceName: "", voiceDur: 0, speech: [], host: { name: "", desc: "", ref: "" } };
let stopFlag = false, working = false, lastVideo = null, voiceBuf = null, musicBuf = null, voiceURL = null;
const bitmaps = new Map();
const actx = new AudioContext();

async function load() { const r = await chrome.storage.local.get("project"); if (r.project) P = Object.assign(P, r.project); }
let saveT; const save = () => { clearTimeout(saveT); saveT = setTimeout(() => chrome.storage.local.set({ project: P }), 300); };

function status(msg, p, err) { $("status").textContent = msg; $("status").className = err ? "err" : ""; if (p != null) $("prog").style.width = Math.round(p * 100) + "%"; }
const fail = e => status("Lỗi: " + (e?.message || e), null, true);
function lock(on) { working = on; for (const id of ["plan", "realign", "runAll", "doImages", "doRender"]) $(id).disabled = on; }

// ------------------------------------------------------------------ settings
const form = $("settingsForm");
async function fillSettings() {
  const s = await settings();
  for (const el of form.elements) { if (!el.name) continue;
    if (el.type === "checkbox") el.checked = s[el.name] !== false; else if (s[el.name] != null) el.value = s[el.name]; }
}
$("openSettings").onclick = async () => { await fillSettings(); $("settings").showModal(); };
$("saveSettings").onclick = async () => {
  const s = await settings();
  for (const el of form.elements) { if (!el.name) continue; s[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value; }
  await chrome.storage.local.set({ settings: s });
};

// ------------------------------------------------------------------ voice file
async function voiceFile() { return getBlob("voicefile"); }
async function loadVoice() {
  const f = await voiceFile(); if (!f) { voiceBuf = null; return null; }
  if (!voiceBuf) voiceBuf = await actx.decodeAudioData(await f.arrayBuffer());
  if (voiceURL) URL.revokeObjectURL(voiceURL);
  voiceURL = URL.createObjectURL(f); $("voicePlayer").src = voiceURL; $("voicePlayer").hidden = false;
  $("voiceInfo").textContent = `${P.voiceName} · ${mmss(voiceBuf.duration)}`;
  return voiceBuf;
}
$("voiceFile").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  try {
    await putBlob("voicefile", f); voiceBuf = null; P.voiceName = f.name; P.words = null;
    const b = await loadVoice(); P.voiceDur = b.duration; save();
    if (P.shots.length) await align(); else status("Đã nhận file giọng. Dán kịch bản rồi bấm “Chia cảnh + canh theo giọng”.");
  } catch (err) { fail(new Error("Không đọc được file âm thanh này: " + err.message)); }
};

async function align() {
  const buf = await loadVoice(); if (!buf) throw new Error("Chưa chọn file giọng đọc.");
  const s = await settings(); const a = analyse(buf);
  let ranges;
  if (s.sttProvider && s.sttProvider !== "none") {
    if (!P.words) { status("Đang nhận diện từng chữ trong file giọng…", .5); P.words = await transcribeWords(s, await voiceFile()); }
    ranges = alignByWords(P.shots, P.words, buf.duration);
  } else ranges = alignByPauses(P.shots, a);
  P.shots.forEach((sh, i) => { sh.start = ranges[i].start; sh.end = ranges[i].end; });
  // speech parts, used to duck the music under the voice
  const sp = []; let t = a.speechStart; for (const p of a.pauses) { sp.push({ start: t, end: p.start }); t = p.end; } sp.push({ start: t, end: a.speechEnd });
  P.speech = sp; P.voiceDur = buf.duration; save(); renderCards();
  status(`Đã canh ${P.shots.length} cảnh theo giọng (${mmss(buf.duration)}). Bấm “Xem thử khớp giọng” để kiểm tra.`, 1);
}

// ------------------------------------------------------------------ host
function showHost() { $("hostImg").src = P.host.ref || "icons/icon128.png"; $("hostName").value = P.host.name; $("hostDesc").value = P.host.desc; }
$("hostFile").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  const bmp = await createImageBitmap(f), k = Math.min(1, 1024 / Math.max(bmp.width, bmp.height));
  const c = new OffscreenCanvas(Math.round(bmp.width * k), Math.round(bmp.height * k)); c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  const blob = await c.convertToBlob({ type: "image/png" });
  P.host.ref = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
  save(); showHost();
};
$("hostName").oninput = () => { P.host.name = $("hostName").value; save(); };
$("hostDesc").oninput = () => { P.host.desc = $("hostDesc").value; save(); };
const host = () => ({ name: P.host.name || "the host", desc: P.host.desc || "the character in the reference image", ref: P.host.ref });

// ------------------------------------------------------------------ storyboard
$("text").oninput = () => { P.text = $("text").value; save(); };
async function resetImages() { for (const sh of P.shots) sh.hasImage = false; bitmaps.clear(); lastVideo = null; $("outRow").hidden = true;
  const keep = await voiceFile(); await clearBlobs("img:"); if (keep) await putBlob("voicefile", keep); }

$("plan").onclick = async () => {
  if (working) return;
  const text = $("text").value.trim(); if (!text) return fail(new Error("Hãy dán kịch bản."));
  if (!(await voiceFile())) return fail(new Error("Hãy chọn file giọng đọc trước."));
  lock(true); stopFlag = false;
  try {
    const s = await settings();
    let shots, title = "";
    if (s.anthropicKey) {
      const sb = await planStoryboard(s, { script: text, host: host(), onPart: (k, n) => status(`Claude đang chia cảnh (phần ${k + 1}/${n})…`, .1 + .6 * k / n) });
      shots = sb.shots; title = sb.title;
    } else { shots = splitSentences(text); status("Chưa có Anthropic key: chia mỗi câu một cảnh."); }
    await resetImages();
    P.title = title; P.shots = shots; P.text = text;
    await align();
  } catch (e) { fail(e); }
  lock(false);
};
$("realign").onclick = async () => { if (working || !P.shots.length) return; lock(true); try { P.words = null; await align(); } catch (e) { fail(e); } lock(false); };

$("importSb").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  try {
    let json;
    if (f.name.endsWith(".zip")) { const z = await JSZip.loadAsync(f); const sbf = z.file("storyboard.json"); if (!sbf) throw new Error("Trong .zip không có storyboard.json"); json = JSON.parse(await sbf.async("string")); }
    else json = JSON.parse(await f.text());
    if (!Array.isArray(json.shots)) throw new Error("File không phải storyboard StickStory.");
    await resetImages();
    P.title = json.title || ""; P.shots = json.shots.map((x, i) => ({ id: i + 1, narration: String(x.narration || ""), type: x.type || "scene",
      image_prompt: String(x.image_prompt || x.narration || ""), host_in_shot: !!x.host_in_shot, pose: POSES.includes(x.pose) ? x.pose : "neutral",
      label: String(x.label || ""), motion: MOTIONS.includes(x.motion) ? x.motion : "push_in", paragraph_end: !!x.paragraph_end }));
    P.text = P.shots.map(x => x.narration).join(" "); $("text").value = P.text; save();
    if (await voiceFile()) await align(); else { renderCards(); status(`Đã nhập ${P.shots.length} cảnh. Chọn file giọng để canh.`); }
  } catch (err) { fail(err); }
  e.target.value = "";
};

function renderCards() {
  const box = $("cards");
  $("sbTitle").textContent = P.title ? "Storyboard: " + P.title : "Storyboard";
  if (!P.shots.length) { box.innerHTML = '<div class="empty">Chưa có cảnh. Chọn file giọng, dán kịch bản rồi bấm “Chia cảnh + canh theo giọng”.</div>'; $("sbInfo").textContent = ""; return; }
  const nImg = P.shots.filter(s => s.hasImage).length, aligned = P.shots.every(s => s.end > s.start);
  $("sbInfo").textContent = `${P.shots.length} cảnh · ${aligned ? mmss(P.shots.at(-1).end) : "chưa canh giọng"} · hình ${nImg}/${P.shots.length}`;
  box.innerHTML = P.shots.map((s, i) => `<div class="card" id="card${i}">
    <div class="thumb" data-i="${i}">${s.hasImage ? "" : "Chưa có hình"}</div>
    <div class="b">
      <span class="tag">#${s.id} · ${esc(s.type)}${s.host_in_shot ? " · " + esc(s.pose) : ""}${s.paragraph_end ? " · hết ý" : ""}</span>
      ${aligned ? `<div class="meta"><label class="tag">Bắt đầu (giây)<input type="number" step="0.1" min="0" data-i="${i}" data-f="start" value="${s.start.toFixed(2)}"${i === 0 ? " disabled" : ""}></label>
        <span class="tag" style="align-self:end">${mmss(s.start)} → ${mmss(s.end)} (${(s.end - s.start).toFixed(1)} s)</span></div>` : ""}
      <textarea data-i="${i}" data-f="narration" aria-label="Lời cảnh ${s.id}">${esc(s.narration)}</textarea>
      <textarea data-i="${i}" data-f="image_prompt" aria-label="Mô tả hình cảnh ${s.id}" style="min-height:44px">${esc(s.image_prompt)}</textarea>
      <div class="meta"><input type="text" data-i="${i}" data-f="label" value="${esc(s.label)}" placeholder="Nhãn chữ">
        <select data-i="${i}" data-f="motion">${MOTIONS.map(m => `<option${m === s.motion ? " selected" : ""}>${m}</option>`).join("")}</select></div>
      <label class="check tag"><input type="checkbox" data-i="${i}" data-f="host_in_shot"${s.host_in_shot ? " checked" : ""}> Có nhân vật trong cảnh</label>
      <div class="acts"><button data-act="img" data-i="${i}">Tạo lại hình</button>
        <label class="filebtn">Ảnh của tôi<input type="file" accept="image/*" data-act="own" data-i="${i}" hidden></label></div>
    </div></div>`).join("");
  P.shots.forEach((s, i) => s.hasImage && showThumb(i));
}
async function showThumb(i) {
  const s = P.shots[i], el = document.querySelector(`.thumb[data-i="${i}"]`); if (!el) return;
  const b = await getBlob("img:" + s.id); if (!b) return;
  const url = URL.createObjectURL(b), im = new Image(); im.onload = () => URL.revokeObjectURL(url); im.src = url; im.alt = "Cảnh " + s.id;
  el.textContent = ""; el.appendChild(im);
}
$("cards").addEventListener("input", e => {
  const { i, f } = e.target.dataset; if (i == null || !f || e.target.type === "file") return;
  const sh = P.shots[+i];
  if (f === "start") {   // move the cut between shot i-1 and shot i
    const prev = P.shots[+i - 1], v = +e.target.value;
    if (!prev || !(v > prev.start + 0.3 && v < sh.end - 0.3)) return;
    sh.start = v; prev.end = v; save(); return;
  }
  sh[f] = e.target.type === "checkbox" ? e.target.checked : e.target.value; save();
});
$("cards").addEventListener("change", async e => {
  const t = e.target;
  if (t.dataset.f === "start") { renderCards(); return; }
  if (t.dataset.act !== "own") return; const f = t.files[0]; if (!f) return;
  const s = P.shots[+t.dataset.i]; await putBlob("img:" + s.id, f); s.hasImage = true; bitmaps.delete(s.id); save(); showThumb(+t.dataset.i); renderCards();
});
$("cards").addEventListener("click", async e => {
  const th = e.target.closest(".thumb");
  if (th) { const s = P.shots[+th.dataset.i]; if (s.end > s.start && $("voicePlayer").src) { $("voicePlayer").currentTime = s.start; } return still(+th.dataset.i); }
  const b = e.target.closest("button[data-act]"); if (!b || working) return;
  lock(true); stopFlag = false;
  try { await makeImages([+b.dataset.i], true); } catch (err) { fail(err); }
  lock(false); renderCards();
});

async function bitmap(s) {
  if (bitmaps.has(s.id)) return bitmaps.get(s.id);
  const b = await getBlob("img:" + s.id); if (!b) return null;
  const bmp = await createImageBitmap(b); bitmaps.set(s.id, bmp); return bmp;
}
async function still(i) {
  const c = $("view"), s = P.shots[i]; $("player").hidden = true; c.hidden = false;
  drawFrame(c.getContext("2d"), c.width, c.height, await bitmap(s), s, 0.8, 3, { subtitles: $("subs").checked });
  document.querySelectorAll(".card.on").forEach(n => n.classList.remove("on")); $("card" + i)?.classList.add("on");
}

// ------------------------------------------------------------------ preview: the voice file drives the pictures
let previewing = false;
$("previewBtn").onclick = async () => {
  const a = $("voicePlayer");
  if (previewing) { a.pause(); return; }
  if (!P.shots.length || !(P.shots[0].end > 0) || !a.src) return fail(new Error("Cần storyboard đã canh giọng."));
  for (const s of P.shots) await bitmap(s);
  previewing = true; $("previewBtn").textContent = "❚❚ Tạm dừng xem thử";
  $("player").hidden = true; $("view").hidden = false;
  const c = $("view"), ctx = c.getContext("2d"); let cur = -1;
  if (a.ended || a.currentTime >= a.duration - 0.05) a.currentTime = 0;
  await a.play();
  const loop = () => {
    const t = a.currentTime, i = Math.max(0, P.shots.findIndex(s => t >= s.start && t < s.end)), s = P.shots[i];
    drawFrame(ctx, c.width, c.height, bitmaps.get(s.id), s, t - s.start, s.end - s.start, { subtitles: $("subs").checked });
    if (i !== cur) { cur = i; document.querySelectorAll(".card.on").forEach(n => n.classList.remove("on")); const card = $("card" + i); card?.classList.add("on"); card?.scrollIntoView({ block: "nearest" }); }
    if (!a.paused && !a.ended) requestAnimationFrame(loop); else { previewing = false; $("previewBtn").textContent = "Xem thử khớp giọng"; }
  };
  requestAnimationFrame(loop);
};

// ------------------------------------------------------------------ pictures
const FLOW_HOME = "https://labs.google/fx/tools/flow";
const waitLoaded = id => new Promise(res => { const t0 = Date.now();
  const tick = async () => { const t = await chrome.tabs.get(id).catch(() => null);
    if (!t || (t.status === "complete" && Date.now() - t0 > 1500) || Date.now() - t0 > 30000) return res(t); setTimeout(tick, 500); }; tick(); });

/** Flow in its own window (a background tab is slowed down by Chrome), opened and set up without any clicks from the user. */
let flowSetAt = 0;
async function prepareFlow(s) {
  let t = await findFlowTab();
  if (t && Date.now() - flowSetAt < 10 * 60000 && (await flowSend({ type: "flow-ping" }).catch(() => ({}))).ready) return;
  const me = await chrome.tabs.getCurrent();
  if (!t) {
    status("Đang mở Google Flow…");
    const w = await chrome.windows.create({ url: FLOW_HOME, focused: false, width: 1280, height: 900 });
    await waitLoaded(w.tabs[0].id); await sleep(2500);
    t = await findFlowTab();
    if (!t) throw new Error("Đã mở Google Flow nhưng chưa vào được (có thể cần đăng nhập). Đăng nhập Google Flow trong cửa sổ vừa mở rồi bấm lại.");
  } else if (me && t.windowId === me.windowId) {
    await chrome.windows.create({ tabId: t.id, focused: false, width: 1280, height: 900 });   // keep Flow visible while the studio works
    await chrome.tabs.update(me.id, { active: true });
  }
  if (!(await ensureFlowAccess(t))) throw new Error(`Cần cho phép extension truy cập ${new URL(t.url).host} để điều khiển Flow.`);
  let r = await flowSend({ type: "flow-ping" });
  if (r.signedOut) throw new Error("Google Flow đang yêu cầu đăng nhập. Đăng nhập trong cửa sổ Flow rồi bấm lại.");
  if (!r.ready) {
    status("Đang tạo project mới trên Flow…");
    r = await flowSend({ type: "flow-newproject" });
    if (!r.ready) throw new Error("Không tự mở được project trên Flow. Mở (hoặc tạo) một project trong cửa sổ Flow rồi bấm lại.");
  }
  const model = s.flowModel || "Nano Banana", ratio = s.flowRatio || "16:9";
  status(`Đang chọn ${model}, khung ${ratio} trên Flow…`);
  const su = await flowSend({ type: "flow-setup", model, ratio });
  flowSetAt = Date.now();
  const miss = [!su.model && model, !su.ratio && "khung " + ratio].filter(Boolean);
  $("flowState").innerHTML = miss.length
    ? `<span class="warn">Chưa tự chọn được ${esc(miss.join(" và "))} trên Flow. Vẫn chạy tiếp; nếu muốn, chọn tay một lần trong cửa sổ Flow (Flow nhớ cho các lần sau).</span>`
    : `<span class="ok">Flow: ${esc(model)}, khung ${esc(ratio)}. Đang chạy lần lượt.</span>`;
}

async function makeImages(idx, force) {
  const s = await settings();
  if (s.imageProvider !== "gemini" && idx.some(i => force || !P.shots[i].hasImage)) await prepareFlow(s);
  const failed = []; let lastErr = "";
  for (const [n, i] of idx.entries()) {
    if (stopFlag) throw new Error("Đã dừng.");
    const shot = P.shots[i];
    if (!force && shot.hasImage) continue;
    status(`Tạo hình cảnh ${shot.id} (${n + 1}/${idx.length}) trên ${s.imageProvider === "gemini" ? "Gemini" : "Google Flow"}…${failed.length ? ` · lỗi ${failed.length} cảnh` : ""}`, n / idx.length);
    let blob = null, err = null;
    for (let tries = 0; tries < 2 && !blob && !stopFlag; tries++) {
      try { blob = await generateImage(s, shot, host()); } catch (e) { err = e; if (tries === 0) await sleep(5000); }
    }
    if (!blob) {
      if (stopFlag) throw new Error("Đã dừng.");
      failed.push(shot.id);
      if (idx.length === 1) throw new Error(`Cảnh ${shot.id}: ${err?.message || err}`);
      lastErr = err?.message || String(err);
      continue;
    }
    await putBlob("img:" + shot.id, blob); shot.hasImage = true; bitmaps.delete(shot.id); save(); showThumb(i); still(i);
    if (s.imageProvider !== "gemini" && s.flowDelay) await sleep(s.flowDelay * 1000);
  }
  if (failed.length) status(`Xong phần hình, còn ${failed.length} cảnh lỗi (${failed.slice(0, 10).join(", ")}${failed.length > 10 ? "…" : ""}). Bấm “Tạo lại hình” ở từng cảnh, hoặc “Chỉ tạo hình” để thử lại tất cả cảnh còn trống. Lỗi gần nhất: ${lastErr}`, null, true);
  return failed;
}

// ------------------------------------------------------------------ video
$("music").onchange = async e => { const f = e.target.files[0]; musicBuf = f ? await actx.decodeAudioData(await f.arrayBuffer()) : null; };

async function render() {
  const buf = await loadVoice(); if (!buf) throw new Error("Chưa có file giọng đọc.");
  if (!P.shots.every(s => s.end > s.start)) await align();
  const missing = P.shots.filter(s => !s.hasImage).map(s => s.id);
  if (missing.length) status(`Lưu ý: cảnh ${missing.slice(0, 8).join(", ")}${missing.length > 8 ? "…" : ""} chưa có hình.`);
  const tl = timeline(P.shots), total = tl.at(-1).start + tl.at(-1).dur;
  status("Đang chuẩn bị âm thanh…", 0);
  const audio = await mixVoiceFile(buf, total, musicBuf, P.speech);
  const images = {}; for (const s of P.shots) images[s.id] = await bitmap(s);
  const [W, H] = $("res").value.split("x").map(Number);
  const { blob, audioCodec } = await exportMp4({ shots: P.shots, images, audio, W, H, subtitles: $("subs").checked,
    onProgress: p => { status(`Đang dựng video… ${Math.round(p * 100)}%`, p); if (stopFlag) throw new Error("Đã dừng."); } });
  lastVideo = blob;
  $("player").src = URL.createObjectURL(blob); $("player").hidden = false; $("view").hidden = true; $("outRow").hidden = false;
  status(`Xong! Video ${mmss(total)}, ${(blob.size / 1048576).toFixed(1)} MB${!audioCodec ? " (máy này không mã hoá được âm thanh: video chưa có tiếng)" : audioCodec === "opus" ? " (âm thanh Opus)" : ""}. Đã lưu vào Downloads/StickStory.`, 1);
  await download(blob, fileBase() + ".mp4");
}

const all = () => P.shots.map((_, i) => i);
async function step(fn) {
  if (working) return; if (!P.shots.length) return fail(new Error("Chưa có storyboard."));
  lock(true); stopFlag = false;
  try { await fn(); } catch (e) { fail(e); }
  lock(false); renderCards();
}
$("doImages").onclick = () => step(async () => { if (!(await makeImages(all())).length) status("Đã tạo xong hình.", 1); });
$("doRender").onclick = () => step(render);
$("runAll").onclick = () => step(async () => { await makeImages(all()); renderCards(); await render(); });
$("stop").onclick = () => { stopFlag = true; $("voicePlayer").pause(); status("Đang dừng…"); };

// ------------------------------------------------------------------ files out
const fileBase = () => (P.title || P.voiceName.replace(/\.[^.]+$/, "") || "stickstory").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/gi, "d").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "").toLowerCase().slice(0, 60) || "stickstory";
async function download(blob, name) {
  const url = URL.createObjectURL(blob);
  await chrome.downloads.download({ url, filename: "StickStory/" + name, saveAs: false });
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
$("saveMp4").onclick = () => lastVideo && download(lastVideo, fileBase() + ".mp4");
$("saveSrt").onclick = () => download(new Blob([srt(P.shots)], { type: "text/plain" }), fileBase() + ".srt");
$("saveZip").onclick = async () => {
  const z = new JSZip();
  z.file("storyboard.json", JSON.stringify({ title: P.title, language: "vi", host: P.host.name, shots: P.shots }, null, 1));
  z.file("subtitles.srt", srt(P.shots));
  for (const s of P.shots) { const im = await getBlob("img:" + s.id); if (im) z.file(`images/shot_${String(s.id).padStart(3, "0")}.png`, im); }
  download(await z.generateAsync({ type: "blob" }), fileBase() + "-hinh.zip");
};

// ------------------------------------------------------------------ Flow tab
$("openFlow").onclick = async () => { const t = await findFlowTab();
  if (t) { await chrome.windows.update(t.windowId, { focused: true }); await chrome.tabs.update(t.id, { active: true }); }
  else await chrome.windows.create({ url: FLOW_HOME, width: 1280, height: 900 }); };
$("checkFlow").onclick = async () => {
  $("flowState").textContent = "Đang kết nối với tab Flow…";
  try {
    const tab = await findFlowTab();
    if (!tab) {
      const all = (await chrome.tabs.query({})).filter(t => /^https?:/.test(t.url || "")).map(t => `${t.title} — ${t.url}`).slice(0, 8);
      $("flowState").innerHTML = `<span class="warn">Chưa thấy tab Google Flow trong các tab đang mở:</span><br><span class="small">${all.map(esc).join("<br>") || "(không có tab web nào)"}</span>`;
      return;
    }
    if (!(await ensureFlowAccess(tab))) throw new Error(`Cần cho phép extension truy cập ${new URL(tab.url).host} để điều khiển Flow. Bấm Kiểm tra lại và chọn Cho phép.`);
    const r = await flowSend({ type: "flow-ping" });
    const where = `<br><span class="small">Tab: ${esc((r.url || "").slice(0, 90))}</span>`;
    $("flowState").innerHTML = (r.ready
      ? `<span class="ok">Đã kết nối Flow, thấy ô nhập prompt${r.button ? " và nút Tạo" : " (chưa thấy nút Tạo: bấm “Dạy vị trí”)"}. Sẵn sàng.</span>`
      : r.signedOut ? '<span class="warn">Đã kết nối nhưng Flow đang ở trang đăng nhập. Đăng nhập Google rồi mở một project.</span>'
      : '<span class="warn">Đã kết nối tab Flow nhưng chưa thấy ô nhập prompt. Mở (hoặc tạo) một project trong Flow rồi bấm Kiểm tra lại. Vẫn không được thì bấm “Dạy vị trí”.</span>') + where;
  } catch (e) { $("flowState").innerHTML = `<span class="warn">${esc(e.message)}</span>`; } };
$("teachFlow").onclick = async () => {
  const t = await findFlowTab(); if (!t) { $("flowState").innerHTML = '<span class="warn">Chưa thấy tab Google Flow.</span>'; return; }
  if (!(await ensureFlowAccess(t))) { $("flowState").innerHTML = '<span class="warn">Cần cho phép extension truy cập trang Flow.</span>'; return; }
  await chrome.tabs.update(t.id, { active: true }); await chrome.windows.update(t.windowId, { focused: true });
  try { await flowSend({ type: "flow-calibrate" }); $("flowState").innerHTML = '<span class="ok">Đã nhớ vị trí ô prompt và nút Tạo.</span>'; }
  catch (e) { $("flowState").innerHTML = `<span class="warn">${esc(e.message)}</span>`; } };

// ------------------------------------------------------------------ start
(async () => {
  await load();
  $("text").value = P.text; showHost(); renderCards();
  try { await loadVoice(); } catch {}
  if (P.shots.length) still(0);
})();
