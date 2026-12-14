import { STYLE, MOTIONS, timeline, drawFrame, trimBounds, mixAudio, exportMp4, srt } from "./render.js";
import { POSES, putBlob, getBlob, clearBlobs, settings, writeScript, planStoryboard, speak, elevenVoices,
  generateImage, flowSend, findFlowTab } from "./providers.js";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ------------------------------------------------------------------ project state
let P = { mode: "script", text: "", minutes: 5, title: "", shots: [],
  host: { name: "", desc: "", personality: "", ref: "" } };
let stopFlag = false, working = false, lastVideo = null;
const bitmaps = new Map();   // id -> ImageBitmap
const audioCtx = new AudioContext();

async function load() { const r = await chrome.storage.local.get("project"); if (r.project) P = Object.assign(P, r.project); }
let saveT; const save = () => { clearTimeout(saveT); saveT = setTimeout(() => chrome.storage.local.set({ project: P }), 300); };

// ------------------------------------------------------------------ status
function status(msg, p, err) { $("status").textContent = msg; $("status").className = err ? "err" : ""; if (p != null) $("prog").style.width = Math.round(p * 100) + "%"; }
const fail = e => status("Lỗi: " + (e?.message || e), null, true);
function lock(on) { working = on; for (const id of ["plan", "runAll", "doVoice", "doImages", "doRender"]) $(id).disabled = on; }

// ------------------------------------------------------------------ settings dialog
const form = $("settingsForm");
async function fillSettings() {
  const s = await settings();
  for (const el of form.elements) { if (!el.name) continue;
    if (el.type === "checkbox") el.checked = s[el.name] !== false; else if (s[el.name] != null) {
      if (el.name === "elevenVoice" && s.elevenVoice && ![...el.options].some(o => o.value === s.elevenVoice))
        el.add(new Option(s.elevenVoiceName || s.elevenVoice, s.elevenVoice));
      el.value = s[el.name]; } }
}
$("openSettings").onclick = async () => { await fillSettings(); $("settings").showModal(); };
$("saveSettings").onclick = async () => {
  const s = await settings();
  for (const el of form.elements) { if (!el.name) continue; s[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value; }
  const sel = form.elements.elevenVoice; s.elevenVoiceName = sel.selectedOptions[0]?.textContent || "";
  await chrome.storage.local.set({ settings: s });
};
$("loadVoices").onclick = async () => {
  try { const list = await elevenVoices(form.elements.elevenKey.value.trim());
    const sel = $("elevenVoice"), cur = sel.value; sel.innerHTML = "";
    for (const v of list) sel.add(new Option(v.name, v.id)); if (cur) sel.value = cur;
  } catch (e) { alertInDialog("Không tải được giọng: " + e.message); }
};
function alertInDialog(msg) { let p = form.querySelector(".derr"); if (!p) { p = document.createElement("p"); p.className = "small warn derr"; form.prepend(p); } p.textContent = msg; }

// ------------------------------------------------------------------ host
function showHost() {
  $("hostImg").src = P.host.ref || "icons/icon128.png";
  $("hostName").value = P.host.name; $("hostDesc").value = P.host.desc; $("hostPersona").value = P.host.personality;
}
$("hostFile").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  const bmp = await createImageBitmap(f), s = Math.min(1, 1024 / Math.max(bmp.width, bmp.height));
  const c = new OffscreenCanvas(Math.round(bmp.width * s), Math.round(bmp.height * s)); c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  const blob = await c.convertToBlob({ type: "image/png" });
  P.host.ref = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
  save(); showHost();
};
for (const [id, k] of [["hostName", "name"], ["hostDesc", "desc"], ["hostPersona", "personality"]]) $(id).oninput = () => { P.host[k] = $(id).value; save(); };
const host = () => ({ name: P.host.name || "Host", desc: P.host.desc || "the character in the reference image", personality: P.host.personality, ref: P.host.ref });

// ------------------------------------------------------------------ content
function setMode(m) { P.mode = m; $("modeScript").setAttribute("aria-pressed", m === "script"); $("modeIdea").setAttribute("aria-pressed", m === "idea");
  $("ideaOpts").hidden = m !== "idea"; $("plan").textContent = m === "idea" ? "Claude viết + chia cảnh" : "Claude chia cảnh";
  $("text").placeholder = m === "idea" ? "Ví dụ: Nếu khủng long thống trị 165 triệu năm, sao chúng không trở nên thông minh?" : "Dán kịch bản. Mỗi đoạn ý cách nhau một dòng trống: video sẽ nghỉ lâu hơn ở đó."; save(); }
$("modeScript").onclick = () => setMode("script"); $("modeIdea").onclick = () => setMode("idea");
$("text").oninput = () => { P.text = $("text").value; save(); };
$("minutes").oninput = () => { P.minutes = +$("minutes").value || 5; save(); };

async function resetMedia() { await clearBlobs(); bitmaps.clear(); lastVideo = null; $("outRow").hidden = true; }

$("plan").onclick = async () => {
  if (working) return;
  const text = $("text").value.trim(); if (!text) return fail(new Error("Hãy nhập kịch bản hoặc ý tưởng."));
  lock(true); stopFlag = false;
  try {
    const s = await settings();
    let script = text;
    if (P.mode === "idea") { status("Claude đang viết kịch bản…", .05);
      script = await writeScript(s, { idea: text, minutes: P.minutes, host: host(), onText: t => { $("text").value = t; } });
      P.text = script; setMode("script"); $("text").value = script; }
    const sb = await planStoryboard(s, { script, host: host(), onPart: (k, n) => status(`Claude đang chia cảnh (phần ${k + 1}/${n})…`, .2 + .7 * k / n) });
    await resetMedia();
    P.title = sb.title; P.shots = sb.shots; save(); renderCards();
    status(`Xong ${P.shots.length} cảnh. Kiểm tra storyboard rồi bấm “Làm tất cả”.`, 1);
  } catch (e) { fail(e); }
  lock(false);
};

$("importSb").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  try {
    let json;
    if (f.name.endsWith(".zip")) { const z = await JSZip.loadAsync(f); const sbf = z.file("storyboard.json"); if (!sbf) throw new Error("Trong .zip không có storyboard.json"); json = JSON.parse(await sbf.async("string")); }
    else json = JSON.parse(await f.text());
    if (!Array.isArray(json.shots)) throw new Error("File không phải storyboard StickStory.");
    await resetMedia();
    P.title = json.title || ""; P.shots = json.shots.map((x, i) => ({ id: i + 1, narration: String(x.narration || ""), type: x.type || "scene",
      image_prompt: String(x.image_prompt || ""), host_in_shot: !!x.host_in_shot, pose: POSES.includes(x.pose) ? x.pose : "neutral",
      label: String(x.label || ""), motion: MOTIONS.includes(x.motion) ? x.motion : "push_in", paragraph_end: !!x.paragraph_end }));
    P.text = P.shots.map(x => x.narration).join(" "); $("text").value = P.text;
    save(); renderCards(); status(`Đã nhập ${P.shots.length} cảnh.`, 0);
  } catch (err) { fail(err); }
  e.target.value = "";
};

// ------------------------------------------------------------------ storyboard cards
function renderCards() {
  const box = $("cards");
  $("sbTitle").textContent = P.title ? "Storyboard: " + P.title : "Storyboard";
  if (!P.shots.length) { box.innerHTML = '<div class="empty">Chưa có cảnh. Nhập kịch bản rồi bấm “Claude chia cảnh”, hoặc nhập storyboard từ bản web StickStory.</div>'; $("sbInfo").textContent = ""; return; }
  const tl = timeline(P.shots), total = tl.at(-1).start + tl.at(-1).dur;
  const nImg = P.shots.filter(s => s.hasImage).length, nVoice = P.shots.filter(s => s.voiceSec).length;
  $("sbInfo").textContent = `${P.shots.length} cảnh · ${Math.floor(total / 60)} phút ${Math.round(total % 60)} giây · hình ${nImg}/${P.shots.length} · giọng ${nVoice}/${P.shots.length}`;
  box.innerHTML = P.shots.map((s, i) => `<div class="card" id="card${i}">
    <div class="thumb" data-i="${i}">${s.hasImage ? "" : "Chưa có hình"}</div>
    <div class="b">
      <span class="tag">#${s.id} · ${esc(s.type)}${s.host_in_shot ? " · " + esc(s.pose) : ""} · ${tl[i].dur.toFixed(1)} s · ${s.voiceSec ? '<span class="ok">có giọng</span>' : "chưa giọng"}${s.paragraph_end ? " · nghỉ dài" : ""}</span>
      <textarea data-i="${i}" data-f="narration" aria-label="Lời cảnh ${s.id}">${esc(s.narration)}</textarea>
      <textarea data-i="${i}" data-f="image_prompt" aria-label="Mô tả hình cảnh ${s.id}" style="min-height:44px">${esc(s.image_prompt)}</textarea>
      <div class="meta"><input type="text" data-i="${i}" data-f="label" value="${esc(s.label)}" placeholder="Nhãn chữ">
        <select data-i="${i}" data-f="motion">${MOTIONS.map(m => `<option${m === s.motion ? " selected" : ""}>${m}</option>`).join("")}</select></div>
      <div class="acts"><button data-act="img" data-i="${i}">Tạo lại hình</button><button data-act="voice" data-i="${i}">Đọc lại</button>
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
$("cards").addEventListener("input", e => { const { i, f } = e.target.dataset; if (i == null || !f) return;
  P.shots[i][f] = e.target.value; if (f === "narration") P.shots[i].voiceSec = 0; save(); });
$("cards").addEventListener("change", async e => {
  const t = e.target; if (t.dataset.act !== "own") return; const f = t.files[0]; if (!f) return;
  const s = P.shots[+t.dataset.i]; await putBlob("img:" + s.id, f); s.hasImage = true; bitmaps.delete(s.id); save(); showThumb(+t.dataset.i); });
$("cards").addEventListener("click", async e => {
  const th = e.target.closest(".thumb"); if (th) return preview(+th.dataset.i);
  const b = e.target.closest("button[data-act]"); if (!b || working) return;
  const i = +b.dataset.i; lock(true); stopFlag = false;
  try { if (b.dataset.act === "img") await makeImages([i], true); else await makeVoices([i], true); } catch (err) { fail(err); }
  lock(false); renderCards();
});

async function bitmap(s) {
  if (bitmaps.has(s.id)) return bitmaps.get(s.id);
  const b = await getBlob("img:" + s.id); if (!b) return null;
  const bmp = await createImageBitmap(b); bitmaps.set(s.id, bmp); return bmp;
}
async function preview(i) {
  const c = $("view"), s = P.shots[i]; $("player").hidden = true; c.hidden = false;
  drawFrame(c.getContext("2d"), c.width, c.height, await bitmap(s), s, 0.8, 3, { subtitles: $("subs").checked });
  document.querySelectorAll(".card.on").forEach(n => n.classList.remove("on")); $("card" + i)?.classList.add("on");
}

// ------------------------------------------------------------------ steps
async function makeVoices(idx, force) {
  const s = await settings();
  for (const [n, i] of idx.entries()) {
    if (stopFlag) throw new Error("Đã dừng.");
    const shot = P.shots[i];
    if (!force && shot.voiceSec && await getBlob("voice:" + shot.id)) continue;
    status(`Đọc giọng cảnh ${shot.id} (${n + 1}/${idx.length})…`, n / idx.length);
    let blob, tries = 0;
    for (;;) { try { blob = await speak(s, shot.narration); break; } catch (e) { if (++tries >= 3) throw e; await sleep(2000 * tries); } }
    await putBlob("voice:" + shot.id, blob);
    const buf = await audioCtx.decodeAudioData(await blob.arrayBuffer());
    shot.trim = trimBounds(buf); shot.voiceSec = +(shot.trim.end - shot.trim.start).toFixed(3); save();
  }
}

async function makeImages(idx, force) {
  const s = await settings();
  if (s.imageProvider !== "gemini") { const ok = await findFlowTab(); if (!ok) throw new Error("Chưa mở Google Flow (bước 3)."); }
  if (P.shots.some(x => x.host_in_shot) && !P.host.ref) status("Chưa có ảnh nhân vật: cảnh có nhân vật sẽ không được gửi kèm ảnh mẫu.");
  for (const [n, i] of idx.entries()) {
    if (stopFlag) throw new Error("Đã dừng.");
    const shot = P.shots[i];
    if (!force && shot.hasImage) continue;
    status(`Tạo hình cảnh ${shot.id} (${n + 1}/${idx.length}) trên ${s.imageProvider === "gemini" ? "Gemini" : "Google Flow"}…`, n / idx.length);
    let blob, tries = 0;
    for (;;) { try { blob = await generateImage(s, shot, host()); break; } catch (e) { if (++tries >= 2 || stopFlag) throw new Error(`Cảnh ${shot.id}: ${e.message}`); await sleep(5000); } }
    await putBlob("img:" + shot.id, blob); shot.hasImage = true; bitmaps.delete(shot.id); save(); showThumb(i); preview(i);
    if (s.imageProvider !== "gemini" && s.flowDelay) await sleep(s.flowDelay * 1000);
  }
}

let musicBuf = null;
$("music").onchange = async e => { const f = e.target.files[0]; musicBuf = f ? await audioCtx.decodeAudioData(await f.arrayBuffer()) : null; };

async function render() {
  const missing = P.shots.filter(s => !s.hasImage).map(s => s.id);
  if (missing.length) status(`Lưu ý: cảnh ${missing.slice(0, 8).join(", ")}${missing.length > 8 ? "…" : ""} chưa có hình.`);
  const voices = {};
  for (const s of P.shots) { const b = s.voiceSec && await getBlob("voice:" + s.id);
    if (b) voices[s.id] = { buffer: await audioCtx.decodeAudioData(await b.arrayBuffer()), trim: s.trim }; }
  const tl = timeline(P.shots);
  status("Đang trộn âm thanh…", 0);
  const audio = Object.keys(voices).length || musicBuf ? await mixAudio(P.shots, tl, voices, musicBuf) : null;
  const images = {}; for (const s of P.shots) images[s.id] = await bitmap(s);
  const [W, H] = $("res").value.split("x").map(Number);
  const { blob, audioCodec } = await exportMp4({ shots: P.shots, images, audio, W, H, subtitles: $("subs").checked,
    onProgress: p => { status(`Đang dựng video… ${Math.round(p * 100)}%`, p); if (stopFlag) throw new Error("Đã dừng."); } });
  lastVideo = blob;
  const url = URL.createObjectURL(blob); $("player").src = url; $("player").hidden = false; $("view").hidden = true;
  $("outRow").hidden = false;
  status(`Xong! Video ${(tl.at(-1).start + tl.at(-1).dur).toFixed(0)} giây, ${(blob.size / 1048576).toFixed(1)} MB${audio && !audioCodec ? " (máy này không mã hoá được âm thanh: video chưa có tiếng)" : audioCodec === "opus" ? " (âm thanh Opus)" : ""}.`, 1);
  await download(blob, fileBase() + ".mp4");
}

const all = () => P.shots.map((_, i) => i);
async function step(fn) {
  if (working) return; if (!P.shots.length) return fail(new Error("Chưa có storyboard."));
  lock(true); stopFlag = false;
  try { await fn(); } catch (e) { fail(e); }
  lock(false); renderCards();
}
$("doVoice").onclick = () => step(async () => { await makeVoices(all()); status("Đã đọc xong giọng.", 1); });
$("doImages").onclick = () => step(async () => { await makeImages(all()); status("Đã tạo xong hình.", 1); });
$("doRender").onclick = () => step(render);
$("runAll").onclick = () => step(async () => { await makeVoices(all()); renderCards(); await makeImages(all()); renderCards(); await render(); });
$("stop").onclick = () => { stopFlag = true; status("Đang dừng sau bước hiện tại…"); };

// ------------------------------------------------------------------ files out
const fileBase = () => (P.title || "stickstory").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/gi, "d").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "").toLowerCase().slice(0, 60) || "stickstory";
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
  for (const s of P.shots) { const n = String(s.id).padStart(3, "0");
    const im = await getBlob("img:" + s.id); if (im) z.file(`images/shot_${n}.png`, im);
    const v = await getBlob("voice:" + s.id); if (v) z.file(`voice/shot_${n}.mp3`, v); }
  download(await z.generateAsync({ type: "blob" }), fileBase() + "-assets.zip");
};

// ------------------------------------------------------------------ Flow tab
$("openFlow").onclick = async () => { const t = await findFlowTab();
  if (t) { await chrome.tabs.update(t.id, { active: true }); await chrome.windows.update(t.windowId, { focused: true }); }
  else await chrome.tabs.create({ url: "https://labs.google/fx/tools/flow" }); };
$("checkFlow").onclick = async () => {
  try { const r = await flowSend({ type: "flow-ping" });
    $("flowState").innerHTML = r.ready ? '<span class="ok">Đã thấy ô nhập prompt trên Flow. Sẵn sàng.</span>' : '<span class="warn">Tab Flow đang mở nhưng chưa thấy ô nhập prompt. Mở một project, hoặc bấm “Dạy vị trí”.</span>';
  } catch (e) { $("flowState").innerHTML = `<span class="warn">${esc(e.message)}</span>`; } };
$("teachFlow").onclick = async () => {
  const t = await findFlowTab(); if (!t) { $("flowState").innerHTML = '<span class="warn">Chưa mở Google Flow.</span>'; return; }
  await chrome.tabs.update(t.id, { active: true }); await chrome.windows.update(t.windowId, { focused: true });
  try { await flowSend({ type: "flow-calibrate" }); $("flowState").innerHTML = '<span class="ok">Đã nhớ vị trí ô prompt và nút Tạo.</span>'; }
  catch (e) { $("flowState").innerHTML = `<span class="warn">${esc(e.message)}</span>`; } };

// ------------------------------------------------------------------ start
(async () => {
  await load();
  $("text").value = P.text; $("minutes").value = P.minutes; setMode(P.mode); showHost(); renderCards();
  const s = await settings();
  if (!s.anthropicKey && !s.elevenKey) { await fillSettings(); $("settings").showModal(); }
  if (P.shots.length) preview(0);
})();
