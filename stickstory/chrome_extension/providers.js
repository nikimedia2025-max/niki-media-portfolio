// Connections to the AI services. Keys stay in chrome.storage.local on this computer.
import { Anthropic } from "./lib/anthropic.mjs";
import { MOTIONS } from "./render.js";

export const POSES = ["neutral", "thinking", "happy", "surprised", "explaining", "waving", "scared", "sad"];

// ------------------------------------------------------------------ storage
const DB = "stickstory", STORE = "blobs";
function db() {
  return new Promise((res, rej) => { const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE);
    r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
}
export async function putBlob(key, blob) { const d = await db(); return new Promise((res, rej) => { const t = d.transaction(STORE, "readwrite"); t.objectStore(STORE).put(blob, key); t.oncomplete = res; t.onerror = () => rej(t.error); }); }
export async function getBlob(key) { const d = await db(); return new Promise((res, rej) => { const r = d.transaction(STORE).objectStore(STORE).get(key); r.onsuccess = () => res(r.result || null); r.onerror = () => rej(r.error); }); }
export async function clearBlobs(prefix) { const d = await db(); return new Promise(res => { const t = d.transaction(STORE, "readwrite"), s = t.objectStore(STORE);
  s.openCursor().onsuccess = e => { const c = e.target.result; if (!c) return; if (!prefix || String(c.key).startsWith(prefix)) c.delete(); c.continue(); }; t.oncomplete = res; }); }
export const settings = async () => (await chrome.storage.local.get("settings")).settings || {};

// ------------------------------------------------------------------ Claude
const STORY_RULES = `Storytelling style (from a successful stickman explainer channel):
1. Hook in the first 15 seconds: a surprising comparison or paradox that sets up a big "why?" question, asked explicitly.
2. Talk to the viewer like a smart, curious, slightly funny friend. Short sentences, concrete images, everyday analogies.
3. Structure: hook -> the obvious answer and why it is wrong -> 3 to 6 clues (one idea each, often a researcher, a number or an experiment) -> a twist -> the satisfying answer -> a reflective ending that turns the question back on us.
4. Every sentence can be shown as one picture. Numbers, names and dates get an on-screen label.
5. The host cuts in on a white background to react, ask "but wait...", or joke, then we cut back to the world.`;

export const ART_STYLE = "Hand-drawn 2D cartoon explainer illustration, clean thick black outlines, flat colours with very light shading, simple shapes, slightly wobbly marker lines, no gradients, no 3D, no photorealism. Humans are stick figures with big round white heads, dot eyes, simple expressive mouths, thin black stick limbs. Simple backgrounds: soft pastel sky, puffy cartoon clouds with black outlines, rolling hills, a few props, plain beige ground. Wide 16:9 composition, lots of empty space. No captions, no watermark, no text unless quoted.";
const TYPE_HINT = { narrator: "Pure plain white background, the character alone, full body, centred, about 40% of the frame height.",
  diagram: "Plain white background, a simple hand-drawn diagram.", space: "Dark navy starry space background.", scene: "" };

async function claude(s, { onText, ...body }) {
  if (!s.anthropicKey) throw new Error("Chưa có Anthropic API key (mục Cài đặt).");
  const client = new Anthropic({ apiKey: s.anthropicKey, dangerouslyAllowBrowser: true });
  const stream = client.beta.messages.stream({
    model: s.claudeModel || "claude-opus-5-5", max_tokens: 64000, thinking: { type: "adaptive" },
    betas: ["server-side-fallback-2026-07-01"], fallbacks: "default", ...body,
    output_config: { effort: "high", ...(body.output_config || {}) },
  });
  if (onText) stream.on("text", (_d, snap) => onText(snap));
  const msg = await stream.finalMessage();
  if (msg.stop_reason === "refusal") throw new Error("Claude từ chối nội dung này. Hãy đổi cách diễn đạt chủ đề.");
  if (msg.stop_reason === "max_tokens") throw new Error("Câu trả lời bị cắt (quá dài). Chia kịch bản ngắn hơn.");
  return msg.content.filter(b => b.type === "text").map(b => b.text).join("");
}

const schemaFor = names => ({ type: "object", additionalProperties: false, required: ["title", "shots"], properties: {
  title: { type: "string" },
  shots: { type: "array", items: { type: "object", additionalProperties: false,
    required: ["narration", "type", "image_prompt", "characters", "pose", "label", "motion", "paragraph_end"],
    properties: { narration: { type: "string" }, type: { type: "string", enum: ["scene", "narrator", "diagram", "space"] },
      image_prompt: { type: "string" },
      characters: { type: "array", items: names.length ? { type: "string", enum: names } : { type: "string" } },
      pose: { type: "string", enum: POSES },
      label: { type: "string" }, motion: { type: "string", enum: MOTIONS }, paragraph_end: { type: "boolean" } } } } } });

export async function planStoryboard(s, { script, cast = [], onPart }) {
  const named = cast.filter(c => c.name), main = named.find(c => c.main) || named[0];
  const castText = named.length
    ? "The recurring characters (the image model receives each one's reference picture, so never redescribe their look; just name who is in the shot):\n"
      + named.map(c => `- ${c.name}${c.main ? " (main character, the narrator/host)" : ""}: ${c.desc || "see reference picture"}`).join("\n")
      + "\nList in 'characters' exactly who appears in each shot (none for pure scenery/diagrams). Narrator shots show the main character."
    : "There are no fixed characters; leave 'characters' empty.";
  const paras = script.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean), parts = [];
  let cur = [], n = 0;
  for (const p of paras) { const w = p.split(/\s+/).length; if (cur.length && n + w > 1200) { parts.push(cur); cur = []; n = 0; } cur.push(p); n += w; }
  if (cur.length) parts.push(cur);
  const shots = []; let title = "";
  for (let k = 0; k < parts.length; k++) {
    onPart?.(k, parts.length);
    const prev = shots.slice(-3).map(x => `- [${x.type}] ${x.image_prompt}`).join("\n");
    const raw = await claude(s, {
      system: `You are the storyboard artist and editor of a stickman explainer channel.\n${STORY_RULES}\nArt style: ${ART_STYLE}\n${castText}\nDescribe the pose/expression of the main character in the shot via 'pose' and the prompt.\n
For each shot: narration = the words spoken (one sentence or half of a long one, ~3.5 s of speech); image_prompt = English, one concrete drawable moment (subject, action, expression, setting, props, framing), no abstract words; label = short UPPERCASE Vietnamese tag (max 5 words) for a number/date/name said in this shot, else "" (about 1 shot in 6); motion: push_in default, pull_out reveals/endings, pans for landscapes/travel/time, hold for diagrams, shake for panic/impact; paragraph_end = true on the last shot of each paragraph; every 4-8 scene shots cut to ${main ? main.name : "the host"} alone on white (type narrator) reacting or asking. Open with the strongest hook image.`,
      messages: [{ role: "user", content: `${prev ? "Previous shots:\n" + prev + "\n\n" : ""}Use the narration EXACTLY as written, every word in order; only split it into shots.\n\nNARRATION:\n${parts[k].join("\n\n")}` }],
      output_config: { format: { type: "json_schema", schema: schemaFor([...new Set(named.map(c => c.name))]) } },
    });
    const data = JSON.parse(raw);
    title ||= data.title;
    shots.push(...data.shots);
  }
  shots.forEach((x, i) => { x.id = i + 1; if (x.type === "narrator" && main && !x.characters.length) x.characters = [main.name]; });
  if (shots.length) shots.at(-1).paragraph_end = true;
  return { title, shots };
}

const chunkSchema = names => ({ type: "object", additionalProperties: false, required: ["title", "shots"], properties: {
  title: { type: "string" },
  shots: { type: "array", items: { type: "object", additionalProperties: false,
    required: ["n", "type", "image_prompt", "characters", "pose", "label", "motion"],
    properties: { n: { type: "integer" }, type: { type: "string", enum: ["scene", "narrator", "diagram", "space"] }, image_prompt: { type: "string" },
      characters: { type: "array", items: names.length ? { type: "string", enum: names } : { type: "string" } },
      pose: { type: "string", enum: POSES }, label: { type: "string" }, motion: { type: "string", enum: MOTIONS } } } } } });

/**
 * The shots are already cut to the editing pace (one per chunk of the voice); Claude only writes
 * one picture per chunk. chunks: [{n, start, end, text}]. Returns {title, shots:[{n,…}]}.
 */
export async function promptsForChunks(s, { chunks, cast = [], pace = 2, onPart }) {
  const named = cast.filter(c => c.name), main = named.find(c => c.main) || named[0];
  const castText = named.length
    ? "Recurring characters (the image model gets each one's reference picture, so never redescribe their look; just name who is in the shot):\n"
      + named.map(c => `- ${c.name}${c.main ? " (main character, the narrator/host)" : ""}: ${c.desc || "see reference picture"}`).join("\n")
      + "\nList in 'characters' exactly who appears (none for pure scenery/diagrams). Narrator shots show the main character."
    : "There are no fixed characters; leave 'characters' empty.";
  const fast = pace < 1.8;
  const parts = []; for (let k = 0; k < chunks.length; k += 90) parts.push(chunks.slice(k, k + 90));
  const out = []; let title = "";
  for (let k = 0; k < parts.length; k++) {
    onPart?.(k, parts.length);
    const prev = out.slice(-3).map(x => `- #${x.n} [${x.type}] ${x.image_prompt}`).join("\n");
    const raw = await claude(s, {
      system: `You are the storyboard artist and editor of a stickman explainer channel.\n${STORY_RULES}\nArt style: ${ART_STYLE}\n${castText}\n
The voice is already cut into shots at its natural breaks (about ${pace.toFixed(1)} seconds per picture on average); each numbered line is one shot and its exact time, and the picture changes exactly when that line starts being spoken. Return exactly one item per line, with the same n, in order. Do not merge, split or skip lines.
For each shot: image_prompt = English, one concrete drawable moment that shows what is being said at that moment (subject, action, expression, setting, props, framing), no abstract words. ${fast ? "The pace is fast: consecutive shots of one sentence should feel like quick cuts of the same scene (wide, then medium, then close-up of a detail or reaction), keeping the setting consistent." : "Vary framing between neighbouring shots."}
label = short UPPERCASE tag in the language of the narration (max 5 words) for a number/date/name said in this shot, else "" (rare, about 1 shot in 8); motion: push_in default, pull_out for reveals and endings, pan_left/pan_right for landscapes/travel/time, hold for diagrams, shake for panic/impact; every so often cut to ${main ? main.name : "the host"} alone on white (type narrator) reacting or asking a question when the line is a reaction or a question.`,
      messages: [{ role: "user", content: `${prev ? "Previous shots:\n" + prev + "\n\n" : ""}SHOTS:\n${parts[k].map(c => `${c.n}. [${c.start.toFixed(1)}–${c.end.toFixed(1)} s] ${c.text || "(silence)"}`).join("\n")}` }],
      output_config: { format: { type: "json_schema", schema: chunkSchema([...new Set(named.map(c => c.name))]) } },
    });
    const data = JSON.parse(raw);
    title ||= data.title; out.push(...data.shots);
  }
  return { title, shots: out };
}

// ------------------------------------------------------------------ optional: word timings of the creator's voice
/** Returns [{text,start,end}] for every spoken word, or throws. */
/** Which speech-to-text runs: the chosen online service if it has a key, else Whisper on this computer (free, no key). */
export function sttService(s) {
  const p = s.sttProvider || (s.elevenKey ? "elevenlabs" : s.openaiKey ? "openai" : "local");
  if (p === "openai" && s.openaiKey) return "openai";
  if (p === "elevenlabs" && s.elevenKey) return "elevenlabs";
  if (p !== "local") { if (s.elevenKey) return "elevenlabs"; if (s.openaiKey) return "openai"; }
  return "local";
}
// Whisper's word list has no punctuation; put back the marks that follow each word in the full text
function punctuate(words, full) {
  const low = String(full || "").toLowerCase(); let pos = 0;
  return words.map(w => {
    const t = String(w.text).trim(), k = t ? low.indexOf(t.toLowerCase(), pos) : -1;
    if (k < 0) return { ...w, text: t };
    pos = k + t.length; const tail = (full.slice(pos).match(/^[^\p{L}\p{N}\s]*/u) || [""])[0]; pos += tail.length;
    return { ...w, text: full.slice(k, k + t.length) + tail };
  });
}
export async function transcribeWords(s, file) {
  const svc = sttService(s), lang = s.sttLang && s.sttLang !== "auto" ? s.sttLang : "";
  if (svc === "local") throw new Error("internal: local speech-to-text runs in the page");
  if (svc === "openai") {
    const fd = new FormData(); fd.append("file", file, file.name || "voice.mp3"); fd.append("model", "whisper-1");
    fd.append("response_format", "verbose_json"); fd.append("timestamp_granularities[]", "word"); if (lang) fd.append("language", lang);
    const r = await fetch("https://api.openai.com/v1/audio/transcriptions", { method: "POST", headers: { Authorization: `Bearer ${s.openaiKey}` }, body: fd });
    if (!r.ok) throw new Error(`OpenAI ${r.status}: ${(await r.text()).slice(0, 200)}`);
    const j = await r.json();
    return punctuate((j.words || []).map(w => ({ text: w.word, start: w.start, end: w.end })), j.text);
  }
  const fd = new FormData(); fd.append("file", file, file.name || "voice.mp3"); fd.append("model_id", "scribe_v1"); if (lang) fd.append("language_code", lang);
  const r = await fetch("https://api.elevenlabs.io/v1/speech-to-text", { method: "POST", headers: { "xi-api-key": s.elevenKey }, body: fd });
  if (!r.ok) throw new Error(`ElevenLabs ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return ((await r.json()).words || []).filter(w => (w.type || "word") === "word").map(w => ({ text: String(w.text).trim(), start: w.start, end: w.end }));
}

// ------------------------------------------------------------------ pictures
const ratioHint = r => ({ "16:9": "16:9 landscape.", "9:16": "9:16 vertical portrait frame.", "1:1": "1:1 square frame." }[r || "16:9"] || "");
/** cast = the characters in this shot: [{name, desc, ref, main}]; pictures are attached in the same order. */
export function imagePrompt(shot, cast = []) {
  let who = "";
  if (cast.length === 1) {
    const c = cast[0];
    who = `The character ${c.name} from the attached reference image is in the picture, ${shot.pose}. Keep ${c.name} exactly like the reference: same head, hair, face style, colours, outfit and proportions${c.desc ? ` (${c.desc})` : ""}. Only pose and expression change.`;
  } else if (cast.length > 1) {
    let k = 0;
    who = `These characters are in the picture, each exactly like their attached reference image (same head, hair, face style, colours, outfit and proportions; only pose and expression change): `
      + cast.map(c => `${c.name}${c.ref ? ` (reference image ${++k})` : ""}${c.desc ? ` - ${c.desc}` : ""}`).join("; ")
      + `. Keep them clearly different from each other.${cast.find(c => c.main) ? ` ${cast.find(c => c.main).name} is ${shot.pose}.` : ""}`;
  }
  return [ART_STYLE, TYPE_HINT[shot.type] || "", "Picture: " + shot.image_prompt, who, ratioHint(shot._ratio)].filter(Boolean).join(" ");
}

const dataUrlToBlob = async u => (await fetch(u)).blob();

const FLOW_URL = /^https:\/\/[^/]*\bgoogle\b[^/]*\/.*flow|^https:\/\/flow\./i;
const isFlowTab = t => { const u = t.url || t.pendingUrl || "";
  if (!/^https:/.test(u)) return false;
  return FLOW_URL.test(u) || /(^|\W)flow(\W|$)/i.test(t.title || ""); };
/** The Google Flow tab: found by address (labs.google/…/flow…, flow.google…) or by its title ("Google Flow – …"). */
export async function findFlowTab() {
  const tabs = (await chrome.tabs.query({})).filter(isFlowTab);
  tabs.sort((a, b) => (/\/project\//.test(b.url) - /\/project\//.test(a.url)) || (FLOW_URL.test(b.url) - FLOW_URL.test(a.url)) || ((b.lastAccessed || 0) - (a.lastAccessed || 0)));
  return tabs[0] || null;
}
/** Ask (once) for access to the site the Flow tab is on, if the extension does not have it yet. Call from a button click. */
export async function ensureFlowAccess(tab) {
  const origin = new URL(tab.url).origin + "/*";
  if (await chrome.permissions.contains({ origins: [origin] })) return true;
  try { return await chrome.permissions.request({ origins: [origin] }); } catch { return false; }
}
async function ping(tabId) {
  try { return await chrome.tabs.sendMessage(tabId, { type: "flow-ping" }, { frameId: 0 }); } catch { return null; }
}
/** Makes sure the helper script runs in the Flow tab (a tab opened before the extension was installed or reloaded has none). */
async function connect(tab) {
  if (await ping(tab.id)) return;
  try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["flow_content.js"] }); }
  catch (e) {
    if (/permission|Cannot access/i.test(e.message)) throw new Error(`Extension chưa được phép truy cập trang Flow (${new URL(tab.url).host}). Bấm “Kiểm tra” và chọn Cho phép (Allow).`);
    throw new Error(`Không gắn được vào tab Flow (${e.message}). Tải lại tab Flow (F5) rồi bấm Kiểm tra lại.`); }
  for (let i = 0; i < 10 && !(await ping(tab.id)); i++) await new Promise(r => setTimeout(r, 300));
  if (!(await ping(tab.id))) throw new Error("Tab Flow không trả lời. Tải lại tab Flow (F5), chờ trang hiện xong rồi bấm Kiểm tra lại.");
}
export async function flowSend(msg) {
  const tab = await findFlowTab();
  if (!tab) throw new Error("Chưa thấy tab Google Flow. Bấm “Mở Google Flow”, đăng nhập và mở một project ở chế độ tạo hình ảnh.");
  if (tab.status === "loading") await new Promise(r => setTimeout(r, 1500));
  await connect(tab);
  const res = await chrome.tabs.sendMessage(tab.id, msg, { frameId: 0 });
  if (res && typeof res === "object") res.url ||= tab.url;
  return res;
}

export async function generateImage(s, shot, cast = []) {
  const prompt = imagePrompt({ ...shot, _ratio: s.flowRatio }, cast);
  const refs = cast.map(c => c.ref).filter(Boolean);
  if (s.imageProvider === "gemini") {
    if (!s.geminiKey) throw new Error("Chưa có Gemini API key.");
    const parts = refs.map(u => ({ inline_data: { mime_type: u.slice(5, u.indexOf(";")), data: u.split(",")[1] } }));
    parts.push({ text: prompt });
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${s.geminiModel || "gemini-2.5-flash-image"}:generateContent`, {
      method: "POST", headers: { "x-goog-api-key": s.geminiKey, "Content-Type": "application/json" },
      body: JSON.stringify({ contents: [{ role: "user", parts }], generationConfig: { responseModalities: ["IMAGE"], imageConfig: { aspectRatio: s.flowRatio || "16:9" } } }) });
    if (!r.ok) throw new Error(`Gemini ${r.status}: ${(await r.text()).slice(0, 200)}`);
    const j = await r.json();
    for (const c of j.candidates || []) for (const p of c.content?.parts || []) { const d = p.inlineData || p.inline_data;
      if (d) return dataUrlToBlob(`data:${d.mimeType || d.mime_type || "image/png"};base64,${d.data}`); }
    throw new Error("Gemini không trả về hình.");
  }
  // Google Flow, through the open Flow tab
  const res = await flowSend({ type: "flow-generate", prompt, refs: s.flowAttach === false ? [] : refs, timeoutMs: (s.flowTimeout || 240) * 1000 });
  if (!res?.ok) throw new Error(res?.error || "Flow không trả lời.");
  const first = res.images[0];
  if (first.data) return dataUrlToBlob(first.data);
  const r = await fetch(first.url);
  if (!r.ok) throw new Error(`Không tải được hình từ Flow (${r.status}).`);
  return r.blob();
}
