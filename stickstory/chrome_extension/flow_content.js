// StickStory: drives Google Flow (labs.google/fx/tools/flow) like a person would:
// types the prompt, optionally attaches the character picture, clicks Generate,
// waits for the new pictures and hands them back to the studio.
//
// Flow has no public API and its page can change. The script first tries to find the
// prompt box and the Generate button by itself; if that fails, "Dạy vị trí" in the
// studio lets you click them once and the positions are remembered.
(() => {
  // A reloaded extension leaves an orphaned copy behind; replace it instead of returning early.
  try { window.__stickstoryFlowOff?.(); } catch {}

  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const visible = el => { if (!el) return false; const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 4 && r.height > 4 && s.visibility !== "hidden" && s.display !== "none"; };

  // querySelectorAll that also looks inside open shadow roots (Flow uses web components in places)
  function deepAll(sel, root = document) {
    const out = [...root.querySelectorAll(sel)];
    for (const el of root.querySelectorAll("*")) if (el.shadowRoot) out.push(...deepAll(sel, el.shadowRoot));
    return out;
  }
  const deepOne = sel => { try { return document.querySelector(sel) || deepAll(sel)[0] || null; } catch { return null; } };

  // ---------------------------------------------------------- remembered selectors
  async function saved() { return (await chrome.storage.local.get("flowSelectors")).flowSelectors || {}; }

  function cssPath(el) {
    if (el.id && !/\d{3,}/.test(el.id)) return "#" + CSS.escape(el.id);
    const parts = [];
    let n = el;
    for (; n && n.nodeType === 1 && n !== document.body; n = n.parentElement) {
      for (const a of ["data-testid", "aria-label", "name", "placeholder"]) {
        const v = n.getAttribute(a);
        if (v && document.querySelectorAll(`${n.localName}[${a}="${CSS.escape(v)}"]`).length === 1) {
          parts.unshift(`${n.localName}[${a}="${CSS.escape(v)}"]`); return parts.join(" > ");
        }
      }
      let i = 1; for (let s = n.previousElementSibling; s; s = s.previousElementSibling) if (s.localName === n.localName) i++;
      parts.unshift(`${n.localName}:nth-of-type(${i})`);
    }
    return (n === document.body ? "body > " : "") + parts.join(" > ");   // inside a shadow root: path from that root
  }

  // ---------------------------------------------------------- finding things
  async function promptBox() {
    const s = await saved();
    if (s.prompt) { const el = deepOne(s.prompt); if (visible(el) && el.matches('textarea, input, [contenteditable], [contenteditable] *, [role="textbox"]')) return el.closest?.("[contenteditable]") || el; }
    const cands = deepAll('textarea, [contenteditable="true"], [contenteditable="plaintext-only"], [role="textbox"]').filter(visible);
    cands.sort((a, b) => b.getBoundingClientRect().width * b.getBoundingClientRect().height - a.getBoundingClientRect().width * a.getBoundingClientRect().height);
    return cands[0] || null;
  }

  // The send button of Flow's composer is a round "→" icon next to a ✦ mode toggle, a ⚙ settings button and a "+".
  const GEN = /(arrow_forward|arrow_upward|send|submit|generate|create|tạo|gửi|run)/i;
  const NOT = /(spark|setting|cài đặt|tune|add|thêm|attach|close|đóng|clear|xoá|xóa|mode|chế độ|menu|more|help|trợ giúp|panel|expand|collapse|thu gọn|upload|tải|model|voice|mic)/i;
  const label = b => [b.getAttribute("aria-label"), b.getAttribute("title"), b.getAttribute("data-tooltip"), b.textContent].filter(Boolean).join(" ").trim();
  const enabled = b => !b.disabled && b.getAttribute("aria-disabled") !== "true";

  // the smallest ancestor of the prompt box that also holds the composer's buttons
  function composer(box) {
    for (let n = box; n && n !== document.body; n = n.parentElement || n.getRootNode()?.host) {
      const bs = deepAll("button, [role=button]", n).filter(visible);
      if (bs.length >= 2 && n.getBoundingClientRect().height < innerHeight * 0.7) return n;
    }
    return document;
  }
  async function generateButton(box, any = false) {
    const s = await saved();
    if (s.button) { const el = deepOne(s.button); if (visible(el) && el.matches("button, [role=button], button *") && (any || enabled(el.closest("button,[role=button]") || el))) return el.closest("button,[role=button]") || el; }
    const root = box ? composer(box) : document;
    const btns = deepAll("button, [role=button]", root).filter(b => visible(b) && (any || enabled(b)) && !(box && box.contains(b)));
    const named = btns.filter(b => GEN.test(label(b)) && !NOT.test(label(b)));
    if (named.length) return named.at(-1);
    // no usable name: the send button is the right-most one on the bottom row of the composer
    const free = btns.filter(b => !NOT.test(label(b)));
    free.sort((a, b) => { const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect(); return (rb.bottom - ra.bottom) > 8 ? 1 : (ra.bottom - rb.bottom) > 8 ? -1 : rb.right - ra.right; });
    return free[0] || null;
  }
  // a real-looking click: some buttons listen to pointer events, not only "click"
  function press(el) {
    const r = el.getBoundingClientRect(), o = { bubbles: true, cancelable: true, composed: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, pointerId: 1, pointerType: "mouse", isPrimary: true };
    el.dispatchEvent(new PointerEvent("pointerover", o)); el.dispatchEvent(new PointerEvent("pointerdown", o)); el.dispatchEvent(new MouseEvent("mousedown", o));
    el.focus?.();
    el.dispatchEvent(new PointerEvent("pointerup", o)); el.dispatchEvent(new MouseEvent("mouseup", o)); el.click();
  }
  const boxText = el => (el.value ?? el.textContent ?? "").trim();
  const busy = () => deepAll("[role=progressbar], progress").filter(visible).length + (document.body.innerText.match(/\b\d{1,3}\s?%/g) || []).length;

  /** Clicks Generate and waits until Flow has visibly accepted the prompt. */
  async function submit(box, prompt, beforeImgs) {
    const busy0 = busy();
    const started = () => boxText(box) !== prompt.trim() || busy() > busy0 || bigImages().some(i => !beforeImgs.has(i.currentSrc || i.src));
    const attempts = [
      async () => { // the button: wait until Flow enables it
        let btn = null; for (let i = 0; i < 20 && !(btn = await generateButton(box)); i++) await sleep(250);
        if (!btn) btn = await generateButton(box, true);
        if (btn) press(btn); return !!btn; },
      async () => { box.focus(); for (const t of ["keydown", "keypress", "keyup"]) box.dispatchEvent(new KeyboardEvent(t, { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true, composed: true })); return true; },
      async () => { box.focus(); box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, ctrlKey: true, metaKey: true, bubbles: true, cancelable: true, composed: true })); return true; },
    ];
    for (const go of attempts) {
      if (!(await go())) continue;
      for (let i = 0; i < 16; i++) { await sleep(250); if (started()) return true; }
    }
    return false;
  }

  function setText(el, text) {
    el.focus();
    if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") {
      const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, "value").set.call(el, text);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    } else {
      document.execCommand("selectAll", false, null);
      document.execCommand("insertText", false, text);
      el.dispatchEvent(new InputEvent("input", { bubbles: true, data: text }));
    }
  }

  async function attach(refs) {
    // Flow's "add image / ingredient" control is a file input; we hand it the character picture.
    const s = await saved();
    let input = s.file ? deepOne(s.file) : null;
    if (!input) input = deepAll('input[type="file"]').find(i => !i.accept || /image/.test(i.accept));
    if (!input) return false;
    const dt = new DataTransfer();
    for (const [i, url] of refs.entries()) {
      const blob = await (await fetch(url)).blob();
      dt.items.add(new File([blob], `character_${i + 1}.png`, { type: blob.type || "image/png" }));
    }
    input.files = dt.files;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    await sleep(2500);
    return true;
  }

  const bigImages = () => deepAll("img").filter(i => i.complete && i.naturalWidth >= 256 && i.naturalHeight >= 144 && i.getBoundingClientRect().width >= 120 && visible(i));

  async function toData(img) {
    const src = img.currentSrc || img.src;
    if (src.startsWith("data:")) return { data: src };
    const full = /googleusercontent\.com|ggpht\.com/.test(src) && /=[swh]\d+[^/]*$/.test(src) ? src.replace(/=[swh]\d+[^/]*$/, "=s0") : null;
    if (full) try { const r = await fetch(full, { credentials: "include" }); if (r.ok) { const b = await r.blob();
      return { data: await new Promise(res => { const f = new FileReader(); f.onload = () => res(f.result); f.readAsDataURL(b); }), url: full }; } } catch {}
    // try to read it here first (same site as Flow), so the studio needs no access to the image server
    try { const r = await fetch(src, { credentials: "include" }); if (r.ok) { const b = await r.blob();
      return { data: await new Promise(res => { const f = new FileReader(); f.onload = () => res(f.result); f.readAsDataURL(b); }), url: src }; } } catch {}
    if (src.startsWith("blob:")) {
      const b = await (await fetch(src)).blob();
      return { data: await new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(b); }) };
    }
    return { url: src };   // the studio downloads it (extension has the host permission)
  }

  // ---------------------------------------------------------- choosing model and frame (Nano Banana, 16:9) by itself
  const CLICKABLE = 'button,[role=button],[role=option],[role=menuitem],[role=menuitemradio],[role=menuitemcheckbox],[role=radio],[role=tab],[role=combobox],[role=switch],[aria-haspopup],li,label,mat-option';
  const txt = el => ((el.innerText || el.textContent || "") + " " + (el.getAttribute("aria-label") || "")).replace(/\s+/g, " ").trim();
  const clickables = () => deepAll(CLICKABLE).filter(visible);
  const reEsc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function findByText(re, fresh, not) {
    let c = clickables().filter(el => re.test(txt(el)) && !(not && not.test(txt(el))));
    if (fresh) c = c.filter(el => !fresh.has(el));
    c.sort((a, b) => txt(a).length - txt(b).length);   // the most specific element
    return c[0] || null;
  }
  const isOn = el => [el, el.closest("[aria-selected],[aria-checked],[aria-pressed]")].some(n => n && ["true"].includes(n.getAttribute("aria-selected") || n.getAttribute("aria-checked") || n.getAttribute("aria-pressed")));
  async function choose(re, fresh, triggerRe) {
    let el = findByText(re, fresh);
    if (!el && triggerRe) {             // the value sits behind a dropdown inside the settings popup
      const trig = findByText(triggerRe, fresh);
      if (trig) { const f2 = new Set(clickables()); press(trig); await sleep(700); el = findByText(re, f2) || findByText(re, fresh); }
    }
    if (!el) return false;
    if (!isOn(el)) { press(el); await sleep(600); }
    return true;
  }
  const escape = () => { for (const t of [document.activeElement, document.body]) t?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true, composed: true })); };

  async function setup({ model = "Nano Banana", ratio = "16:9" } = {}) {
    const box = await promptBox();
    if (!box) throw new Error("Không thấy ô nhập prompt trên Flow.");
    const modelRe = new RegExp(reEsc(model.trim()).replace(/\s+/g, "\\s*"), "i");
    const ratioRe = new RegExp("(^|\\D)" + reEsc(ratio).replace(":", "\\s*:\\s*") + "(\\D|$)");
    const comp = composer(box), state = () => txt(comp);
    let okM = modelRe.test(state()), okR = ratioRe.test(state());
    if (okM && okR) return { model: true, ratio: true, already: true };
    // buttons in the composer that open the generation settings (⚙, or a chip showing the model / frame)
    const openers = deepAll("button,[role=button],[aria-haspopup]", comp).filter(visible).filter(b => !b.contains(box) && !box.contains(b))
      .filter(b => /setting|cài đặt|tune|tuỳ chọn|tùy chọn|option|cấu hình|banana|imagen|veo|gemini|model|mô hình|\d+\s*:\s*\d+|tỷ lệ|tỉ lệ|aspect/i.test(txt(b) + " " + (b.querySelector("i,mat-icon,.material-icons,.material-symbols-outlined")?.textContent || "")));
    openers.sort((a, b) => /banana|imagen|model|mô hình|\d+:\d+/i.test(txt(b)) - /banana|imagen|model|mô hình|\d+:\d+/i.test(txt(a)));
    for (const op of openers.slice(0, 3)) {
      const fresh = new Set(clickables());
      press(op); await sleep(800);
      if (!okM) okM = await choose(modelRe, fresh, /imagen|banana|veo|gemini|model|mô hình/i);
      if (!okR) okR = await choose(ratioRe, fresh, /\d+\s*:\s*\d+|tỷ lệ|tỉ lệ|aspect|khung|ratio|landscape|ngang/i);
      escape(); await sleep(400);
      if (okM && okR) break;
    }
    box.focus();
    return { model: okM || modelRe.test(state()), ratio: okR || ratioRe.test(state()) };
  }

  async function newProject() {
    if (await promptBox()) return { ready: true };
    const btn = findByText(/new project|dự án mới|tạo dự án|create project|bắt đầu|start creating|^\s*\+?\s*(mới|new)\s*$/i, null, /delete|xoá|xóa|trash|thùng rác/i);
    if (!btn) return { ready: false };
    press(btn);
    for (let i = 0; i < 40; i++) { await sleep(500); if (await promptBox()) return { ready: true, url: location.href }; }
    return { ready: false };
  }

  // ---------------------------------------------------------- one generation
  async function generate({ prompt, refs = [], timeoutMs = 240000 }) {
    const box = await promptBox();
    if (!box) throw new Error("Không tìm thấy ô nhập prompt trên Flow. Mở một project Flow ở chế độ tạo hình ảnh, hoặc dùng “Dạy vị trí”.");
    const before = new Set(bigImages().map(i => i.currentSrc || i.src));
    let attached = false;
    if (refs.length) attached = await attach(refs);
    setText(box, prompt);
    await sleep(500);
    if (!(await submit(box, prompt, before)))
      throw new Error("Đã điền prompt nhưng Flow không bắt đầu tạo. Bấm “Dạy vị trí” và chỉ đúng nút → (Tạo) của Flow, rồi chạy lại.");

    const t0 = Date.now();
    let found = [], stableSince = 0;
    while (Date.now() - t0 < timeoutMs) {
      await sleep(1500);
      const now = bigImages().filter(i => !before.has(i.currentSrc || i.src));
      if (now.length && now.length === found.length) {
        if (!stableSince) stableSince = Date.now();
        if (Date.now() - stableSince > 3500) break;
      } else { stableSince = 0; found = now; }
    }
    if (!found.length) throw new Error("Flow chưa trả hình sau " + Math.round(timeoutMs / 1000) + " giây (hết lượt, lỗi chính sách, hoặc trang đã đổi giao diện).");
    const images = [];
    for (const img of found.slice(0, 4)) images.push(await toData(img));
    return { images, attached };
  }

  // ---------------------------------------------------------- calibration (click to teach)
  function pick(message) {
    return new Promise(resolve => {
      const tip = document.createElement("div");
      tip.textContent = message + " (Esc để bỏ qua)";
      Object.assign(tip.style, { position: "fixed", zIndex: 2147483647, top: "12px", left: "50%", transform: "translateX(-50%)",
        background: "#ffd23f", color: "#111", font: "600 16px system-ui", padding: "12px 18px", border: "3px solid #111", borderRadius: "10px" });
      document.body.appendChild(tip);
      let last = null;
      const target = e => { const t = e.composedPath()[0]; return t && t.nodeType === 1 ? t : e.target; };
      const block = e => { e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation(); };
      // pointer events also reach a disabled button (Flow's → stays disabled while the prompt box is empty); click does not
      const over = e => { if (last) last.style.outline = ""; last = target(e); last.style.outline = "3px solid #ff3b30"; };
      const down = e => { block(e); const t = target(e);
        done(cssPath(t.closest("button,[role=button],textarea,[contenteditable],input,label") || t)); };
      const key = e => { if (e.key === "Escape") done(null); };
      const evs = [["pointerover", over], ["pointerdown", down], ["mousedown", block], ["mouseup", block], ["pointerup", block], ["click", block], ["keydown", key]];
      const done = v => { if (last) last.style.outline = ""; tip.remove();
        // keep swallowing the rest of this click for a moment so Flow does not react to it
        setTimeout(() => evs.forEach(([t, f]) => document.removeEventListener(t, f, true)), 400);
        evs.forEach(([t, f]) => t === "pointerover" || t === "pointerdown" || t === "keydown" ? document.removeEventListener(t, f, true) : 0);
        resolve(v); };
      evs.forEach(([t, f]) => document.addEventListener(t, f, true));
    });
  }
  async function calibrate() {
    const s = await saved();
    const p = await pick("StickStory: bấm vào Ô NHẬP PROMPT của Flow"); if (p) s.prompt = p;
    await sleep(600);
    const b = await pick("StickStory: bấm vào NÚT TẠO (nút mũi tên →)"); if (b) s.button = b;
    await chrome.storage.local.set({ flowSelectors: s });
    return s;
  }

  // ---------------------------------------------------------- messages from the studio
  const onMsg = (msg, _sender, reply) => {
    if (!msg || !String(msg.type).startsWith("flow-")) return;
    (async () => {
      try {
        if (msg.type === "flow-ping") { const box = await promptBox();
          return reply({ ok: true, ready: !!box, url: location.href, button: !!(await generateButton(box, true)), signedOut: /accounts\.google|sign in|đăng nhập/i.test(document.title) }); }
        if (msg.type === "flow-setup") return reply({ ok: true, ...(await setup(msg)) });
        if (msg.type === "flow-newproject") return reply({ ok: true, ...(await newProject()) });
        if (msg.type === "flow-calibrate") return reply({ ok: true, selectors: await calibrate() });
        if (msg.type === "flow-generate") return reply({ ok: true, ...(await generate(msg)) });
        reply({ ok: false, error: "unknown message" });
      } catch (e) { reply({ ok: false, error: e.message || String(e) }); }
    })();
    return true;
  };
  chrome.runtime.onMessage.addListener(onMsg);
  window.__stickstoryFlowOff = () => chrome.runtime.onMessage.removeListener(onMsg);
})();
