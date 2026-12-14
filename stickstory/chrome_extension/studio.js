import { MOTIONS, timeline, drawFrame, mixVoiceFile, exportMp4, srt, clipTime, clipReader } from "./render.js";
import { POSES, putBlob, getBlob, clearBlobs, settings, planStoryboard, transcribeWords, generateImage, generateClip, flowSend, findFlowTab, ensureFlowAccess } from "./providers.js";
import { analyse, alignByPauses, alignByWords, splitSentences } from "./align.js";
import { decodeAudioFile, compactVoice } from "./audio.js";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mmss = t => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0")}`;

// ------------------------------------------------------------------ project state
let P = { text: "", title: "", shots: [], voiceName: "", voiceDur: 0, speech: [], musicName: "", cast: [], mainId: "" };
let stopFlag = false, working = false, lastVideo = null, voiceBuf = null, musicBuf = null, voiceURL = null;
const bitmaps = new Map(), posters = new Map(), clipURLs = new Map();
let S = {};                                         // settings, kept in step with the dialog
const videoMode = () => S.sceneMode !== "image";
/** this shot becomes a Flow video clip (otherwise a still picture with a camera move) */
const useClip = sh => videoMode() && sh.video !== false;
const hasVoice = () => !!P.voiceName;
const aligned = () => P.shots.length > 0 && P.shots.every(s => s.end > s.start);

async function load() {
  const r = await chrome.storage.local.get("project"); if (r.project) P = Object.assign(P, r.project);
  // older projects had a single "host"
  if ((!P.cast || !P.cast.length) && P.host && (P.host.name || P.host.ref)) { P.cast = [{ id: "c1", name: P.host.name, desc: P.host.desc, ref: P.host.ref }]; P.mainId = "c1"; }
  delete P.host; P.cast ||= [];
  if (!P.cast.length) { P.cast = [{ id: "c1", name: "", desc: "", ref: "" }]; P.mainId = "c1"; }
  if (!P.cast.some(c => c.id === P.mainId)) P.mainId = P.cast[0].id;
  for (const sh of P.shots) if (!Array.isArray(sh.cast)) sh.cast = sh.host_in_shot ? [P.mainId] : [];
}
let saveT; const save = () => { clearTimeout(saveT); saveT = setTimeout(flush, 300); };
function flush() { clearTimeout(saveT); saveT = null; return chrome.storage.local.set({ project: P }); }
addEventListener("pagehide", () => saveT && flush());
document.addEventListener("visibilitychange", () => document.hidden && saveT && flush());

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
  S = s; modeUI(); renderCards();
};

// ------------------------------------------------------------------ voice file
async function voiceFile() {
  const b = await getBlob("voicefile");
  return b && !b.name ? new File([b], P.voiceName || "voice", { type: b.type }) : b;
}
let voiceP = null;
async function loadVoice() {
  if (voiceBuf) return voiceBuf;
  voiceP ||= (async () => {
    const f = await voiceFile(); if (!f) return null;
    showVoiceChip(true); $("voiceInfo").textContent = `${f.name} · đang đọc…`;
    const buf = await decodeAudioFile(f, { onStatus: m => status(m) });
    if (voiceURL) URL.revokeObjectURL(voiceURL);
    voiceURL = URL.createObjectURL(f);
    const pl = $("voicePlayer");
    // a format the player cannot play (amr, wma…): play a small converted copy instead
    pl.onerror = async () => { pl.onerror = null; try { const c = await compactVoice(buf); URL.revokeObjectURL(voiceURL); voiceURL = URL.createObjectURL(c); pl.src = voiceURL; } catch {} };
    pl.src = voiceURL; pl.hidden = false;
    $("voiceInfo").textContent = `${f.name} · ${mmss(buf.duration)}`; $("voiceInfo").title = f.name;
    voiceBuf = buf; return buf;
  })();
  try { return await voiceP; } finally { voiceP = null; }
}
$("voiceFile").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  e.target.value = "";
  try {
    status(`Đang đọc “${f.name}”…`, 0);
    await putBlob("voicefile", f); voiceBuf = null; P.voiceName = f.name; P.words = null;
    const b = await loadVoice(); P.voiceDur = b.duration; save();
    if (P.shots.length) await align(); else status(`Đã đọc file giọng (${mmss(b.duration)}). Dán kịch bản rồi bấm “${runLabel()}”.`, 1);
  } catch (err) { $("voiceInfo").textContent = f.name + " · không đọc được"; fail(err); }
};

function showVoiceChip(on) { $("voiceChip").hidden = !on; $("voiceAdd").hidden = on; if (!on) $("voicePlayer").hidden = true; }
$("voiceDel").onclick = async () => {
  if (working) return;
  $("voicePlayer").pause(); $("voicePlayer").removeAttribute("src"); $("voicePlayer").load();
  if (voiceURL) URL.revokeObjectURL(voiceURL); voiceURL = null;
  await clearBlobs("voicefile"); voiceBuf = null;
  P.voiceName = ""; P.voiceDur = 0; P.words = null; P.speech = [];
  for (const sh of P.shots) { delete sh.start; delete sh.end; }    // the timing belonged to that voice
  await flush(); showVoiceChip(false); renderCards();
  status("Đã xoá file giọng. Video sẽ làm không cần giọng: mỗi cảnh dài bằng clip của nó (hoặc theo độ dài lời). Thêm file giọng để khớp lại.", 0);
};

async function align() {
  const buf = await loadVoice(); if (!buf) throw new Error("Chưa chọn file giọng đọc.");
  const s = await settings(); const a = analyse(buf);
  let ranges;
  if (s.sttProvider && s.sttProvider !== "none") {
    if (!P.words) { status("Đang nén giọng để gửi nhận diện…", .3); const small = await compactVoice(buf);
      status(`Đang nhận diện từng chữ (${(small.size / 1048576).toFixed(1)} MB)…`, .5); P.words = await transcribeWords(s, small); }
    ranges = alignByWords(P.shots, P.words, buf.duration);
  } else ranges = alignByPauses(P.shots, a);
  P.shots.forEach((sh, i) => { sh.start = ranges[i].start; sh.end = ranges[i].end; });
  // speech parts, used to duck the music under the voice
  const sp = []; let t = a.speechStart; for (const p of a.pauses) { sp.push({ start: t, end: p.start }); t = p.end; } sp.push({ start: t, end: a.speechEnd });
  P.speech = sp; P.voiceDur = buf.duration; save(); renderCards();
  status(`Đã canh ${P.shots.length} cảnh theo giọng (${mmss(buf.duration)}). Bấm “Xem thử” để kiểm tra.`, 1);
}

// ------------------------------------------------------------------ characters (cast)
const castById = id => P.cast.find(c => c.id === id);
const castLabel = c => c.name || "Nhân vật " + (P.cast.indexOf(c) + 1);
/** characters for prompts: [{id,name,desc,ref,main}] */
const castFor = ids => (ids || []).map(castById).filter(Boolean).map(c => ({ id: c.id, name: castLabel(c), desc: c.desc || "", ref: c.ref || "", main: c.id === P.mainId }));
const allCast = () => castFor(P.cast.map(c => c.id));

function renderCast() {
  $("cast").innerHTML = P.cast.map(c => `<div class="char${c.id === P.mainId ? " main" : ""}" data-id="${c.id}">
    <label class="cthumb" title="Đổi ảnh ${esc(castLabel(c))}"><img src="${c.ref || "icons/icon128.png"}" alt="Ảnh ${esc(castLabel(c))}"><input type="file" accept="image/*" data-c="img" hidden></label>
    <div class="cfields"><input type="text" class="cname" data-c="name" value="${esc(c.name)}" placeholder="Tên (vd: Minh)" aria-label="Tên nhân vật">
      <input type="text" data-c="desc" value="${esc(c.desc)}" placeholder="Ngoại hình (tiếng Anh): stick figure, short red hair…" aria-label="Mô tả ngoại hình"></div>
    <div class="cacts"><button class="star" data-c="main" aria-pressed="${c.id === P.mainId}" title="Nhân vật chính">★</button>
      <button class="mini x" data-c="del" title="Xoá nhân vật" aria-label="Xoá ${esc(castLabel(c))}">✕</button></div></div>`).join("");
  $("castInfo").textContent = `${P.cast.length} nhân vật`;
}
async function imageToDataUrl(f) {
  const bmp = await createImageBitmap(f), k = Math.min(1, 1024 / Math.max(bmp.width, bmp.height));
  const c = new OffscreenCanvas(Math.round(bmp.width * k), Math.round(bmp.height * k)); c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  const blob = await c.convertToBlob({ type: "image/png" });
  return new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
}
$("cast").addEventListener("input", e => {
  const row = e.target.closest(".char"), k = e.target.dataset.c; if (!row || !["name", "desc"].includes(k)) return;
  castById(row.dataset.id)[k] = e.target.value; save();
});
$("cast").addEventListener("change", async e => {
  if (e.target.dataset.c === "name") renderCards();
  if (e.target.dataset.c !== "img") return;
  const f = e.target.files[0]; if (!f) return;
  try { castById(e.target.closest(".char").dataset.id).ref = await imageToDataUrl(f); save(); renderCast(); renderCards(); }
  catch (err) { fail(new Error("Không đọc được ảnh này: " + err.message)); }
});
$("cast").addEventListener("click", e => {
  const b = e.target.closest("button[data-c]"); if (!b) return;
  const id = b.closest(".char").dataset.id;
  if (b.dataset.c === "main") P.mainId = id;
  if (b.dataset.c === "del") {
    const c = castById(id);
    if ((c.name || c.ref) && !confirm(`Xoá nhân vật “${castLabel(c)}”?`)) return;
    P.cast = P.cast.filter(x => x.id !== id);
    for (const sh of P.shots) sh.cast = (sh.cast || []).filter(x => x !== id);
    if (!P.cast.length) P.cast = [{ id: "c" + Date.now(), name: "", desc: "", ref: "" }];
    if (!castById(P.mainId)) P.mainId = P.cast[0].id;
  }
  save(); renderCast(); renderCards();
});
$("addChar").onclick = () => {
  const id = "c" + Date.now().toString(36);
  P.cast.push({ id, name: "", desc: "", ref: "" }); save(); renderCast();
  $("cast").querySelector(`.char[data-id="${id}"] .cname`)?.focus();
};
/** Characters whose name is said in a sentence (used without Claude). */
function castInText(text) {
  const t = " " + text.toLowerCase().normalize("NFC") + " ";
  return P.cast.filter(c => c.name && new RegExp(`(^|[^\\p{L}])${c.name.toLowerCase().normalize("NFC").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}($|[^\\p{L}])`, "u").test(t)).map(c => c.id);
}

// ------------------------------------------------------------------ storyboard
$("text").oninput = () => { P.text = $("text").value; save(); };
async function resetImages() { for (const sh of P.shots) { sh.hasImage = false; sh.hasClip = false; } bitmaps.clear(); posters.clear(); dropClipURLs(); lastVideo = null; $("outRow").hidden = true;
  await clearBlobs("img:"); await clearBlobs("clip:"); }

async function planCore() {
  const text = $("text").value.trim(); if (!text) throw new Error("Hãy dán kịch bản.");
  const s = await settings();
  let shots, title = "";
  if (s.anthropicKey) {
    const sb = await planStoryboard(s, { script: text, cast: allCast(), onPart: (k, n) => status(`Claude đang chia cảnh (phần ${k + 1}/${n})…`, .1 + .6 * k / n) });
    shots = sb.shots; title = sb.title;
    for (const sh of shots) {      // names → ids
      sh.cast = (sh.characters || []).map(n => P.cast.find(c => castLabel(c).toLowerCase() === String(n).toLowerCase())?.id).filter(Boolean);
      if (sh.type === "narrator" && !sh.cast.length && P.mainId) sh.cast = [P.mainId];
      delete sh.characters; sh.host_in_shot = sh.cast.length > 0;
    }
  } else {
    shots = splitSentences(text);
    for (const sh of shots) { sh.cast = castInText(sh.narration); sh.host_in_shot = sh.cast.length > 0; }
    status("Chưa có Anthropic key: chia mỗi câu một cảnh; nhân vật được gắn theo tên trong câu.");
  }
  await resetImages();
  P.title = title; P.shots = shots; P.text = text;
  if (await voiceFile()) await align();
  else { save(); renderCards(); status(`Đã chia ${shots.length} cảnh. Không có file giọng: mỗi cảnh dài bằng clip của nó${videoMode() ? "" : " (hoặc theo độ dài lời)"}.`, 1); }
}
$("plan").onclick = async () => {
  if (working) return;
  lock(true); stopFlag = false;
  try { await planCore(); } catch (e) { fail(e); }
  lock(false);
};
$("realign").onclick = async () => { if (working || !P.shots.length) return;
  if (!hasVoice()) return fail(new Error("Chưa có file giọng để canh. Không có giọng thì video vẫn làm được: mỗi cảnh dài bằng clip của nó."));
  lock(true); try { P.words = null; await align(); } catch (e) { fail(e); } lock(false); };

$("importSb").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  try {
    let json;
    if (f.name.endsWith(".zip")) { const z = await JSZip.loadAsync(f); const sbf = z.file("storyboard.json"); if (!sbf) throw new Error("Trong .zip không có storyboard.json"); json = JSON.parse(await sbf.async("string")); }
    else json = JSON.parse(await f.text());
    if (!Array.isArray(json.shots)) throw new Error("File không phải storyboard Seven Video AI (hoặc StickStory).");
    await resetImages();
    P.title = json.title || ""; P.shots = json.shots.map((x, i) => ({ id: i + 1, narration: String(x.narration || ""), type: x.type || "scene",
      image_prompt: String(x.image_prompt || x.narration || ""), video_prompt: String(x.video_prompt || ""), video: x.video !== false, host_in_shot: !!x.host_in_shot,
      cast: Array.isArray(x.cast) ? x.cast.filter(id => castById(id)) : (x.host_in_shot ? [P.mainId] : castInText(String(x.narration || ""))), pose: POSES.includes(x.pose) ? x.pose : "neutral",
      label: String(x.label || ""), motion: MOTIONS.includes(x.motion) ? x.motion : "push_in", paragraph_end: !!x.paragraph_end }));
    P.text = P.shots.map(x => x.narration).join(" "); $("text").value = P.text; save();
    if (await voiceFile()) await align(); else { renderCards(); status(`Đã nhập ${P.shots.length} cảnh. Thêm file giọng để khớp, hoặc làm luôn không cần giọng.`); }
  } catch (err) { fail(err); }
  e.target.value = "";
};

const credits = () => P.shots.filter(sh => useClip(sh) && !sh.hasClip).length * (+S.clipCredits || 10);
function renderCards() {
  const box = $("cards");
  $("sbTitle").textContent = P.title ? "Storyboard: " + P.title : "Storyboard";
  if (!P.shots.length) { box.innerHTML = '<div class="empty">Chưa có cảnh. Dán kịch bản (thêm file giọng nếu muốn khớp giọng) rồi bấm “Chia cảnh”.</div>'; $("sbInfo").textContent = ""; return; }
  const al = aligned(), nClip = P.shots.filter(sh => useClip(sh)).length;
  const done = P.shots.filter(sh => useClip(sh) ? sh.hasClip : sh.hasImage).length;
  const total = al ? P.shots.at(-1).end : timeline(timedShots()).reduce((t, x) => t + x.dur, 0);
  $("sbInfo").textContent = `${P.shots.length} cảnh · ${al ? mmss(total) + " theo giọng" : "~" + mmss(total) + (hasVoice() ? " · chưa canh giọng" : " · không giọng")} · xong ${done}/${P.shots.length}`
    + (nClip ? ` · ${nClip} clip${credits() ? `, cần ~${credits()} credit` : ""}` : "");
  box.innerHTML = P.shots.map((s, i) => { const clip = useClip(s); return `<div class="card${clip ? " isclip" : ""}" id="card${i}">
    <div class="thumb" data-i="${i}">${(clip ? s.hasClip : s.hasImage) ? "" : clip ? "Chưa có clip" : "Chưa có hình"}${clip && s.hasClip ? `<span class="dur">${(s.clipDur || 0).toFixed(1)}s</span>` : ""}</div>
    <div class="b">
      <span class="tag">#${s.id} · ${esc(s.type)}${clip ? " · 🎬 clip" : " · 🖼 hình"}${(s.cast || []).length && !clip ? " · " + esc(s.pose) : ""}${s.paragraph_end ? " · hết ý" : ""}</span>
      ${al ? `<div class="meta"><label class="tag">Bắt đầu (giây)<input type="number" step="0.1" min="0" data-i="${i}" data-f="start" value="${s.start.toFixed(2)}"${i === 0 ? " disabled" : ""}></label>
        <span class="tag" style="align-self:end">${mmss(s.start)} → ${mmss(s.end)} (${(s.end - s.start).toFixed(1)} s)</span></div>` : ""}
      <textarea data-i="${i}" data-f="narration" aria-label="Lời cảnh ${s.id}">${esc(s.narration)}</textarea>
      <textarea data-i="${i}" data-f="image_prompt" aria-label="Mô tả cảnh ${s.id}" placeholder="Mô tả cảnh (tiếng Anh)" style="min-height:44px">${esc(s.image_prompt)}</textarea>
      ${clip ? `<textarea data-i="${i}" data-f="video_prompt" aria-label="Chuyển động cảnh ${s.id}" placeholder="Chuyển động trong clip (tiếng Anh): ai làm gì, máy quay…" style="min-height:40px">${esc(s.video_prompt || "")}</textarea>` : ""}
      <div class="meta"><input type="text" data-i="${i}" data-f="label" value="${esc(s.label)}" placeholder="Nhãn chữ">
        <select data-i="${i}" data-f="motion" title="${clip ? "Chuyển động máy quay trong clip" : "Hiệu ứng trên hình"}">${MOTIONS.map(m => `<option${m === s.motion ? " selected" : ""}>${m}</option>`).join("")}</select></div>
      <div class="pills" role="group" aria-label="Cảnh ${s.id}">${videoMode() ? `<button class="pill vid" data-i="${i}" data-video aria-pressed="${clip}" title="Bật: Flow làm clip video cho cảnh này. Tắt: dùng hình tĩnh có hiệu ứng (đỡ tốn credit).">🎬 Clip</button>` : ""}${P.cast.some(c => c.name || c.ref) ? P.cast.map(c => `<button class="pill" data-i="${i}" data-cast="${c.id}" aria-pressed="${(s.cast || []).includes(c.id)}">${c.ref ? `<img src="${c.ref}" alt="">` : ""}${esc(castLabel(c))}</button>`).join("") : ""}</div>
      <div class="acts">${clip ? `<button data-act="clip" data-i="${i}">Tạo lại clip</button>
        <label class="filebtn">Clip của tôi<input type="file" accept="video/*" data-act="ownclip" data-i="${i}" hidden></label>` : `<button data-act="img" data-i="${i}">Tạo lại hình</button>
        <label class="filebtn">Ảnh của tôi<input type="file" accept="image/*" data-act="own" data-i="${i}" hidden></label>`}</div>
    </div></div>`; }).join("");
  P.shots.forEach((s, i) => (useClip(s) ? s.hasClip : s.hasImage) && showThumb(i));
}
function dropClipURLs() { for (const u of clipURLs.values()) URL.revokeObjectURL(u); clipURLs.clear(); }
async function clipURL(s) {
  if (clipURLs.has(s.id)) return clipURLs.get(s.id);
  const b = await getBlob("clip:" + s.id); if (!b) return null;
  const u = URL.createObjectURL(b); clipURLs.set(s.id, u); return u;
}
async function showThumb(i) {
  const s = P.shots[i], el = document.querySelector(`.thumb[data-i="${i}"]`); if (!el) return;
  if (useClip(s)) {
    const url = await clipURL(s); if (!url) return;
    const v = document.createElement("video"); v.src = url; v.muted = true; v.loop = true; v.playsInline = true; v.preload = "metadata";
    v.addEventListener("loadedmetadata", () => { v.currentTime = Math.min(1, v.duration / 2); }, { once: true });
    el.onmouseenter = () => v.play().catch(() => {}); el.onmouseleave = () => v.pause();
    el.querySelectorAll("img,video").forEach(n => n.remove()); el.firstChild?.nodeType === 3 && el.firstChild.remove(); el.prepend(v); return;
  }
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
async function clipLength(blob) { const r = await clipReader(blob); const d = r.dur; r.close(); return d; }
async function storeClip(sh, blob) {
  const dur = await clipLength(blob);
  if (!(dur > 0)) throw new Error("File clip không đọc được.");
  await putBlob("clip:" + sh.id, blob); sh.hasClip = true; sh.clipDur = dur;
  posters.delete(sh.id); if (clipURLs.has(sh.id)) { URL.revokeObjectURL(clipURLs.get(sh.id)); clipURLs.delete(sh.id); }
  save();
}
$("cards").addEventListener("change", async e => {
  const t = e.target;
  if (t.dataset.f === "start") { renderCards(); return; }
  if (t.dataset.act !== "own" && t.dataset.act !== "ownclip") return; const f = t.files[0]; if (!f) return;
  const s = P.shots[+t.dataset.i];
  try {
    if (t.dataset.act === "ownclip") await storeClip(s, f);
    else { await putBlob("img:" + s.id, f); s.hasImage = true; bitmaps.delete(s.id); save(); }
  } catch (err) { fail(err); }
  renderCards(); still(+t.dataset.i);
});
$("cards").addEventListener("click", async e => {
  const pill = e.target.closest("button[data-cast]");
  if (pill) {
    const sh = P.shots[+pill.dataset.i], id = pill.dataset.cast; sh.cast ||= [];
    sh.cast = sh.cast.includes(id) ? sh.cast.filter(x => x !== id) : [...sh.cast, id];
    sh.host_in_shot = sh.cast.length > 0; pill.setAttribute("aria-pressed", sh.cast.includes(id)); save(); return;
  }
  const vb = e.target.closest("button[data-video]");
  if (vb) { const sh = P.shots[+vb.dataset.i]; sh.video = !useClip(sh); save(); renderCards(); return; }
  const th = e.target.closest(".thumb");
  if (th) { const s = P.shots[+th.dataset.i]; if (s.end > s.start && $("voicePlayer").src) { $("voicePlayer").currentTime = s.start; } return still(+th.dataset.i); }
  const b = e.target.closest("button[data-act]"); if (!b || working) return;
  lock(true); stopFlag = false;
  try { await makeMedia([+b.dataset.i], true); } catch (err) { fail(err); }
  lock(false); renderCards();
});

async function bitmap(s) {
  if (bitmaps.has(s.id)) return bitmaps.get(s.id);
  const b = await getBlob("img:" + s.id); if (!b) return null;
  const bmp = await createImageBitmap(b); bitmaps.set(s.id, bmp); return bmp;
}
/** a still of the clip (for the preview screen and as a fallback) */
async function poster(s) {
  if (posters.has(s.id)) return posters.get(s.id);
  const b = await getBlob("clip:" + s.id); if (!b) return null;
  try { const r = await clipReader(b); await r.seek(Math.min(1, r.dur / 2)); const bmp = await createImageBitmap(r.el); r.close(); posters.set(s.id, bmp); return bmp; }
  catch { return null; }
}
const picture = async s => (useClip(s) && s.hasClip ? await poster(s) : null) || await bitmap(s);
async function still(i) {
  const c = $("view"), s = P.shots[i]; $("player").hidden = true; c.hidden = false;
  const clip = useClip(s) && s.hasClip;
  drawFrame(c.getContext("2d"), c.width, c.height, await picture(s), clip ? { ...s, motion: "clip" } : s, 0.8, 3, { subtitles: $("subs").checked });
  document.querySelectorAll(".card.on").forEach(n => n.classList.remove("on")); $("card" + i)?.classList.add("on");
}
/** shots with the length of their clip, used when there is no voice file */
const timedShots = () => P.shots.map(s => ({ ...s, _clipDur: useClip(s) && s.hasClip ? s.clipDur || +S.clipLen || 8 : useClip(s) ? +S.clipLen || 8 : 0 }));

// ------------------------------------------------------------------ preview: the voice file (or a clock, without voice) drives the pictures and clips
let previewing = false, previewStop = null;
const pv = document.createElement("video"); pv.playsInline = true; pv.preload = "auto";
$("previewBtn").onclick = async () => {
  const a = $("voicePlayer");
  if (previewing) { previewStop?.(); return; }
  if (!P.shots.length) return fail(new Error("Chưa có storyboard."));
  const voiced = aligned() && !!a.src;
  if (hasVoice() && !voiced) return fail(new Error("Bấm “Canh lại giọng” trước khi xem thử."));
  const shots = timedShots(), tl = timeline(shots), total = tl.at(-1).start + tl.at(-1).dur;
  for (const s of P.shots) await picture(s);
  previewing = true; $("previewBtn").textContent = "❚❚ Tạm dừng xem thử";
  $("player").hidden = true; $("view").hidden = false;
  const c = $("view"), ctx = c.getContext("2d"); let cur = -1, pvId = null, t0 = performance.now();
  pv.muted = voiced;                              // no voice: hear the clips' own sound
  if (voiced) { if (a.ended || a.currentTime >= a.duration - 0.05) a.currentTime = 0; await a.play(); }
  const clock = () => voiced ? a.currentTime : (performance.now() - t0) / 1000;
  const end = () => { previewing = false; previewStop = null; pv.pause(); $("previewBtn").textContent = "Xem thử"; };
  previewStop = () => { if (voiced) a.pause(); end(); };
  const loop = async () => {
    if (!previewing) return;
    const t = clock(), i = Math.max(0, tl.findIndex(x => t >= x.start && t < x.start + x.dur)), s = P.shots[i], d = tl[i].dur, lt = t - tl[i].start;
    let img = bitmaps.get(s.id) || posters.get(s.id), shot = s;
    if (useClip(s) && s.hasClip) {
      if (pvId !== s.id) { pvId = s.id; pv.src = await clipURL(s); pv.currentTime = 0; pv.play().catch(() => {}); }
      pv.playbackRate = d <= (s.clipDur || 8) ? 1 : Math.max((s.clipDur || 8) / d, 1 / 1.6);
      const want = clipTime(lt, d, s.clipDur || 8);
      if (Math.abs(pv.currentTime - want) > 0.3) pv.currentTime = want;
      if (pv.readyState >= 2) img = pv;
      shot = { ...s, motion: "clip" };
    } else if (pvId) { pvId = null; pv.pause(); }
    drawFrame(ctx, c.width, c.height, img, shot, lt, d, { subtitles: $("subs").checked });
    if (i !== cur) { cur = i; document.querySelectorAll(".card.on").forEach(n => n.classList.remove("on")); const card = $("card" + i); card?.classList.add("on"); card?.scrollIntoView({ block: "nearest" }); }
    const over = voiced ? (a.paused || a.ended) : t >= total;
    if (over) end(); else requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
};

// ------------------------------------------------------------------ pictures
let flowSetAt = 0, flowKind = "";
/** Uses the Flow tab the user opened: connects, opens a project if Flow is on its home page, picks image/video, model + frame. */
async function prepareFlow(s, kind = "image") {
  const t = await findFlowTab();
  if (!t) throw new Error("Chưa thấy Google Flow. Mở Google Flow trong Chrome (đã đăng nhập) rồi bấm lại.");
  if (flowKind === kind && Date.now() - flowSetAt < 10 * 60000 && (await flowSend({ type: "flow-ping" }).catch(() => ({}))).ready) return;
  if (!(await ensureFlowAccess(t))) throw new Error(`Extension chưa được phép truy cập ${new URL(t.url).host}.`);
  let r = await flowSend({ type: "flow-ping" });
  if (r.signedOut) throw new Error("Google Flow đang yêu cầu đăng nhập. Đăng nhập trong tab Flow rồi bấm lại.");
  if (!r.ready) {
    status("Đang mở project trên Flow…");
    r = await flowSend({ type: "flow-newproject" });
    if (!r.ready) throw new Error("Tab Flow chưa ở trong project nào. Mở một project trong Flow rồi bấm lại.");
  }
  const ratio = s.flowRatio || "16:9";
  const opts = kind === "video"
    ? { kind: "video", sub: "ingredients", model: s.flowVideoModel || "Veo 3.1 Lite", ratio, length: +s.clipLen || 8, outputs: 1 }
    : { kind: "image", model: s.flowModel || "Nano Banana", ratio };
  status(kind === "video" ? `Đang chọn Video › Ingredients, ${opts.model}, khung ${ratio}, ${opts.length} giây, 1 kết quả trên Flow…` : `Đang chọn ${opts.model}, khung ${ratio} trên Flow…`);
  const su = await flowSend({ type: "flow-setup", ...opts });
  flowSetAt = Date.now(); flowKind = kind;
  flowNote = (su.missing || []).join(", ");
  showFlow();
}

/** Clips for the shots that are clips, pictures for the others. Returns the ids that failed. */
async function makeMedia(idx, force) {
  try {
    const clips = idx.filter(i => useClip(P.shots[i])), pics = idx.filter(i => !useClip(P.shots[i]));
    const failed = [];
    if (clips.length) failed.push(...await makeClipsInner(clips, force));
    if (pics.length) failed.push(...await makeImagesInner(pics, force));
    return failed;
  } finally { releaseFlow(); }
}
async function makeClipsInner(idx, force) {
  const s = await settings();
  if (!idx.some(i => force || !P.shots[i].hasClip)) return [];
  await prepareFlow(s, "video");
  const failed = []; let lastErr = "";
  for (const [n, i] of idx.entries()) {
    if (stopFlag) throw new Error("Đã dừng.");
    const shot = P.shots[i];
    if (!force && shot.hasClip) continue;
    status(`Flow đang làm clip cảnh ${shot.id} (${n + 1}/${idx.length}), mỗi clip thường mất 1–3 phút…${failed.length ? ` · lỗi ${failed.length} cảnh` : ""}`, n / idx.length);
    let blob = null, err = null;
    for (let tries = 0; tries < 2 && !blob && !stopFlag; tries++) {
      try { blob = await generateClip(s, shot, castFor(shot.cast)); } catch (e) { err = e; if (tries === 0 && !/credit|chính sách|policy/i.test(e.message)) await sleep(8000); else break; }
    }
    if (blob) try { await storeClip(shot, blob); } catch (e) { blob = null; err = e; }
    if (!blob) {
      if (stopFlag) throw new Error("Đã dừng.");
      failed.push(shot.id);
      if (idx.length === 1) throw new Error(`Cảnh ${shot.id}: ${err?.message || err}`);
      lastErr = err?.message || String(err);
      if (/credit/i.test(lastErr)) { status(`Dừng làm clip: ${lastErr}`, null, true); break; }
      continue;
    }
    showThumb(i); renderCards(); still(i);
    const pause = delaySec();
    if (pause && n < idx.length - 1) for (let left = pause; left > 0 && !stopFlag; left--) { status(`Nghỉ ${left} giây trước cảnh tiếp theo…`, (n + 1) / idx.length); await sleep(1000); }
  }
  if (failed.length) status(`Xong phần clip, còn ${failed.length} cảnh lỗi (${failed.slice(0, 10).join(", ")}${failed.length > 10 ? "…" : ""}). Bấm “Tạo lại clip” ở từng cảnh, hoặc “Chỉ tạo clip/hình” để thử lại các cảnh còn trống. Lỗi gần nhất: ${lastErr}`, null, true);
  return failed;
}
async function releaseFlow() {   // ends the real-input session (and Chrome's notice bar) once the batch is done
  const t = await findFlowTab().catch(() => null);
  if (t) chrome.runtime.sendMessage({ type: "ss-detach", tabId: t.id }).catch(() => {});
}
async function makeImagesInner(idx, force) {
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
      try { blob = await generateImage(s, shot, castFor(shot.cast)); } catch (e) { err = e; if (tries === 0) await sleep(5000); }
    }
    if (!blob) {
      if (stopFlag) throw new Error("Đã dừng.");
      failed.push(shot.id);
      if (idx.length === 1) throw new Error(`Cảnh ${shot.id}: ${err?.message || err}`);
      lastErr = err?.message || String(err);
      continue;
    }
    await putBlob("img:" + shot.id, blob); shot.hasImage = true; bitmaps.delete(shot.id); save(); showThumb(i); still(i);
    const pause = delaySec();
    if (s.imageProvider !== "gemini" && pause && n < idx.length - 1) {
      for (let left = pause; left > 0 && !stopFlag; left--) { status(`Nghỉ ${left} giây trước cảnh tiếp theo…`, (n + 1) / idx.length); await sleep(1000); }
    }
  }
  if (failed.length) status(`Xong phần hình, còn ${failed.length} cảnh lỗi (${failed.slice(0, 10).join(", ")}${failed.length > 10 ? "…" : ""}). Bấm “Tạo lại hình” ở từng cảnh, hoặc “Chỉ tạo hình” để thử lại tất cả cảnh còn trống. Lỗi gần nhất: ${lastErr}`, null, true);
  return failed;
}

// ------------------------------------------------------------------ video
function showMusicChip(text) { $("musicChip").hidden = !text; $("musicAdd").hidden = !!text; if (text) { $("musicInfo").textContent = text; $("musicInfo").title = text; } }
async function loadMusic() {
  const b = await getBlob("musicfile"); if (!b) { musicBuf = null; showMusicChip(""); return null; }
  const f = b.name ? b : new File([b], P.musicName || "music", { type: b.type });
  showMusicChip(`${f.name} · đang đọc…`);
  musicBuf = await decodeAudioFile(f, { mono: false, onStatus: m => status(m) });
  showMusicChip(`${f.name} · ${mmss(musicBuf.duration)}`);
  return musicBuf;
}
$("music").onchange = async e => {
  const f = e.target.files[0]; e.target.value = ""; if (!f) return;
  try { await putBlob("musicfile", f); P.musicName = f.name; save(); await loadMusic(); status(`Đã thêm nhạc nền (${mmss(musicBuf.duration)}).`); }
  catch (err) { await clearBlobs("musicfile"); musicBuf = null; P.musicName = ""; save(); showMusicChip(""); fail(err); }
};
$("musicDel").onclick = async () => { await clearBlobs("musicfile"); musicBuf = null; P.musicName = ""; save(); showMusicChip(""); status("Đã xoá nhạc nền."); };

async function clipSound(blob) {
  try { return await new OfflineAudioContext(2, 1, 48000).decodeAudioData(await blob.arrayBuffer()); } catch { return null; }   // a clip without sound
}
async function render() {
  const buf = hasVoice() ? await loadVoice() : null;
  if (buf && !aligned()) await align();
  const shots = timedShots();
  const missing = P.shots.filter(s => !(useClip(s) ? s.hasClip : s.hasImage)).map(s => s.id);
  if (missing.length) status(`Lưu ý: cảnh ${missing.slice(0, 8).join(", ")}${missing.length > 8 ? "…" : ""} chưa có ${videoMode() ? "clip/hình" : "hình"}.`);
  const tl = timeline(shots), total = tl.at(-1).start + tl.at(-1).dur + (buf ? 0 : 0.4);
  status("Đang chuẩn bị âm thanh…", 0);
  // the clips' own sound: quiet under the voice file, full when there is no voice ("auto")
  const cs = S.clipSound ?? "auto", gain = cs === "auto" ? (buf ? 0.2 : 1) : +cs;
  const clips = {}, clipAudio = [];
  for (const [i, s] of P.shots.entries()) {
    if (!(useClip(s) && s.hasClip)) continue;
    const b = await getBlob("clip:" + s.id); if (!b) continue;
    clips[s.id] = b;
    if (gain > 0) { const ab = await clipSound(b); if (ab) clipAudio.push({ buf: ab, start: tl[i].start, dur: Math.min(tl[i].dur, s.clipDur || ab.duration), gain }); }
  }
  const audio = await mixVoiceFile(buf, total, musicBuf, buf ? P.speech : [], buf ? 0.1 : 0.3, clipAudio);
  const images = {}; for (const s of P.shots) images[s.id] = await picture(s);
  const [W, H] = $("res").value.split("x").map(Number);
  const { blob, audioCodec } = await exportMp4({ shots, images, clips, audio, W, H, subtitles: $("subs").checked,
    onProgress: p => { status(`Đang dựng video… ${Math.round(p * 100)}%`, p); if (stopFlag) throw new Error("Đã dừng."); } });
  lastVideo = blob;
  $("player").src = URL.createObjectURL(blob); $("player").hidden = false; $("view").hidden = true; $("outRow").hidden = false;
  status(`Xong! Video ${mmss(total)}, ${(blob.size / 1048576).toFixed(1)} MB${!audioCodec ? " (máy này không mã hoá được âm thanh: video chưa có tiếng)" : audioCodec === "opus" ? " (âm thanh Opus)" : ""}. Đã lưu vào Downloads/SevenVideoAI.`, 1);
  await download(blob, fileBase() + ".mp4");
}

const all = () => P.shots.map((_, i) => i);
async function step(fn) {
  if (working) return; if (!P.shots.length) return fail(new Error("Chưa có storyboard."));
  lock(true); stopFlag = false;
  try { await fn(); } catch (e) { fail(e); }
  lock(false); renderCards(); watchFlow();
}
$("doImages").onclick = () => step(async () => { if (!(await makeMedia(all())).length) status(videoMode() ? "Đã làm xong clip/hình cho mọi cảnh." : "Đã tạo xong hình.", 1); });
$("doRender").onclick = () => step(render);
$("runAll").onclick = async () => {
  if (working) return;
  lock(true); stopFlag = false;
  try {
    if (!P.shots.length || P.text !== $("text").value.trim()) await planCore();   // script not split yet (or edited): do it now
    else if (hasVoice() && !aligned()) await align();
    await makeMedia(all()); renderCards(); await render();
  } catch (e) { fail(e); }
  lock(false); renderCards(); watchFlow();
};
$("stop").onclick = () => { stopFlag = true; previewStop?.(); $("voicePlayer").pause(); status("Đang dừng…"); };

// ------------------------------------------------------------------ files out
const fileBase = () => (P.title || P.voiceName.replace(/\.[^.]+$/, "") || "seven-video").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/gi, "d").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "").toLowerCase().slice(0, 60) || "seven-video";
async function download(blob, name) {
  const url = URL.createObjectURL(blob);
  await chrome.downloads.download({ url, filename: "SevenVideoAI/" + name, saveAs: false });
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
$("saveMp4").onclick = () => lastVideo && download(lastVideo, fileBase() + ".mp4");
$("saveSrt").onclick = () => download(new Blob([srt(timedShots())], { type: "text/plain" }), fileBase() + ".srt");
$("saveZip").onclick = async () => {
  const z = new JSZip();
  z.file("storyboard.json", JSON.stringify({ title: P.title, language: "vi", cast: P.cast.map(({ id, name, desc }) => ({ id, name, desc })), shots: P.shots }, null, 1));
  z.file("subtitles.srt", srt(timedShots()));
  for (const s of P.shots) { const n = String(s.id).padStart(3, "0");
    const im = await getBlob("img:" + s.id); if (im) z.file(`images/shot_${n}.png`, im);
    const cl = await getBlob("clip:" + s.id); if (cl) z.file(`clips/shot_${n}.mp4`, cl); }
  download(await z.generateAsync({ type: "blob" }), fileBase() + "-canh.zip");
};

// ------------------------------------------------------------------ Flow tab
let flowNote = "", flowOk = null;
// "connected" only when Flow can take a prompt right now (prompt box + Generate button); otherwise say why not
function showFlow(info) {
  if (info !== undefined) flowOk = info;
  const el = $("flowState"), f = flowOk;
  if (!f || !f.ready || !f.button || f.signedOut) {
    const why = !f ? "Mở Google Flow trong Chrome (đã đăng nhập)."
      : f.signedOut ? "Flow đang yêu cầu đăng nhập."
      : !f.ready ? "Flow chưa ở trong project: mở một project."
      : "Chưa thấy nút Tạo trên Flow: mở một project.";
    el.className = "flowstate off"; el.innerHTML = `○ Chưa kết nối Google Flow<br><span class="small">${why}</span>`; return;
  }
  el.className = "flowstate on";
  el.innerHTML = `● Đã kết nối Google Flow${f.title ? ` <span class="small">(${esc(f.title.replace(/^Google Flow\s*[–-]\s*/, "").slice(0, 60))})</span>` : ""}`
    + (flowNote ? `<br><span class="small warn">Chưa tự chọn được ${esc(flowNote)}: chọn tay trên Flow một lần, extension vẫn chạy với lựa chọn hiện có.</span>` : "");
}
async function watchFlow() {
  const s = await settings();
  if (s.imageProvider === "gemini" && !videoMode()) { $("flowState").className = "flowstate on"; $("flowState").textContent = "● Đang vẽ bằng Gemini API (không cần Google Flow)."; return; }
  if (working) return;              // the run itself talks to Flow
  try {
    const t = await findFlowTab();
    if (!t) return showFlow(null);
    const r = await flowSend({ type: "flow-ping" });
    showFlow(r?.ok ? { title: t.title, ready: r.ready, button: r.button, signedOut: r.signedOut } : null);
  } catch { showFlow(null); }
}
setInterval(watchFlow, 3000);
chrome.tabs.onUpdated.addListener((_, ch) => { if (ch.status === "complete" || ch.title) watchFlow(); });
chrome.tabs.onRemoved.addListener(() => watchFlow());

// ------------------------------------------------------------------ pause between two generations (user setting)
const delaySec = () => Math.max(0, Math.min(600, Math.round(+$("delayNum").value || 0)));
async function saveDelay(v) {
  v = Math.max(0, Math.min(600, Math.round(+v || 0)));
  $("delayNum").value = v; $("delayRange").value = Math.min(60, v);
  const s = await settings(); s.flowDelay = v; await chrome.storage.local.set({ settings: s });
}
$("delayRange").oninput = e => saveDelay(e.target.value);
$("delayNum").onchange = e => saveDelay(e.target.value);
settings().then(s => { const v = s.flowDelay ?? 4; $("delayNum").value = v; $("delayRange").value = Math.min(60, v); });

// ------------------------------------------------------------------ side panel / tab, zoom
let inPanel = true;
const ZOOMS = [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.25, 1.4, 1.6];
function applyZoom(z) {
  document.documentElement.style.zoom = z; $("zoomVal").textContent = Math.round(z * 100) + "%";
  localStorage.setItem(inPanel ? "zoomPanel" : "zoomTab", z);
}
const zoomBy = d => { const cur = +document.documentElement.style.zoom || 1;
  let i = ZOOMS.findIndex(z => z >= cur - 0.001); if (i < 0) i = ZOOMS.length - 1; applyZoom(ZOOMS[Math.max(0, Math.min(ZOOMS.length - 1, i + d))]); };
$("zoomIn").onclick = () => zoomBy(1);
$("zoomOut").onclick = () => zoomBy(-1);
document.addEventListener("keydown", e => { if (e.ctrlKey || e.metaKey) { if (e.key === "=" || e.key === "+") { e.preventDefault(); zoomBy(1); } if (e.key === "-") { e.preventDefault(); zoomBy(-1); } } });
$("toTab").onclick = () => chrome.tabs.create({ url: chrome.runtime.getURL("studio.html") });
$("toPanel").onclick = async () => {
  const w = await chrome.windows.getCurrent();
  await chrome.sidePanel.open({ windowId: w.id });
  const t = await findFlowTab(); if (t && t.windowId === w.id) await chrome.tabs.update(t.id, { active: true });
  const me = await chrome.tabs.getCurrent(); if (me) chrome.tabs.remove(me.id);
};

// ------------------------------------------------------------------ the two ways of working: clips or pictures, with or without voice
const runLabel = () => videoMode() ? "▶ Tạo clip + dựng video" : "▶ Tạo hình + dựng video";
function modeUI() {
  $("runAll").textContent = runLabel();
  $("doImages").textContent = videoMode() ? "Chỉ tạo clip/hình" : "Chỉ tạo hình";
  $("modeVideo").setAttribute("aria-pressed", videoMode()); $("modeImage").setAttribute("aria-pressed", !videoMode());
  $("modeHint").textContent = videoMode()
    ? `Flow làm clip ${+S.clipLen || 8} giây cho mỗi cảnh bằng ${S.flowVideoModel || "Veo 3.1 Lite"} (Ingredients to Video, kèm ảnh nhân vật). Tắt 🎬 ở cảnh nào thì cảnh đó dùng hình tĩnh.`
    : "Flow vẽ hình tĩnh cho mỗi cảnh (Nano Banana), extension thêm hiệu ứng máy quay.";
  $("realign").hidden = !hasVoice();
  $("voiceHint").textContent = hasVoice() ? "Có giọng: mỗi cảnh dài đúng đoạn giọng của nó." : "Không có giọng cũng được: mỗi cảnh dài bằng clip của nó.";
}
async function setMode(m) { const s = await settings(); s.sceneMode = m; await chrome.storage.local.set({ settings: s }); S = s; modeUI(); renderCards(); }
$("modeVideo").onclick = () => !working && setMode("video");
$("modeImage").onclick = () => !working && setMode("image");
new MutationObserver(() => modeUI()).observe($("voiceChip"), { attributes: true, attributeFilter: ["hidden"] });

// ------------------------------------------------------------------ start
(async () => {
  inPanel = !(await chrome.tabs.getCurrent());     // a tab knows its own tab; the side panel does not
  $("toTab").hidden = !inPanel; $("toPanel").hidden = inPanel;
  applyZoom(+localStorage.getItem(inPanel ? "zoomPanel" : "zoomTab") || (inPanel ? 0.9 : 1));
  await load();
  S = await settings(); modeUI();
  $("text").value = P.text; renderCast(); renderCards();
  showVoiceChip(!!(await getBlob("voicefile")));
  loadMusic().catch(() => showMusicChip(""));
  try { await loadVoice(); } catch {}
  if (P.shots.length) still(0);
  watchFlow();
  chrome.storage.local.remove("flowSelectors");   // positions taught by older versions
})();
