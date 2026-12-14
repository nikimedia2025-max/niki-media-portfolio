// Video assembly in the browser: timing from the voice, camera moves, labels, subtitles,
// music under the voice, H.264/AAC MP4 through WebCodecs (much faster than real time).

// Measured on the reference video: 3.6 s median shot, hard cuts, slow 5-8 % push-in,
// ~0.42 s pause between sentences, ~0.92 s at the end of an idea block.
export const STYLE = { fps: 24, lead: 0.3, sentenceGap: 0.42, paragraphGap: 0.92, outro: 1.2, minShot: 1.2,
  zoom: 0.07, pan: 0.05, shake: 5, labelDelay: 0.3, labelPop: 0.18 };
export const MOTIONS = ["push_in", "pull_out", "pan_left", "pan_right", "pan_up", "hold", "shake"];

const words = t => (String(t).trim().match(/\S+/g) || []).length;
export const estimateSpeech = t => Math.max(1, words(t) / 3.6);

export function timeline(shots) {
  // shots aligned to the creator's voice file carry their own start/end
  if (shots.length && shots.every(s => s.end > s.start))
    return shots.map(s => ({ start: s.start, dur: s.end - s.start, lead: 0, speech: s.end - s.start }));
  let t = 0;
  return shots.map((s, i) => {
    if (s._clipDur > 0) { const r = { start: t, dur: s._clipDur, lead: 0, speech: s._clipDur }; t += s._clipDur; return r; }   // no voice file: a clip plays whole
    const lead = i === 0 ? STYLE.lead : 0;
    const speech = s.voiceSec || estimateSpeech(s.narration);
    const gap = i === shots.length - 1 ? STYLE.outro : s.paragraph_end ? STYLE.paragraphGap : STYLE.sentenceGap;
    const dur = Math.max(STYLE.minShot, lead + speech + gap);
    const r = { start: t, dur, lead, speech };
    t += dur;
    return r;
  });
}

const ease = p => p * p * (3 - 2 * p);

function wrap(ctx, text, max) {
  const out = []; let cur = "";
  for (const w of String(text).split(/\s+/)) { const t = cur ? cur + " " + w : w;
    if (ctx.measureText(t).width > max && cur) { out.push(cur); cur = w; } else cur = t; }
  if (cur) out.push(cur); return out;
}

/** Where to read a clip of length L for time t of a shot lasting d: plays as is, a little slower, or back and forth. */
export function clipTime(t, d, L) {
  if (!(L > 0)) return 0;
  const end = Math.max(0, L - 0.05);
  if (d <= L) return Math.min(end, t);
  const u = t * Math.max(L / d, 1 / 1.6);
  const k = u % (2 * L);
  return Math.min(end, k < L ? k : 2 * L - k);
}

/** Draw one frame. img: ImageBitmap/canvas/video (any size, cropped to 16:9 "cover"). */
export function drawFrame(ctx, W, H, img, shot, t, dur, opts = {}) {
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, W, H);
  if (img) {
    // cover-crop the source to 16:9 first
    const ar = W / H, iw = img.videoWidth || img.width, ih = img.videoHeight || img.height;
    let bw = iw, bh = iw / ar; if (bh > ih) { bh = ih; bw = ih * ar; }
    const bx = (iw - bw) / 2, by = (ih - bh) / 2;
    const p = Math.min(1, Math.max(0, t / dur)), e = ease(p);
    let z = 1, px = .5, py = .5, jx = 0, jy = 0;
    switch (shot.motion) {
      case "pull_out": z = 1 + STYLE.zoom * (1 - e); break;
      case "pan_left": z = 1 + STYLE.pan * 2; px = 1 - e; break;
      case "pan_right": z = 1 + STYLE.pan * 2; px = e; break;
      case "pan_up": z = 1 + STYLE.pan * 2; py = 1 - e; break;
      case "hold": z = 1 + .02 * p; break;
      case "clip": z = 1; break;            // a video clip moves by itself
      case "shake": { z = 1.05; const f = t * STYLE.fps; jx = STYLE.shake * (Math.sin(f * 1.9) + .6 * Math.sin(f * 4.3)); jy = STYLE.shake * (Math.cos(f * 2.3) + .6 * Math.sin(f * 3.7)); break; }
      default: z = 1 + STYLE.zoom * e;
    }
    const cw = bw / z, ch = bh / z;
    const sx = bx + (bw - cw) * px + jx * bw / W, sy = by + (bh - ch) * py + jy * bh / H;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, sx, sy, cw, ch, 0, 0, W, H);
  } else {
    ctx.fillStyle = "#888"; ctx.font = `600 ${Math.round(H / 24)}px sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(`Cảnh #${shot.id} chưa có hình`, W / 2, H / 2);
  }
  // label tag: pops in (small overshoot) after ~0.3 s
  if (shot.label && t >= STYLE.labelDelay) {
    const k = Math.min(1, (t - STYLE.labelDelay) / STYLE.labelPop), s = k < 1 ? 0.6 + 0.5 * k - 0.1 * Math.sin(k * Math.PI) : 1;
    const fs = Math.round(H * .032), pad = fs * .55;
    ctx.save();
    ctx.font = `800 ${fs}px "Be Vietnam Pro", "Segoe UI", Arial, sans-serif`;
    const txt = shot.label.toUpperCase(), tw = ctx.measureText(txt).width;
    const bw = tw + pad * 2, bh = fs + pad * 1.3, cx = W / 2, cy = H * .04 + bh / 2;
    ctx.translate(cx, cy); ctx.scale(s, s);
    ctx.fillStyle = "#fcf8e8"; ctx.strokeStyle = "#191919"; ctx.lineWidth = Math.max(2, H / 360);
    ctx.beginPath(); ctx.roundRect(-bw / 2, -bh / 2, bw, bh, fs * .2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#141414"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(txt, 0, 1);
    ctx.restore();
  }
  if (opts.subtitles && shot.narration) {
    const fs = Math.round(H * .042);
    ctx.font = `700 ${fs}px "Be Vietnam Pro", "Segoe UI", Arial, sans-serif`;
    ctx.textAlign = "center"; ctx.textBaseline = "alphabetic"; ctx.lineJoin = "round";
    const lines = wrap(ctx, shot.narration, W * .8).slice(0, 3);
    lines.forEach((ln, i) => { const y = H - H * .06 - (lines.length - 1 - i) * fs * 1.2;
      ctx.strokeStyle = "#000"; ctx.lineWidth = fs * .18; ctx.strokeText(ln, W / 2, y); ctx.fillStyle = "#fff"; ctx.fillText(ln, W / 2, y); });
  }
  if (opts.fade) { ctx.fillStyle = `rgba(255,255,255,${opts.fade})`; ctx.fillRect(0, 0, W, H); }
}

/** Voice trimmed of leading/trailing silence: returns {start, end} in seconds. */
export function trimBounds(buf, db = -45) {
  const th = Math.pow(10, db / 20), d = buf.getChannelData(0), n = d.length;
  let a = 0, b = n - 1;
  while (a < n && Math.abs(d[a]) < th) a++;
  while (b > a && Math.abs(d[b]) < th) b--;
  const sr = buf.sampleRate;
  return { start: Math.max(0, a / sr - 0.03), end: Math.min(n / sr, b / sr + 0.06) };
}

/** The creator's voice file (or none), padded to the video length, with optional music ducked under speech
 *  and optional sound of the clips: clipAudio = [{buf, start, dur, gain}]. */
export async function mixVoiceFile(voice, total, music, speech = [], musicVolume = 0.1, clipAudio = []) {
  const sr = 48000, ctx = new OfflineAudioContext(2, Math.ceil(total * sr), sr);
  if (voice) { const v = ctx.createBufferSource(); v.buffer = voice; v.connect(ctx.destination); v.start(0); }
  for (const c of clipAudio) {
    if (!c.buf || !(c.dur > 0)) continue;
    const src = ctx.createBufferSource(); src.buffer = c.buf;
    const g = ctx.createGain(), len = Math.min(c.dur, c.buf.duration);
    g.gain.setValueAtTime(0, c.start); g.gain.linearRampToValueAtTime(c.gain, c.start + 0.05);
    g.gain.setValueAtTime(c.gain, Math.max(c.start + 0.05, c.start + len - 0.12)); g.gain.linearRampToValueAtTime(0, c.start + len);
    src.connect(g).connect(ctx.destination); src.start(c.start, 0, len);
  }
  if (music) {
    const m = ctx.createBufferSource(); m.buffer = music; m.loop = true;
    const g = ctx.createGain(); g.gain.setValueAtTime(musicVolume, 0);
    for (const r of speech) { g.gain.setTargetAtTime(musicVolume * 0.35, Math.max(0, r.start - 0.15), 0.08); g.gain.setTargetAtTime(musicVolume, r.end + 0.1, 0.25); }
    g.gain.setTargetAtTime(0, Math.max(0, total - 2), 0.6);
    m.connect(g).connect(ctx.destination); m.start(0);
  }
  return ctx.startRendering();
}

/** A hidden <video> for reading frames of a clip at exact times. */
export async function clipReader(blob) {
  const v = document.createElement("video");
  v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = URL.createObjectURL(blob);
  await new Promise((res, rej) => { v.onloadeddata = res; v.onerror = () => rej(new Error("Không đọc được clip video.")); });
  const seek = t => new Promise(res => {
    if (Math.abs(v.currentTime - t) < 0.001 && v.readyState >= 2) return res();
    const done = () => { v.removeEventListener("seeked", done); res(); };
    v.addEventListener("seeked", done); v.currentTime = t;
    setTimeout(done, 1500);                  // never hang on one frame
  });
  return { el: v, dur: v.duration, seek, close: () => { URL.revokeObjectURL(v.src); v.removeAttribute("src"); v.load(); } };
}

async function pickCodec(list, check) {
  for (const c of list) { const r = await check(c).catch(() => ({ supported: false })); if (r.supported) return c; }
  return null;
}

/**
 * Encode the whole video. images: {id: ImageBitmap}; clips: {id: Blob} (video clips win over pictures); audio: AudioBuffer|null.
 * Returns {blob, audioCodec}.
 */
export async function exportMp4({ shots, images, clips = {}, audio, W = 1920, H = 1080, subtitles = false, onProgress = () => {} }) {
  if (!("VideoEncoder" in window)) throw new Error("Trình duyệt chưa hỗ trợ WebCodecs (cần Chrome 94+).");
  const fps = STYLE.fps, tl = timeline(shots);
  const vcodec = await pickCodec(["avc1.640028", "avc1.4d0028", "avc1.42002a"],
    c => VideoEncoder.isConfigSupported({ codec: c, width: W, height: H, bitrate: 8e6, framerate: fps }));
  if (!vcodec) throw new Error("Máy này không mã hoá được H.264.");
  let acodec = null;
  if (audio && "AudioEncoder" in window) {
    acodec = await pickCodec(["mp4a.40.2", "opus"],
      c => AudioEncoder.isConfigSupported({ codec: c, sampleRate: 48000, numberOfChannels: 2, bitrate: 192000 }));
  }
  const muxer = new Mp4Muxer.Muxer({
    target: new Mp4Muxer.ArrayBufferTarget(), fastStart: "in-memory",
    video: { codec: "avc", width: W, height: H, frameRate: fps },
    ...(acodec ? { audio: { codec: acodec === "opus" ? "opus" : "aac", sampleRate: 48000, numberOfChannels: 2 } } : {}),
  });
  let err = null;
  const venc = new VideoEncoder({ output: (c, m) => muxer.addVideoChunk(c, m), error: e => { err = e; } });
  venc.configure({ codec: vcodec, width: W, height: H, bitrate: W >= 1920 ? 8e6 : 5e6, framerate: fps });

  // audio first (fast)
  if (acodec) {
    const aenc = new AudioEncoder({ output: (c, m) => muxer.addAudioChunk(c, m), error: e => { err = e; } });
    aenc.configure({ codec: acodec, sampleRate: 48000, numberOfChannels: 2, bitrate: 192000 });
    const L = audio.getChannelData(0), R = audio.numberOfChannels > 1 ? audio.getChannelData(1) : L, N = 4800;
    for (let i = 0; i < L.length; i += N) {
      const n = Math.min(N, L.length - i), planar = new Float32Array(n * 2);
      planar.set(L.subarray(i, i + n), 0); planar.set(R.subarray(i, i + n), n);
      const ad = new AudioData({ format: "f32-planar", sampleRate: 48000, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(i / 48 * 1000), data: planar });
      aenc.encode(ad); ad.close();
      if (aenc.encodeQueueSize > 20) await new Promise(r => setTimeout(r, 0));
    }
    await aenc.flush();
  }

  const cv = new OffscreenCanvas(W, H), ctx = cv.getContext("2d");
  const total = Math.round((tl.at(-1).start + tl.at(-1).dur) * fps);
  let f = 0;
  for (let i = 0; i < shots.length; i++) {
    const s = shots[i], a = Math.round(tl[i].start * fps), b = Math.round((tl[i].start + tl[i].dur) * fps);
    let clip = null;
    if (clips[s.id]) try { clip = await clipReader(clips[s.id]); } catch {}
    const shot = clip ? { ...s, motion: "clip" } : s;
    for (let k = a; k < b; k++) {
      if (err) { clip?.close(); throw err; }
      const t = (k - a) / fps;
      if (clip) await clip.seek(clipTime(t, (b - a) / fps, clip.dur));
      drawFrame(ctx, W, H, clip ? clip.el : images[s.id], shot, t, (b - a) / fps, { subtitles: subtitles && t >= tl[i].lead && t <= tl[i].lead + tl[i].speech });
      const vf = new VideoFrame(cv, { timestamp: Math.round(k * 1e6 / fps), duration: Math.round(1e6 / fps) });
      venc.encode(vf, { keyFrame: k % (fps * 2) === 0 }); vf.close(); f++;
      if (venc.encodeQueueSize > 8) await new Promise(r => setTimeout(r, 0));
      if (k % 24 === 0) { try { onProgress(f / total); } catch (e) { clip?.close(); throw e; } await new Promise(r => setTimeout(r, 0)); }
    }
    clip?.close();
  }
  await venc.flush();
  if (err) throw err;
  muxer.finalize();
  return { blob: new Blob([muxer.target.buffer], { type: "video/mp4" }), audioCodec: acodec };
}

const pad = (n, l = 2) => String(n).padStart(l, "0");
const srtTime = t => { const ms = Math.round(t * 1000); return `${pad(Math.floor(ms / 3600000))}:${pad(Math.floor(ms / 60000) % 60)}:${pad(Math.floor(ms / 1000) % 60)},${pad(ms % 1000, 3)}`; };
export function srt(shots) {
  const tl = timeline(shots);
  return shots.map((s, i) => { const a = tl[i].start + tl[i].lead; return `${i + 1}\n${srtTime(a)} --> ${srtTime(a + tl[i].speech)}\n${s.narration}\n`; }).join("\n");
}
