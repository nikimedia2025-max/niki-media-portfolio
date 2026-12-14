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

export async function writeScript(s, { idea, minutes, host, onText }) {
  const text = await claude(s, {
    system: `You write narration for animated stickman explainer videos on YouTube.\n${STORY_RULES}\nThe host is ${host.name}${host.personality ? ", " + host.personality : ""}; the host speaks to the viewer in first person.\nWrite in natural spoken Vietnamese. Output ONLY the narration: no headings, stage directions, markdown or emoji. Separate idea blocks with one blank line. Be factually accurate; flag uncertainty like a careful science channel.`,
    messages: [{ role: "user", content: `Topic: ${idea}\nLength: about ${Math.round(minutes * 165)} words.` }],
    onText,
  });
  return text.trim();
}

const SCHEMA = { type: "object", additionalProperties: false, required: ["title", "shots"], properties: {
  title: { type: "string" },
  shots: { type: "array", items: { type: "object", additionalProperties: false,
    required: ["narration", "type", "image_prompt", "host_in_shot", "pose", "label", "motion", "paragraph_end"],
    properties: { narration: { type: "string" }, type: { type: "string", enum: ["scene", "narrator", "diagram", "space"] },
      image_prompt: { type: "string" }, host_in_shot: { type: "boolean" }, pose: { type: "string", enum: POSES },
      label: { type: "string" }, motion: { type: "string", enum: MOTIONS }, paragraph_end: { type: "boolean" } } } } } };

export async function planStoryboard(s, { script, host, onPart }) {
  const paras = script.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean), parts = [];
  let cur = [], n = 0;
  for (const p of paras) { const w = p.split(/\s+/).length; if (cur.length && n + w > 1200) { parts.push(cur); cur = []; n = 0; } cur.push(p); n += w; }
  if (cur.length) parts.push(cur);
  const shots = []; let title = "";
  for (let k = 0; k < parts.length; k++) {
    onPart?.(k, parts.length);
    const prev = shots.slice(-3).map(x => `- [${x.type}] ${x.image_prompt}`).join("\n");
    const raw = await claude(s, {
      system: `You are the storyboard artist and editor of a stickman explainer channel.\n${STORY_RULES}\nArt style: ${ART_STYLE}\nThe fixed host: ${host.name} - ${host.desc}. The image model receives the host's reference picture, so never redescribe the host's look; set host_in_shot and describe pose/expression via 'pose' and the prompt.\n
For each shot: narration = the words spoken (one sentence or half of a long one, ~3.5 s of speech); image_prompt = English, one concrete drawable moment (subject, action, expression, setting, props, framing), no abstract words; label = short UPPERCASE Vietnamese tag (max 5 words) for a number/date/name said in this shot, else "" (about 1 shot in 6); motion: push_in default, pull_out reveals/endings, pans for landscapes/travel/time, hold for diagrams, shake for panic/impact; paragraph_end = true on the last shot of each paragraph; every 4-8 scene shots cut to the host alone on white (type narrator) reacting or asking. Open with the strongest hook image.`,
      messages: [{ role: "user", content: `${prev ? "Previous shots:\n" + prev + "\n\n" : ""}Use the narration EXACTLY as written, every word in order; only split it into shots.\n\nNARRATION:\n${parts[k].join("\n\n")}` }],
      output_config: { format: { type: "json_schema", schema: SCHEMA } },
    });
    const data = JSON.parse(raw);
    title ||= data.title;
    shots.push(...data.shots);
  }
  shots.forEach((x, i) => { x.id = i + 1; if (x.type === "narrator") x.host_in_shot = true; });
  if (shots.length) shots.at(-1).paragraph_end = true;
  return { title, shots };
}

// ------------------------------------------------------------------ voice (licensed APIs)
export async function speak(s, text) {
  if (s.voiceProvider === "openai") {
    if (!s.openaiKey) throw new Error("Chưa có OpenAI API key.");
    const r = await fetch("https://api.openai.com/v1/audio/speech", { method: "POST",
      headers: { Authorization: `Bearer ${s.openaiKey}`, "Content-Type": "application/json" },
      body: JSON.stringify({ model: s.openaiVoiceModel || "gpt-4o-mini-tts", voice: s.openaiVoice || "alloy", input: text, response_format: "mp3",
        instructions: "Vietnamese YouTube explainer narrator: warm, curious, natural pace, light humour." }) });
    if (!r.ok) throw new Error(`OpenAI TTS ${r.status}: ${(await r.text()).slice(0, 200)}`);
    return r.blob();
  }
  if (!s.elevenKey) throw new Error("Chưa có ElevenLabs API key.");
  if (!s.elevenVoice) throw new Error("Chưa chọn giọng ElevenLabs (voice ID).");
  const model = s.elevenModel || "eleven_flash_v2_5";
  const body = { text, model_id: model, voice_settings: { stability: 0.45, similarity_boost: 0.8 } };
  if (model.includes("v2_5")) body.language_code = "vi";
  const r = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${encodeURIComponent(s.elevenVoice)}?output_format=mp3_44100_128`, {
    method: "POST", headers: { "xi-api-key": s.elevenKey, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`ElevenLabs ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return r.blob();
}

export async function elevenVoices(key) {
  const r = await fetch("https://api.elevenlabs.io/v1/voices", { headers: { "xi-api-key": key } });
  if (!r.ok) throw new Error(`ElevenLabs ${r.status}`);
  return (await r.json()).voices.map(v => ({ id: v.voice_id, name: v.name }));
}

// ------------------------------------------------------------------ pictures
export function imagePrompt(shot, host) {
  const hostLine = shot.host_in_shot
    ? `The character ${host.name} from the attached reference image is in the picture, ${shot.pose}. Keep ${host.name} exactly like the reference: same head, hair, face style, colours, outfit and proportions (${host.desc}). Only pose and expression change.` : "";
  return [ART_STYLE, TYPE_HINT[shot.type] || "", "Picture: " + shot.image_prompt, hostLine, "16:9 landscape."].filter(Boolean).join(" ");
}

const dataUrlToBlob = async u => (await fetch(u)).blob();

export async function findFlowTab() {
  const tabs = await chrome.tabs.query({ url: "https://labs.google/fx/*" });
  return tabs.find(t => /flow/i.test(t.url)) || tabs[0] || null;
}
export async function flowSend(msg) {
  const tab = await findFlowTab();
  if (!tab) throw new Error("Chưa mở Google Flow. Bấm “Mở Google Flow”, đăng nhập và mở một project ở chế độ tạo hình ảnh.");
  try { return await chrome.tabs.sendMessage(tab.id, msg); }
  catch { throw new Error("Không nói chuyện được với tab Flow. Tải lại tab Flow (F5) rồi thử lại."); }
}

export async function generateImage(s, shot, host) {
  const prompt = imagePrompt(shot, host);
  const refs = shot.host_in_shot && host.ref ? [host.ref] : [];
  if (s.imageProvider === "gemini") {
    if (!s.geminiKey) throw new Error("Chưa có Gemini API key.");
    const parts = refs.map(u => ({ inline_data: { mime_type: u.slice(5, u.indexOf(";")), data: u.split(",")[1] } }));
    parts.push({ text: prompt });
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${s.geminiModel || "gemini-2.5-flash-image"}:generateContent`, {
      method: "POST", headers: { "x-goog-api-key": s.geminiKey, "Content-Type": "application/json" },
      body: JSON.stringify({ contents: [{ role: "user", parts }], generationConfig: { responseModalities: ["IMAGE"], imageConfig: { aspectRatio: "16:9" } } }) });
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
