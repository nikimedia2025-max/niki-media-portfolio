import { MOTIONS, timeline, drawFrame, mixVoiceFile, exportMp4, srt } from "./render.js";
import { POSES, putBlob, getBlob, clearBlobs, settings, promptsForChunks, transcribeWords, sttService, generateImage, flowSend, findFlowTab, ensureFlowAccess } from "./providers.js";
import { analyse, alignByPauses, alignByWords, pace, pauseCuts, pseudoWords, parseTimed, timedText } from "./align.js";
import { decodeAudioFile, compactVoice } from "./audio.js";
import { localWords } from "./stt_local.js";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mmss = t => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0")}`;

// ------------------------------------------------------------------ project state
let P = { text: "", title: "", shots: [], voiceName: "", voiceDur: 0, speech: [], musicName: "", cast: [], mainId: "",
  mode: "", pace: 2, paceMode: "pause", paceMax: 4, textVoice: "", textManual: null, timedPace: "", planKey: "" };
let stopFlag = false, working = false, lastVideo = null, voiceBuf = null, musicBuf = null, voiceURL = null;
const bitmaps = new Map();

async function load() {
  const r = await chrome.storage.local.get("project"); if (r.project) P = Object.assign(P, r.project);
  // older projects had a single "host"
  if ((!P.cast || !P.cast.length) && P.host && (P.host.name || P.host.ref)) { P.cast = [{ id: "c1", name: P.host.name, desc: P.host.desc, ref: P.host.ref }]; P.mainId = "c1"; }
  delete P.host; P.cast ||= [];
  if (!P.cast.length) { P.cast = [{ id: "c1", name: "", desc: "", ref: "" }]; P.mainId = "c1"; }
  if (!P.cast.some(c => c.id === P.mainId)) P.mainId = P.cast[0].id;
  for (const sh of P.shots) if (!Array.isArray(sh.cast)) sh.cast = sh.host_in_shot ? [P.mainId] : [];
  if (P.textManual == null) P.textManual = P.text || "";
  P.paceMode ||= "pause"; P.paceMax ||= 4;
  if (!P.mode) P.mode = P.text && P.shots.length ? "manual" : "voice";     // default: take the words from the voice
}
let saveT; const save = () => { clearTimeout(saveT); saveT = setTimeout(flush, 300); };
function flush() { clearTimeout(saveT); saveT = null; return chrome.storage.local.set({ project: P }); }
addEventListener("pagehide", () => saveT && flush());
document.addEventListener("visibilitychange", () => document.hidden && saveT && flush());

function status(msg, p, err) { $("status").textContent = msg; $("status").className = err ? "err" : ""; if (p != null) $("prog").style.width = Math.round(p * 100) + "%"; }
const fail = e => status("Lỗi: " + (e?.message || e), null, true);
function lock(on) { working = on; for (const id of ["plan", "retrans", "runAll", "doImages", "doRender"]) $(id).disabled = on; }

// ------------------------------------------------------------------ settings
const form = $("settingsForm");
async function fillSettings() {
  const s = await settings();
  for (const el of form.elements) { if (!el.name) continue;
    if (el.type === "checkbox") el.checked = s[el.name] !== false; else if (s[el.name] != null) el.value = s[el.name];
    if (el.tagName === "SELECT" && el.selectedIndex < 0) el.selectedIndex = 0; }
}
$("openSettings").onclick = async () => { await fillSettings(); $("settings").showModal(); };
$("saveSettings").onclick = async () => {
  const s = await settings();
  for (const el of form.elements) { if (!el.name) continue; s[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value; }
  await chrome.storage.local.set({ settings: s });
  showHint(); paceInfo();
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
    await putBlob("voicefile", f); voiceBuf = null; P.voiceName = f.name; P.words = null; P.textVoice = ""; P.timedPace = "";
    const b = await loadVoice(); P.voiceDur = b.duration; save();
    if (P.mode === "voice") $("text").value = "";
    if (P.shots.length && P.planKey?.startsWith("import|")) await align();
    else status(`Đã đọc file giọng (${mmss(b.duration)}).`, 1);
  } catch (err) { $("voiceInfo").textContent = f.name + " · không đọc được"; showHint(); return fail(err); }
  if (P.mode === "voice" && sttService(await settings()) && !working) {      // take the words from the voice right away
    lock(true); try { await fillFromVoice(); } catch (err) { fail(err); } lock(false);
  } else { showHint(); paceInfo(); }
};

function showVoiceChip(on) { $("voiceChip").hidden = !on; $("voiceAdd").hidden = on; if (!on) $("voicePlayer").hidden = true; }
$("voiceDel").onclick = async () => {
  if (working) return;
  $("voicePlayer").pause(); $("voicePlayer").removeAttribute("src"); $("voicePlayer").load();
  if (voiceURL) URL.revokeObjectURL(voiceURL); voiceURL = null;
  await clearBlobs("voicefile"); voiceBuf = null;
  P.voiceName = ""; P.voiceDur = 0; P.words = null; P.speech = []; P.textVoice = ""; P.timedPace = "";
  for (const sh of P.shots) { delete sh.start; delete sh.end; }    // the timing belonged to that voice
  await flush(); showVoiceChip(false); renderCards(); showMode();
  status("Đã xoá file giọng. Thêm file giọng mới để canh lại cảnh.", 0);
};

async function align() {
  const buf = await loadVoice(); if (!buf) throw new Error("Chưa chọn file giọng đọc.");
  const s = await settings(); const a = analyse(buf);
  let ranges;
  if (sttService(s) !== "local" || P.words?.length) ranges = alignByWords(P.shots, await transcribe(), buf.duration);
  else ranges = alignByPauses(P.shots, a);
  P.shots.forEach((sh, i) => { sh.start = ranges[i].start; sh.end = ranges[i].end; });
  P.speech = speechParts(a); P.voiceDur = buf.duration; save(); renderCards();
  status(`Đã canh ${P.shots.length} cảnh theo giọng (${mmss(buf.duration)}). Bấm “Xem thử khớp giọng” để kiểm tra.`, 1);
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

// ------------------------------------------------------------------ words: from the voice or typed, cut to the editing pace
// speech parts, used to duck the music under the voice
function speechParts(a) { const sp = []; let t = a.speechStart; for (const p of a.pauses) { sp.push({ start: t, end: p.start }); t = p.end; } sp.push({ start: t, end: a.speechEnd }); return sp; }
let voiceA = null;
async function analysis() { const b = await loadVoice(); if (!b) return null; if (voiceA?.buf !== b) voiceA = { buf: b, a: analyse(b) }; return voiceA.a; }
// two kinds of pace: "pause" = cut at the voice's own breaks (the slider is the longest shot allowed),
// "fixed" = a new picture about every N seconds (still cut between words, at the nearest breath)
const byPause = () => P.paceMode === "pause";
const clampPace = v => byPause() ? Math.max(1.5, Math.min(8, Math.round((+v || 4) * 10) / 10)) : Math.max(0.5, Math.min(8, Math.round((+v || 2) * 10) / 10));
const paceVal = () => clampPace(byPause() ? P.paceMax : P.pace);
const paceKey = () => (byPause() ? "p" : "f") + paceVal();
const paceName = () => byPause() ? `theo ngắt nghỉ của giọng (tối đa ${String(paceVal()).replace(".", ",")} s/cảnh)` : `theo nhịp ${String(paceVal()).replace(".", ",")} s`;
const planKey = () => [P.mode, paceKey(), $("text").value.trim(), P.voiceName].join("|");
/** Words → shots for the current pace; the silences measured in the audio fix the exact cut points. */
async function cutWords(words, duration) {
  const pauses = (await analysis())?.pauses || [];
  return byPause() ? pauseCuts(words, duration, { maxLen: paceVal(), pauses }) : pace(words, paceVal(), duration, { pauses });
}

/** Words of the voice with their times (speech-to-text, kept with the project). */
async function transcribe(force) {
  if (P.words?.length && !force) return P.words;
  const s = await settings(), svc = sttService(s);
  const buf = await loadVoice(); if (!buf) throw new Error("Hãy thêm file giọng đọc trước.");
  let w;
  if (svc === "local") {          // free, on this computer
    status("Đang chuẩn bị nhận lời trên máy…", .05);
    w = await localWords(buf, await analysis(), { size: s.sttLocalModel || "small", lang: s.sttLang && s.sttLang !== "auto" ? s.sttLang : "", onStatus: status });
  } else {
    status("Đang nén giọng để gửi nhận lời…", .1);
    const small = await compactVoice(buf);
    status(`Đang nhận lời từ giọng (${(small.size / 1048576).toFixed(1)} MB, ${mmss(buf.duration)})…`, .3);
    w = await transcribeWords(s, small);
  }
  if (!w.length) throw new Error("Không nhận được chữ nào trong file giọng.");
  P.words = w; save(); return w;
}
/** Voice mode: fill the box with "[00:00.0 - 00:01.6] words" lines, one per shot. */
async function fillFromVoice(force) {
  const w = await transcribe(force), buf = await loadVoice();
  P.textVoice = timedText(await cutWords(w, buf.duration)); P.timedPace = paceKey();
  if (P.mode === "voice") $("text").value = P.textVoice;
  save(); showHint(); paceInfo();
  status(`Đã lấy lời từ giọng: ${parseTimed(P.textVoice).length} cảnh ${paceName()}. Sửa chữ nếu cần, rồi bấm “Tạo hình + dựng video”.`, 1);
}
/** The shots' words and times for the current mode and pace. */
async function currentChunks() {
  const buf = await loadVoice(); if (!buf) throw new Error("Hãy thêm file giọng đọc trước.");
  if (P.mode === "voice") {
    if (!$("text").value.trim() || P.timedPace !== paceKey()) await fillFromVoice();
    const c = parseTimed($("text").value);
    if (!c) throw new Error("Không đọc được các dòng “[thời gian] lời”. Bấm “↻ Nhận lời lại” để lấy lại từ giọng.");
    return c;
  }
  const text = $("text").value.trim(); if (!text) throw new Error("Hãy dán kịch bản (hoặc chọn 🎙 Lấy từ giọng).");
  return parseTimed(text) || cutWords(pseudoWords(text, await analysis()), buf.duration);
}

function showHint() {
  const el = $("textHint"); let msg = "", warn = false;
  settings().then(s => {
    if (P.mode === "voice") {
      if (!P.voiceName) msg = "Thêm file giọng: lời sẽ tự hiện ở đây, chia sẵn theo nhịp dựng.";
      else if (!$("text").value.trim()) msg = "Bấm “Chia cảnh theo nhịp” (hoặc thẳng “Tạo hình + dựng video”) để lấy lời từ giọng.";
      else msg = "Sửa chữ thoải mái, giữ phần [thời gian]. Đổi nhịp dựng sẽ chia lại từ giọng (chữ đã sửa sẽ mất).";
      if (sttService(s) === "local" && !P.words?.length) msg += " Lời được nhận ngay trên máy, miễn phí; lần đầu tải mô hình khoảng 250 MB.";
    } else msg = "Lời được rải theo chỗ ngắt nghỉ của giọng rồi cắt theo nhịp. Dán dòng [00:00 - 00:02] lời… nếu muốn tự đặt thời gian.";
    el.textContent = msg; el.className = "small hint" + (warn ? " warn" : "");
  });
}
let infoT;
function paceInfo() {
  clearTimeout(infoT);
  infoT = setTimeout(async () => {
    const T = paceVal(), el = $("paceInfo"), text = $("text").value.trim();
    $("paceLabel").textContent = byPause() ? "Nhịp dựng: theo ngắt nghỉ · cảnh dài tối đa" : "Nhịp dựng: đổi cảnh mỗi";
    let n = 0, sure = true;
    try {
      const timed = text ? parseTimed(text) : null;
      if (timed && (P.mode === "manual" || P.timedPace === paceKey())) n = timed.length;
      else if (P.mode === "voice" && P.words?.length && voiceBuf) n = (await cutWords(P.words, voiceBuf.duration)).length;
      else if (P.mode === "manual" && text && voiceBuf) n = (await cutWords(pseudoWords(text, await analysis()), voiceBuf.duration)).length;
      else if (voiceBuf) { n = Math.max(1, Math.round(voiceBuf.duration / (byPause() ? T * 0.6 : T))); sure = false; }
    } catch { n = 0; }
    if (!n) { el.textContent = "Thêm file giọng để biết số cảnh"; el.className = "paceinfo"; return; }
    el.textContent = `${sure ? "" : "≈ "}${n} cảnh · ${n} prompt tạo hình`;
    el.className = "paceinfo" + (n > 200 ? " warn" : "");
    el.title = n > 200 ? "Nhiều prompt: tốn nhiều lượt tạo hình và thời gian. Tăng số giây mỗi cảnh để giảm." : "";
  }, 150);
}
function showPace() {
  const T = paceVal();
  $("paceRange").min = $("paceNum").min = byPause() ? 1.5 : 0.5;
  $("paceRange").value = T; $("paceNum").value = T;
  for (const b of document.querySelectorAll(".pacechips button"))
    b.setAttribute("aria-pressed", b.dataset.pace === "auto" ? byPause() : !byPause() && Math.abs(+b.dataset.pace - T) < 0.01);
}
let recut = Promise.resolve();
/** mode: "pause" | "fixed" | undefined (keep); v: the slider value for that mode */
function setPace(v, mode) {
  if (mode) P.paceMode = mode;
  if (v != null) { if (byPause()) P.paceMax = clampPace(v); else P.pace = clampPace(v); }
  save(); showPace();
  // voice mode: the words are already known, so re-cut them at once
  if (P.mode === "voice" && P.words?.length && voiceBuf && P.timedPace !== paceKey()) {
    const key = paceKey();
    recut = recut.then(async () => { if (key !== paceKey()) return;
      P.textVoice = timedText(await cutWords(P.words, voiceBuf.duration)); P.timedPace = key; $("text").value = P.textVoice; save(); paceInfo(); });
  }
  paceInfo();
}
$("paceRange").oninput = e => setPace(e.target.value);
$("paceNum").onchange = e => setPace(e.target.value);
document.querySelector(".pacechips").onclick = e => { const b = e.target.closest("button[data-pace]"); if (!b) return;
  b.dataset.pace === "auto" ? setPace(null, "pause") : setPace(b.dataset.pace, "fixed"); };

function showMode() {
  for (const b of document.querySelectorAll(".seg button")) b.setAttribute("aria-checked", b.dataset.mode === P.mode);
  const v = P.mode === "voice";
  $("text").value = (v ? P.textVoice : P.textManual) || "";
  $("textLabel").textContent = v ? "Lời thoại theo nhịp (tự lấy từ giọng)" : "Kịch bản của tôi (đúng lời trong file giọng)";
  $("text").placeholder = v ? "[00:00.0 - 00:02.0] Lời thoại tự hiện ở đây sau khi thêm file giọng…" : "Dán kịch bản. Mỗi đoạn ý cách nhau một dòng trống.";
  $("retrans").hidden = !v;
  showHint(); paceInfo();
}
document.querySelector(".seg").onclick = async e => {
  const b = e.target.closest("button[data-mode]"); if (!b || working || b.dataset.mode === P.mode) return;
  P.mode = b.dataset.mode; save(); showMode();
  if (P.mode === "voice" && !P.textVoice && P.voiceName && sttService(await settings())) {
    lock(true); try { await fillFromVoice(); } catch (err) { fail(err); } lock(false);
  }
};
$("text").oninput = () => {
  if (P.mode === "voice") P.textVoice = $("text").value; else P.textManual = $("text").value;
  save(); paceInfo();
};
async function resetImages() { for (const sh of P.shots) sh.hasImage = false; bitmaps.clear(); lastVideo = null; $("outRow").hidden = true;
  const keep = await voiceFile(); await clearBlobs("img:"); if (keep) await putBlob("voicefile", keep); }

const FRAMING = ["wide shot", "medium shot", "close-up"], MOVES = ["push_in", "pan_right", "pull_out", "pan_left"];
const castName = n => P.cast.find(c => castLabel(c).toLowerCase() === String(n).toLowerCase())?.id;
/** One shot per chunk of the voice; Claude (if there is a key) writes the picture for each. */
async function buildShots() {
  const chunks = await currentChunks(), buf = await loadVoice();
  const T = chunks.length ? Math.min(buf.duration / chunks.length, 8) : 2;     // average seconds per picture
  const had = P.shots.filter(x => x.hasImage).length;
  if (had && !confirm(`Chia lại cảnh sẽ bỏ ${had} hình đã tạo. Tiếp tục?`)) throw new Error("Đã giữ storyboard cũ.");
  const shots = chunks.map((c, i) => ({ id: i + 1, narration: c.text, start: +c.start.toFixed(3), end: +c.end.toFixed(3), type: "scene",
    image_prompt: c.text ? `${c.text} (${FRAMING[i % 3]})` : "a calm establishing shot of the same scene", cast: castInText(c.text),
    pose: "neutral", label: "", motion: T < 1.8 ? MOVES[i % 4] : "push_in", paragraph_end: /[.!?…]["”’)]*$/.test(c.text) }));
  shots.at(-1).end = Math.max(shots.at(-1).end, +(buf.duration + 0.3).toFixed(3));
  const s = await settings(); let title = "";
  if (s.anthropicKey) {
    const r = await promptsForChunks(s, { chunks: shots.map(x => ({ n: x.id, start: x.start, end: x.end, text: x.narration })), cast: allCast(), pace: T,
      onPart: (k, n) => status(`Claude đang viết ${shots.length} prompt tạo hình${n > 1 ? ` (phần ${k + 1}/${n})` : ""}…`, .2 + .6 * k / n) });
    title = r.title || "";
    const byN = new Map(r.shots.map(x => [x.n, x]));
    for (const sh of shots) {
      const x = byN.get(sh.id); if (!x) continue;
      Object.assign(sh, { type: x.type, image_prompt: x.image_prompt || sh.image_prompt, pose: x.pose, label: x.label || "", motion: x.motion });
      sh.cast = (x.characters || []).map(castName).filter(Boolean);
      if (sh.type === "narrator" && !sh.cast.length && P.mainId) sh.cast = [P.mainId];
    }
  }
  for (const sh of shots) sh.host_in_shot = sh.cast.length > 0;
  await resetImages();
  P.shots = shots; P.title = title; P.speech = speechParts(await analysis()); P.voiceDur = buf.duration; P.planKey = planKey();
  save(); renderCards(); if (shots.length) still(0);
  status(`Đã chia ${shots.length} cảnh ${paceName()} = ${shots.length} prompt tạo hình${s.anthropicKey ? "" : " (chưa có Anthropic key: prompt là chính lời thoại)"}.`, 1);
}
const stale = () => !P.shots.length || (!P.planKey?.startsWith("import|") && P.planKey !== planKey())
  || (P.mode === "voice" && P.timedPace !== paceKey());
$("plan").onclick = async () => {
  if (working) return;
  lock(true); stopFlag = false;
  try { await buildShots(); } catch (e) { fail(e); }
  lock(false);
};
$("retrans").onclick = async () => {
  if (working) return; lock(true);
  try { await fillFromVoice(true); } catch (e) { fail(e); }
  lock(false);
};

$("importSb").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  try {
    let json;
    if (f.name.endsWith(".zip")) { const z = await JSZip.loadAsync(f); const sbf = z.file("storyboard.json"); if (!sbf) throw new Error("Trong .zip không có storyboard.json"); json = JSON.parse(await sbf.async("string")); }
    else json = JSON.parse(await f.text());
    if (!Array.isArray(json.shots)) throw new Error("File không phải storyboard StickStory.");
    await resetImages();
    P.title = json.title || ""; P.shots = json.shots.map((x, i) => ({ id: i + 1, narration: String(x.narration || ""), type: x.type || "scene",
      image_prompt: String(x.image_prompt || x.narration || ""), host_in_shot: !!x.host_in_shot,
      cast: Array.isArray(x.cast) ? x.cast.filter(id => castById(id)) : (x.host_in_shot ? [P.mainId] : castInText(String(x.narration || ""))), pose: POSES.includes(x.pose) ? x.pose : "neutral",
      label: String(x.label || ""), motion: MOTIONS.includes(x.motion) ? x.motion : "push_in", paragraph_end: !!x.paragraph_end }));
    P.textManual = P.shots.map(x => x.narration).join(" "); P.mode = "manual"; P.planKey = "import|" + P.voiceName; showMode(); save();
    if (await voiceFile()) await align(); else { renderCards(); status(`Đã nhập ${P.shots.length} cảnh. Chọn file giọng để canh.`); }
  } catch (err) { fail(err); }
  e.target.value = "";
};

function renderCards() {
  const box = $("cards");
  $("sbTitle").textContent = P.title ? "Storyboard: " + P.title : "Storyboard";
  if (!P.shots.length) { box.innerHTML = '<div class="empty">Chưa có cảnh. Thêm file giọng, chọn nhịp dựng rồi bấm “Chia cảnh theo nhịp” (hoặc thẳng “Tạo hình + dựng video”).</div>'; $("sbInfo").textContent = ""; return; }
  const nImg = P.shots.filter(s => s.hasImage).length, aligned = P.shots.every(s => s.end > s.start);
  $("sbInfo").textContent = `${P.shots.length} cảnh · ${aligned ? mmss(P.shots.at(-1).end) : "chưa canh giọng"} · hình ${nImg}/${P.shots.length}`;
  box.innerHTML = P.shots.map((s, i) => `<div class="card" id="card${i}">
    <div class="thumb" data-i="${i}">${s.hasImage ? "" : "Chưa có hình"}</div>
    <div class="b">
      <span class="tag">#${s.id} · ${esc(s.type)}${(s.cast || []).length ? " · " + esc(s.pose) : ""}${s.paragraph_end ? " · hết ý" : ""}</span>
      ${aligned ? `<div class="meta"><label class="tag">Bắt đầu (giây)<input type="number" step="0.1" min="0" data-i="${i}" data-f="start" value="${s.start.toFixed(2)}"${i === 0 ? " disabled" : ""}></label>
        <span class="tag" style="align-self:end">${mmss(s.start)} → ${mmss(s.end)} (${(s.end - s.start).toFixed(1)} s)</span></div>` : ""}
      <textarea data-i="${i}" data-f="narration" aria-label="Lời cảnh ${s.id}">${esc(s.narration)}</textarea>
      <textarea data-i="${i}" data-f="image_prompt" aria-label="Mô tả hình cảnh ${s.id}" style="min-height:44px">${esc(s.image_prompt)}</textarea>
      <div class="meta"><input type="text" data-i="${i}" data-f="label" value="${esc(s.label)}" placeholder="Nhãn chữ">
        <select data-i="${i}" data-f="motion">${MOTIONS.map(m => `<option${m === s.motion ? " selected" : ""}>${m}</option>`).join("")}</select></div>
      ${P.cast.some(c => c.name || c.ref) ? `<div class="pills" role="group" aria-label="Nhân vật trong cảnh ${s.id}">${P.cast.map(c => `<button class="pill" data-i="${i}" data-cast="${c.id}" aria-pressed="${(s.cast || []).includes(c.id)}">${c.ref ? `<img src="${c.ref}" alt="">` : ""}${esc(castLabel(c))}</button>`).join("")}</div>` : ""}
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
  const pill = e.target.closest("button[data-cast]");
  if (pill) {
    const sh = P.shots[+pill.dataset.i], id = pill.dataset.cast; sh.cast ||= [];
    sh.cast = sh.cast.includes(id) ? sh.cast.filter(x => x !== id) : [...sh.cast, id];
    sh.host_in_shot = sh.cast.length > 0; pill.setAttribute("aria-pressed", sh.cast.includes(id)); save(); return;
  }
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
let flowSetAt = 0;
/** Uses the Flow tab the user opened: connects, opens a project if Flow is on its home page, picks model + frame. */
async function prepareFlow(s) {
  const t = await findFlowTab();
  if (!t) throw new Error("Chưa thấy Google Flow. Mở Google Flow trong Chrome (đã đăng nhập) rồi bấm lại.");
  if (Date.now() - flowSetAt < 10 * 60000 && (await flowSend({ type: "flow-ping" }).catch(() => ({}))).ready) return;
  if (!(await ensureFlowAccess(t))) throw new Error(`Extension chưa được phép truy cập ${new URL(t.url).host}.`);
  let r = await flowSend({ type: "flow-ping" });
  if (r.signedOut) throw new Error("Google Flow đang yêu cầu đăng nhập. Đăng nhập trong tab Flow rồi bấm lại.");
  if (!r.ready) {
    status("Đang mở project trên Flow…");
    r = await flowSend({ type: "flow-newproject" });
    if (!r.ready) throw new Error("Tab Flow chưa ở trong project nào. Mở một project trong Flow rồi bấm lại.");
  }
  const model = s.flowModel || "Nano Banana", ratio = s.flowRatio || "16:9";
  status(`Đang chọn ${model}, khung ${ratio} trên Flow…`);
  const su = await flowSend({ type: "flow-setup", model, ratio });
  flowSetAt = Date.now();
  flowNote = [!su.model && model, !su.ratio && "khung " + ratio].filter(Boolean).join(" và ");
  showFlow();
}

async function makeImages(idx, force) {
  try { return await makeImagesInner(idx, force); }
  finally { releaseFlow(); }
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
  lock(false); renderCards(); watchFlow();
}
$("doImages").onclick = () => step(async () => { if (!(await makeImages(all())).length) status("Đã tạo xong hình.", 1); });
$("doRender").onclick = () => step(render);
$("runAll").onclick = async () => {
  if (working) return;
  lock(true); stopFlag = false;
  try {
    if (stale()) await buildShots();     // not cut yet, or the words / pace / voice changed: cut again now
    else if (!P.shots.every(x => x.end > x.start)) await align();
    await makeImages(all()); renderCards(); await render();
  } catch (e) { fail(e); }
  lock(false); renderCards(); watchFlow();
};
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
  z.file("storyboard.json", JSON.stringify({ title: P.title, language: "vi", cast: P.cast.map(({ id, name, desc }) => ({ id, name, desc })), shots: P.shots }, null, 1));
  z.file("subtitles.srt", srt(P.shots));
  for (const s of P.shots) { const im = await getBlob("img:" + s.id); if (im) z.file(`images/shot_${String(s.id).padStart(3, "0")}.png`, im); }
  download(await z.generateAsync({ type: "blob" }), fileBase() + "-hinh.zip");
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
      : !f.ready ? "Flow chưa ở trong project: mở một project để tạo ảnh."
      : "Chưa thấy nút Tạo trên Flow: mở một project ở chế độ tạo ảnh.";
    el.className = "flowstate off"; el.innerHTML = `○ Chưa kết nối Google Flow<br><span class="small">${why}</span>`; return;
  }
  el.className = "flowstate on";
  el.innerHTML = `● Đã kết nối Google Flow${f.title ? ` <span class="small">(${esc(f.title.replace(/^Google Flow\s*[–-]\s*/, "").slice(0, 60))})</span>` : ""}`
    + (flowNote ? `<br><span class="small warn">Chưa tự chọn được ${esc(flowNote)}; vẫn chạy với lựa chọn hiện có của Flow.</span>` : "");
}
async function watchFlow() {
  const s = await settings();
  if (s.imageProvider === "gemini") { $("flowState").className = "flowstate on"; $("flowState").textContent = "● Đang vẽ bằng Gemini API (không cần Google Flow)."; return; }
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

// ------------------------------------------------------------------ start
(async () => {
  inPanel = !(await chrome.tabs.getCurrent());     // a tab knows its own tab; the side panel does not
  $("toTab").hidden = !inPanel; $("toPanel").hidden = inPanel;
  applyZoom(+localStorage.getItem(inPanel ? "zoomPanel" : "zoomTab") || (inPanel ? 0.9 : 1));
  await load();
  renderCast(); renderCards(); showPace(); showMode();
  showVoiceChip(!!(await getBlob("voicefile")));
  loadMusic().catch(() => showMusicChip(""));
  try { await loadVoice(); } catch {}
  paceInfo();
  if (P.shots.length) still(0);
  watchFlow();
  chrome.storage.local.remove("flowSelectors");   // positions taught by older versions
})();
