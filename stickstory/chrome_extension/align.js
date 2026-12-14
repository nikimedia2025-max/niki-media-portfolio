// Find where each shot's words are spoken inside the creator's own voice file.
//
// Free mode (no key): the voice is split into speech and pauses; the script is spread over
// the speech time by length, and every cut is moved to the nearest real pause, so pictures
// change in the breath between two sentences.
// Precise mode (optional): a speech-to-text service returns the time of every word and the
// cuts are placed just before the first word of each shot.

const letters = t => String(t).normalize("NFC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "").length;

/** Speech/pause analysis of an AudioBuffer. */
export function analyse(buf) {
  const sr = buf.sampleRate, hop = Math.round(sr * 0.01), n = Math.floor(buf.length / hop);
  const ch = [...Array(buf.numberOfChannels)].map((_, c) => buf.getChannelData(c));
  const db = new Float32Array(n);
  for (let f = 0; f < n; f++) {
    let sum = 0;
    for (let i = f * hop; i < (f + 1) * hop; i++) { let v = 0; for (const c of ch) v += c[i]; v /= ch.length; sum += v * v; }
    db[f] = 10 * Math.log10(sum / hop + 1e-12);
  }
  const sorted = [...db].sort((a, b) => a - b);
  const loud = sorted[Math.floor(n * 0.9)] ?? -20;
  const th = Math.max(-55, loud - 28);
  const pauses = []; let runStart = -1;
  for (let f = 0; f <= n; f++) {
    const quiet = f < n && db[f] < th;
    if (quiet && runStart < 0) runStart = f;
    if (!quiet && runStart >= 0) { const a = runStart / 100, b = f / 100; if (b - a >= 0.18 || runStart === 0 || f === n) pauses.push({ start: a, end: b }); runStart = -1; }
  }
  const duration = buf.length / sr;
  const speechStart = pauses.length && pauses[0].start === 0 ? pauses[0].end : 0;
  const lastP = pauses.at(-1), speechEnd = lastP && lastP.end >= duration - 0.02 ? lastP.start : duration;
  const inner = pauses.filter(p => p.start > speechStart && p.end < speechEnd);
  return { duration, speechStart, speechEnd, pauses: inner };
}

// time axis with the pauses squeezed out
function speechAxis(a) {
  const segs = []; let t = a.speechStart, acc = 0;
  for (const p of a.pauses) { segs.push({ from: t, to: p.start, acc }); acc += p.start - t; t = p.end; }
  segs.push({ from: t, to: a.speechEnd, acc }); acc += a.speechEnd - t;
  return { total: acc, toReal: st => { for (const s of segs) if (st <= s.acc + (s.to - s.from)) return s.from + Math.max(0, st - s.acc); return a.speechEnd; } };
}

const cutIn = p => Math.max(p.start + 0.05, p.end - 0.15);   // just before the next sentence starts

/** Free mode: returns [{start,end}] per shot covering the whole file. */
export function alignByPauses(shots, a) {
  const w = shots.map(s => Math.max(1, letters(s.narration)));
  const total = w.reduce((x, y) => x + y, 0), ax = speechAxis(a), n = shots.length;
  const avg = ax.total / n, cuts = [];
  let cum = 0, prev = 0, used = new Set();
  for (let i = 0; i < n - 1; i++) {
    cum += w[i];
    const guess = ax.toReal(ax.total * cum / total), win = Math.max(1.0, avg * 0.6);
    let best = null, score = Infinity;
    a.pauses.forEach((p, k) => {
      if (used.has(k)) return; const c = cutIn(p);
      if (c <= prev + 0.6 || Math.abs(c - guess) > win) return;
      const sc = Math.abs(c - guess) - 0.6 * Math.min(p.end - p.start, 0.9);
      if (sc < score) { score = sc; best = k; } });
    const cut = best != null ? cutIn(a.pauses[best]) : Math.max(prev + 0.6, guess);
    if (best != null) used.add(best);
    cuts.push(cut); prev = cut;
  }
  return toRanges(cuts, a.duration);
}

/** Precise mode with word timestamps [{text,start,end}] from speech-to-text. */
export function alignByWords(shots, words, duration) {
  const w = shots.map(s => Math.max(1, letters(s.narration)));
  const total = w.reduce((x, y) => x + y, 0);
  const ww = words.map(x => letters(x.text)), wTotal = ww.reduce((x, y) => x + y, 0) || 1;
  const starts = []; let c = 0; for (const v of ww) { starts.push(c / wTotal); c += v; }
  const cuts = []; let cum = 0, prev = 0;
  for (let i = 0; i < shots.length - 1; i++) {
    cum += w[i]; const r = cum / total;
    let k = starts.findIndex(x => x >= r - 1e-6); if (k <= 0) k = Math.max(1, k);
    const before = words[k - 1], next = words[k] || before;
    const gapStart = before.end, gapEnd = next.start;
    const cut = Math.max(prev + 0.5, gapEnd - gapStart > 0.2 ? gapEnd - 0.12 : (gapStart + gapEnd) / 2);
    cuts.push(cut); prev = cut;
  }
  return toRanges(cuts, duration);
}

function toRanges(cuts, duration) {
  const end = duration + 0.6;   // let the last picture breathe after the last word
  const pts = [0, ...cuts, end];
  return pts.slice(0, -1).map((s, i) => ({ start: +s.toFixed(3), end: +pts[i + 1].toFixed(3) }));
}

/** Split a script into sentence-sized shots without any AI (fallback when no Claude key). */
export function splitSentences(script) {
  const shots = [];
  for (const para of script.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean)) {
    const sents = para.match(/[^.!?…]+[.!?…]+["”’)]*|[^.!?…]+$/g) || [para];
    sents.map(x => x.trim()).filter(Boolean).forEach((x, i, arr) =>
      shots.push({ narration: x, type: "scene", image_prompt: x, host_in_shot: false, pose: "neutral", label: "", motion: "push_in", paragraph_end: i === arr.length - 1 }));
  }
  shots.forEach((s, i) => s.id = i + 1);
  return shots;
}
