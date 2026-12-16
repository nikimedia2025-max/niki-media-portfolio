// Page side of the on-device speech-to-text (see stt_worker.js).

/** Windows of at most `max` seconds, cut in the middle of a pause so no word is split. */
export function sttWindows(a, max = 28) {
  const out = []; let w0 = Math.max(0, a.speechStart - 0.2);
  const end = Math.min(a.duration, a.speechEnd + 0.3);
  while (end - w0 > max) {
    const mids = a.pauses.map(p => (p.start + p.end) / 2).filter(m => m > w0 + 3 && m <= w0 + max);
    const cut = mids.length ? mids.at(-1) : w0 + max;
    out.push([+w0.toFixed(3), +cut.toFixed(3)]); w0 = cut;
  }
  if (end - w0 > 0.2) out.push([+w0.toFixed(3), +end.toFixed(3)]);
  return out;
}

async function to16k(buf) {
  const n = Math.ceil(buf.duration * 16000), ctx = new OfflineAudioContext(1, n, 16000);
  const src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination); src.start();
  return (await ctx.startRendering()).getChannelData(0);
}

let worker = null;
/** Words [{text,start,end}] of the voice, recognised on this computer. size: "small" | "base"; lang: "vi" | "en" | "" (auto). */
export async function localWords(buf, analysis, { size = "small", lang = "", onStatus } = {}) {
  const audio = await to16k(buf), windows = sttWindows(analysis);
  if (!windows.length) return [];
  worker ||= new Worker(new URL("./stt_worker.js", import.meta.url), { type: "module" });
  const mb = x => (x / 1048576).toFixed(0);
  return new Promise((resolve, reject) => {
    worker.onmessage = ({ data: m }) => {
      if (m.type === "download") onStatus?.(`Đang tải mô hình nhận lời về máy (chỉ lần đầu): ${mb(m.loaded)}/${mb(m.total)} MB…`, 0.05 + 0.25 * m.loaded / m.total);
      if (m.type === "ready") onStatus?.(`Đang nhận lời trên máy${m.language ? ` (ngôn ngữ: ${m.language})` : ""}: đoạn 1/${windows.length}…`, 0.3);
      if (m.type === "progress") onStatus?.(`Đang nhận lời trên máy: xong ${m.done}/${m.total} đoạn…`, 0.3 + 0.7 * m.done / m.total);
      if (m.type === "done") resolve(m.words);
      if (m.type === "error") { worker.terminate(); worker = null; reject(new Error("Nhận lời trên máy lỗi: " + m.message)); }
    };
    worker.onerror = e => { worker?.terminate(); worker = null; reject(new Error("Không chạy được bộ nhận lời trên máy: " + (e.message || "lỗi không rõ"))); };
    worker.postMessage({ type: "run", audio, windows, size, lang }, [audio.buffer]);
  });
}
