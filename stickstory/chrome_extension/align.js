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

// ------------------------------------------------------------------ editing pace ("nhịp dựng")
const strongEnd = t => /[.!?…]["”’)]*$/.test(t), softEnd = t => /[,;:—–-]["”’)]*$/.test(t);
const joinWords = ws => ws.map(w => String(w.text).trim()).filter(Boolean).join(" ").replace(/\s+([,.;:!?…%)”’])/g, "$1").replace(/([(“‘])\s+/g, "$1");

/**
 * Cut the voice into shots of about T seconds. Cuts only fall between two words, and prefer
 * the breaths and the ends of sentences near the target length.
 * words: [{text,start,end}] in order. Returns [{start,end,text}] covering 0 … duration+0.6.
 */
export function pace(words, T, duration) {
  words = (words || []).filter(w => w && w.end >= w.start && String(w.text).trim());
  const endAll = +(duration + 0.6).toFixed(3);
  if (!words.length) return [];
  T = Math.max(0.3, +T || 2);
  const chunks = []; let i = 0, cut = 0;
  while (i < words.length) {
    let best = -1, score = Infinity;
    for (let j = i; j < words.length; j++) {
      const last = j === words.length - 1;
      const next = last ? null : words[j + 1];
      const at = last ? endAll : (words[j].end + next.start) / 2, d = at - cut;
      if (j > i && d > (last ? 2.4 : 1.8) * T) break;
      const gap = last ? 1 : Math.max(0, next.start - words[j].end), txt = String(words[j].text);
      let sc = Math.abs(d - T) / T - Math.min(gap, 0.6) * 1.2 - (strongEnd(txt) ? 0.35 : softEnd(txt) ? 0.18 : 0);
      if (d < 0.55 * T && !last) sc += 2;
      if (!last && endAll - at < 0.6 * T) sc += 1.5;          // would leave a stub at the end
      if (sc < score) { score = sc; best = j; }
    }
    const last = best === words.length - 1;
    const end = last ? endAll : +((words[best].end + words[best + 1].start) / 2).toFixed(3);
    chunks.push({ start: +cut.toFixed(3), end, text: joinWords(words.slice(i, best + 1)) });
    cut = end; i = best + 1;
  }
  // a tiny last shot looks like a glitch: give it to the one before
  if (chunks.length > 1 && chunks.at(-1).end - chunks.at(-1).start < 0.5 * T) {
    const z = chunks.pop(), y = chunks.at(-1); y.end = z.end; y.text = (y.text + " " + z.text).trim();
  }
  return chunks;
}

/** No speech-to-text: lay the script's words over the speech parts of the voice (sentences snap to pauses). */
export function pseudoWords(script, a) {
  const sents = splitSentences(script); if (!sents.length) return [];
  const ranges = alignByPauses(sents, a);
  const speech = []; let t = a.speechStart; for (const p of a.pauses) { speech.push([t, p.start]); t = p.end; } speech.push([t, a.speechEnd]);
  const out = [];
  sents.forEach((s, k) => {
    const r = ranges[k], end = Math.min(r.end, a.speechEnd);
    let segs = speech.map(([x, y]) => [Math.max(x, r.start), Math.min(y, end)]).filter(([x, y]) => y - x > 0.01);
    if (!segs.length) segs = [[r.start, Math.max(r.start + 0.1, end)]];
    const L = segs.reduce((v, [x, y]) => v + y - x, 0);
    const toT = q => { for (const [x, y] of segs) { if (q <= y - x) return x + q; q -= y - x; } return segs.at(-1)[1]; };
    const ws = s.narration.split(/\s+/).filter(Boolean), wt = ws.map(w => letters(w) + 1), tot = wt.reduce((x, y) => x + y, 0);
    let c = 0;
    ws.forEach((w, n) => { const st = toT(L * c / tot); c += wt[n]; let en = toT(L * c / tot);
      // the last word of a segment ends where the speech ends, so the pause shows up as a gap
      out.push({ text: w, start: +st.toFixed(3), end: +Math.max(st + 0.02, en - 0.005).toFixed(3) }); });
  });
  return out;
}

/** 61.25 → "01:01.3" */
export const fmtTs = t => { t = Math.max(0, t); const m = Math.floor(t / 60), s = t - m * 60;
  return `${String(m).padStart(2, "0")}:${s.toFixed(1).padStart(4, "0")}`; };

const TS = String.raw`(?:(\d+):)?(\d{1,3}):(\d{1,2}(?:[.,]\d+)?)`;
const LINE = new RegExp(String.raw`^\s*\[\s*${TS}\s*[-–—>]+\s*${TS}\s*\]\s*(.*)$`);
const secs = (h, m, s) => (+h || 0) * 3600 + (+m) * 60 + parseFloat(String(s).replace(",", "."));
/** Lines "[00:00 - 00:02] text" → [{start,end,text}]; null when the text has no such line. Untimed lines join the line above. */
export function parseTimed(text) {
  const out = [];
  for (const raw of String(text).split(/\r?\n/)) {
    const m = raw.match(LINE);
    if (m) out.push({ start: secs(m[1], m[2], m[3]), end: secs(m[4], m[5], m[6]), text: m[7].trim() });
    else if (raw.trim() && out.length) out.at(-1).text = (out.at(-1).text + " " + raw.trim()).trim();
  }
  if (!out.length) return null;
  for (let k = 0; k < out.length; k++) {           // keep the cuts in order and without holes
    if (k) out[k].start = out[k - 1].end;
    if (!(out[k].end > out[k].start + 0.05)) out[k].end = out[k].start + 0.5;
  }
  out[0].start = 0;
  return out;
}
export const timedText = chunks => chunks.map(c => `[${fmtTs(c.start)} - ${fmtTs(c.end)}] ${c.text}`).join("\n");
