// Speech-to-text on this computer: Whisper (Transformers.js + ONNX Runtime Web), no key, nothing uploaded.
// The model is downloaded from huggingface.co the first time and kept in the browser cache.
import { pipeline, env, Tensor } from "./lib/transformers/transformers.min.js";

env.allowLocalModels = false;
env.useBrowserCache = true;
env.useWasmCache = false;        // the extension CSP refuses blob: modules; the runtime files ship with the extension anyway
const base = new URL("./lib/transformers/", import.meta.url).href;
env.backends.onnx.wasm.wasmPaths = { mjs: base + "ort-wasm-simd-threaded.asyncify.mjs", wasm: base + "ort-wasm-simd-threaded.asyncify.wasm" };
env.backends.onnx.wasm.numThreads = self.crossOriginIsolated ? Math.max(1, Math.min(8, (navigator.hardwareConcurrency || 2) - 1)) : 1;
env.backends.onnx.wasm.proxy = false;

const MODELS = { small: "onnx-community/whisper-small_timestamped", base: "onnx-community/whisper-base_timestamped" };
let asr = null, loaded = "";

async function load(size) {
  const id = MODELS[size] || MODELS.small;
  if (asr && loaded === id) return asr;
  const files = new Map();
  asr = await pipeline("automatic-speech-recognition", id, {
    device: "wasm", dtype: "q8",
    progress_callback: p => {
      if (p.status !== "progress" || !p.total) return;
      files.set(p.file, [p.loaded, p.total]);
      let a = 0, b = 0; for (const [x, y] of files.values()) { a += x; b += y; }
      postMessage({ type: "download", loaded: a, total: b });
    },
  });
  loaded = id; return asr;
}

/** Whisper's own language guess on a piece of audio (left alone, the library would assume English). */
async function detectLanguage(t, part) {
  const tok = t.tokenizer, id = x => tok.convert_tokens_to_ids(x);
  const sot = id("<|startoftranscript|>"), tr = id("<|translate|>");
  if (sot == null || tr == null) return "";
  const { input_features } = await t.processor(part);
  const out = await t.model({ input_features, decoder_input_ids: new Tensor("int64", BigInt64Array.from([BigInt(sot)]), [1, 1]) });
  const logits = out.logits, V = logits.dims.at(-1), data = logits.data, off = data.length - V;
  let best = -1, bv = -Infinity;
  for (let k = sot + 1; k < tr; k++) if (data[off + k] > bv) { bv = data[off + k]; best = k; }
  const m = String(tok.decode([best], { skip_special_tokens: false })).match(/^<\|([a-z-]+)\|>$/);
  return m ? m[1] : "";
}

self.onmessage = async ({ data }) => {
  try {
    if (data.type !== "run") return;
    const { audio, windows, size, lang } = data;        // audio: Float32Array, 16 kHz mono
    const t = await load(size);
    let language = lang;
    if (!language && windows.length) {
      // guess from the longest of the first few pieces
      const [a, b] = windows.slice(0, 3).reduce((x, y) => (y[1] - y[0] > x[1] - x[0] ? y : x));
      language = await detectLanguage(t, audio.subarray(Math.round(a * 16000), Math.round(Math.min(b, a + 30) * 16000))).catch(e => (console.warn("language detection:", e), ""));
    }
    postMessage({ type: "ready", language });
    const words = [];
    for (let k = 0; k < windows.length; k++) {
      const [a, b] = windows[k];
      const part = audio.subarray(Math.round(a * 16000), Math.round(b * 16000));
      const opt = { return_timestamps: "word", task: "transcribe" };
      if (language) opt.language = language;
      const out = await t(part, opt);
      for (const c of out.chunks || []) {
        const text = String(c.text || "").trim(); if (!text) continue;
        const [s, e] = c.timestamp || [];
        if (!(s >= 0)) continue;
        const st = a + s, en = a + (e >= s ? e : s + 0.2);
        words.push({ text, start: +st.toFixed(3), end: +Math.min(b, en).toFixed(3) });
      }
      postMessage({ type: "progress", done: k + 1, total: windows.length });
    }
    postMessage({ type: "done", words });
  } catch (e) {
    postMessage({ type: "error", message: String(e?.message || e) });
  }
};
