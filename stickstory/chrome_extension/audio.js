// Reading the creator's voice (or music) file, whatever it is: mp3, wav, m4a, aac, ogg, opus, flac, webm,
// phone recordings (amr, 3gp), Apple lossless, wma, or a video file (mp4, mov, mkv…).
// 1) Chrome's own decoder; 2) if Chrome cannot read it, ffmpeg (WebAssembly, bundled, runs offline).
// The voice is kept as one channel at 48 kHz: half the memory of stereo, and a voice is mono anyway.

const SR = 48000;
const mb = n => (n / 1048576).toFixed(n > 10485760 ? 0 : 1) + " MB";

function toMono(buf) {
  if (buf.numberOfChannels === 1 && buf.sampleRate === SR) return buf;
  const out = new AudioBuffer({ length: buf.length, numberOfChannels: 1, sampleRate: buf.sampleRate });
  const o = out.getChannelData(0), n = buf.numberOfChannels;
  for (let c = 0; c < n; c++) { const d = buf.getChannelData(c); for (let i = 0; i < d.length; i++) o[i] += d[i] / n; }
  return out;
}

async function nativeDecode(file, mono) {
  const data = await file.arrayBuffer();
  const ctx = new OfflineAudioContext(1, 1, SR);      // decodes and resamples to 48 kHz
  const buf = await ctx.decodeAudioData(data);
  if (!buf.length) throw new Error("file không có âm thanh");
  return mono ? toMono(buf) : buf;
}

// ---------------------------------------------------------------- ffmpeg (loaded only when needed)
let ffmpegP = null;
function ffmpeg(onStatus) {
  ffmpegP ||= (async () => {
    onStatus?.("Đang nạp bộ chuyển đổi âm thanh (ffmpeg, lần đầu hơi lâu)…");
    const { FFmpeg } = await import("./lib/ffmpeg/index.js");
    const ff = new FFmpeg();
    const base = chrome.runtime.getURL("lib/ffmpeg/");
    await ff.load({ coreURL: base + "ffmpeg-core.js", wasmURL: base + "ffmpeg-core.wasm" });
    return ff;
  })();
  ffmpegP.catch(() => { ffmpegP = null; });
  return ffmpegP;
}

async function ffmpegDecode(file, mono, onStatus) {
  const ff = await ffmpeg(onStatus);
  const ext = (file.name || "").match(/\.[a-z0-9]{1,5}$/i)?.[0] || "";
  const inName = "in" + ext, outName = "out.pcm";
  onStatus?.(`Đang chuyển đổi “${file.name}” (${mb(file.size)})…`);
  let log = "";
  const onLog = ({ message }) => { log = (log + "\n" + message).slice(-1500); };
  ff.on("log", onLog);
  try {
    await ff.writeFile(inName, new Uint8Array(await file.arrayBuffer()));
    const ch = mono ? 1 : 2;
    const code = await ff.exec(["-hide_banner", "-i", inName, "-vn", "-sn", "-dn", "-ac", String(ch), "-ar", String(SR), "-f", "s16le", outName]);
    if (code !== 0) throw new Error(/does not contain any stream|Output file .* does not contain|matches no streams/i.test(log)
      ? "file không có rãnh âm thanh" : "file bị hỏng hoặc không phải file âm thanh/video (" + (log.trim().split("\n").pop() || "lỗi " + code) + ")");
    const pcm = await ff.readFile(outName);
    const s16 = new Int16Array(pcm.buffer, pcm.byteOffset, pcm.byteLength >> 1), frames = Math.floor(s16.length / ch);
    if (!frames) throw new Error("file không có âm thanh");
    const buf = new AudioBuffer({ length: frames, numberOfChannels: ch, sampleRate: SR });
    for (let c = 0; c < ch; c++) { const d = buf.getChannelData(c); for (let i = 0; i < frames; i++) d[i] = s16[i * ch + c] / 32768; }
    return buf;
  } finally {
    ff.off("log", onLog);
    await ff.deleteFile(inName).catch(() => {}); await ff.deleteFile(outName).catch(() => {});
  }
}

/** Decodes an audio or video file into an AudioBuffer at 48 kHz (mono by default). Throws a readable Vietnamese error. */
export async function decodeAudioFile(file, { mono = true, onStatus } = {}) {
  if (!file || !file.size) throw new Error("File rỗng hoặc chưa tải xong.");
  let first;
  try { const b = await nativeDecode(file, mono); globalThis.__ssDecoder = "chrome"; return b; }
  catch (e) { first = e; }
  try { const b = await ffmpegDecode(file, mono, onStatus); globalThis.__ssDecoder = "ffmpeg"; return b; }
  catch (e) {
    // after a crash (e.g. "Aborted()") the ffmpeg instance is unusable: start a fresh one next time
    ffmpegP?.then(ff => ff.terminate()).catch(() => {}); ffmpegP = null;
    let why = e?.message || String(e);
    if (/Aborted|RuntimeError|unreachable/i.test(why)) why = "file bị hỏng hoặc không phải file âm thanh/video";
    throw new Error(`Không đọc được “${file.name}” (${mb(file.size)}${file.type ? ", " + file.type : ""}): ${why}. `
      + (/memory|allocation|Array buffer/i.test(why + (first?.message || "")) ? "File quá nặng: hãy xuất riêng phần âm thanh (mp3/m4a) rồi chọn lại."
        : "Hãy thử xuất lại file giọng dưới dạng mp3, m4a hoặc wav."));
  }
}

/** A small mono file of the voice for speech-to-text services (OpenAI accepts at most 25 MB). */
export async function compactVoice(buf) {
  const rate = 16000, len = Math.ceil(buf.duration * rate);
  const off = new OfflineAudioContext(1, len, rate);
  const src = off.createBufferSource(); src.buffer = buf; src.connect(off.destination); src.start();
  const small = await off.startRendering(), d = small.getChannelData(0);
  // AAC (or Opus) in an .m4a, ~24 kbit/s: 19 minutes ≈ 3.5 MB
  if ("AudioEncoder" in window && typeof Mp4Muxer !== "undefined") {
    for (const codec of ["mp4a.40.2", "opus"]) {
      const sampleRate = codec === "opus" ? 48000 : rate;
      const ok = (await AudioEncoder.isConfigSupported({ codec, sampleRate, numberOfChannels: 1, bitrate: 24000 }).catch(() => ({}))).supported;
      if (!ok) continue;
      let pcm = d;
      if (sampleRate !== rate) {     // Opus wants 48 kHz
        const o2 = new OfflineAudioContext(1, Math.ceil(buf.duration * sampleRate), sampleRate);
        const s2 = o2.createBufferSource(); s2.buffer = small; s2.connect(o2.destination); s2.start();
        pcm = (await o2.startRendering()).getChannelData(0);
      }
      const muxer = new Mp4Muxer.Muxer({ target: new Mp4Muxer.ArrayBufferTarget(), fastStart: "in-memory",
        audio: { codec: codec === "opus" ? "opus" : "aac", sampleRate, numberOfChannels: 1 } });
      let err = null;
      const enc = new AudioEncoder({ output: (c, m) => muxer.addAudioChunk(c, m), error: e => { err = e; } });
      enc.configure({ codec, sampleRate, numberOfChannels: 1, bitrate: 24000 });
      const N = sampleRate / 10;
      for (let i = 0; i < pcm.length; i += N) {
        const n = Math.min(N, pcm.length - i);
        const ad = new AudioData({ format: "f32-planar", sampleRate, numberOfFrames: n, numberOfChannels: 1, timestamp: Math.round(i / sampleRate * 1e6), data: pcm.slice(i, i + n) });
        enc.encode(ad); ad.close();
        if (enc.encodeQueueSize > 30) await new Promise(r => setTimeout(r, 0));
      }
      await enc.flush(); enc.close();
      if (err) continue;
      muxer.finalize();
      return new File([muxer.target.buffer], "voice.m4a", { type: "audio/mp4" });
    }
  }
  // fallback: 16 kHz 16-bit WAV (≈ 1.9 MB per minute)
  const out = new DataView(new ArrayBuffer(44 + d.length * 2)), w = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF"); out.setUint32(4, 36 + d.length * 2, true); w(8, "WAVEfmt "); out.setUint32(16, 16, true); out.setUint16(20, 1, true);
  out.setUint16(22, 1, true); out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true);
  w(36, "data"); out.setUint32(40, d.length * 2, true);
  for (let i = 0; i < d.length; i++) out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, d[i])) * 32767, true);
  return new File([out.buffer], "voice.wav", { type: "audio/wav" });
}
