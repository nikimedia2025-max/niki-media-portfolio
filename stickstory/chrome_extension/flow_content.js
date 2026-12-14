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

  // Chrome slows timers in a hidden tab (Flow behind the studio) to once a minute after a while;
  // when hidden, the extension's service worker keeps time instead.
  const sleep = ms => document.hidden
    ? chrome.runtime.sendMessage({ type: "ss-sleep", ms }).catch(() => new Promise(r => setTimeout(r, ms)))
    : new Promise(r => setTimeout(r, ms));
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
    const cands = deepAll('textarea, [contenteditable="true"], [contenteditable="plaintext-only"], [role="textbox"]').filter(visible)
      .filter(el => !el.parentElement?.closest('[contenteditable="true"]'));       // the editor itself, not a node inside it
    const hint = el => [el.getAttribute("placeholder"), el.getAttribute("aria-placeholder"), el.getAttribute("aria-label"), el.dataset?.placeholder,
      el.closest("[data-placeholder]")?.getAttribute("data-placeholder")].filter(Boolean).join(" ");
    const score = el => (/describe|prompt|mô tả|nhập|shot|cảnh|ý tưởng|idea/i.test(hint(el)) ? 1e7 : 0) + el.getBoundingClientRect().width * el.getBoundingClientRect().height;
    cands.sort((a, b) => score(b) - score(a));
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

  // ---- real mouse / keyboard through the extension (Flow ignores script clicks)
  const isMac = /Mac/i.test(navigator.platform);
  const bg = msg => chrome.runtime.sendMessage(msg).catch(e => ({ error: String(e) }));
  const centre = el => { const r = el.getBoundingClientRect(); return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) }; };
  const realClick = async el => (await bg({ type: "ss-click", ...centre(el) })) === true;
  const realKey = async key => (await bg({ type: "ss-key", key })) === true;
  async function realType(box, text) {
    if (!(await realClick(box))) return false;
    await sleep(150);
    await realKey("selectAll"); await realKey("Delete"); await sleep(100);
    if ((await bg({ type: "ss-type", text })) !== true) return false;
    await sleep(300);
    return boxText(box).replace(/\s+/g, " ").includes(text.slice(0, 40).replace(/\s+/g, " ")) || !!boxText(box);
  }

  const mediaCount = comp => deepAll("img, video, canvas").filter(el => !comp.contains(el) && visible(el)).length;
  const emptyHint = () => /bắt đầu tạo|start creating|drop .*media|thả nội dung/i.test(document.body.innerText);

  /** Presses Generate and waits until Flow has visibly accepted the prompt. */
  async function submit(box, typed, beforeImgs) {
    const comp = composer(box);
    const busy0 = busy(), media0 = mediaCount(comp), empty0 = emptyHint();
    let btn = null, wasOn = false;
    const started = () => {
      const t = boxText(box);
      return (typed && t.length < typed.length * 0.5) || busy() > busy0 || mediaCount(comp) > media0 || (empty0 && !emptyHint())
        || bigImages().some(i => !beforeImgs.has(i.currentSrc || i.src))
        || (btn && !btn.isConnected) || (btn && wasOn && !enabled(btn) && t.length > 0);
    };
    const attempts = [
      async () => { // the → button, pressed with the real mouse, once Flow has enabled it
        for (let i = 0; i < 24 && !(btn = await generateButton(box)); i++) await sleep(250);
        btn ||= await generateButton(box, true); wasOn = !!btn && enabled(btn);
        return btn ? (await realClick(btn)) || (press(btn), true) : false; },
      async () => { await realClick(box); await sleep(100); return (await realKey("Enter")) || (box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, bubbles: true, composed: true })), true); },
      async () => { btn = await generateButton(box, true); wasOn = !!btn && enabled(btn); if (btn) press(btn); return !!btn; },
    ];
    for (const go of attempts) {
      if (!(await go())) continue;
      for (let i = 0; i < 20; i++) { await sleep(250); if (started()) return true; }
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
    // one picture at a time: works whether or not Flow's input accepts several files
    const files = [];
    for (const [i, url] of refs.entries()) {
      const blob = await (await fetch(url)).blob();
      files.push(new File([blob], `character_${i + 1}.png`, { type: blob.type || "image/png" }));
    }
    const batches = input.multiple ? [files] : files.map(f => [f]);
    for (const batch of batches) {
      const dt = new DataTransfer(); batch.forEach(f => dt.items.add(f));
      input.files = dt.files;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      await sleep(2500);
      if (!input.isConnected) input = deepAll('input[type="file"]').find(i => !i.accept || /image/.test(i.accept)) || input;
    }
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
    if (!(await realType(box, prompt))) setText(box, prompt);
    await sleep(500);
    const typed = boxText(box);
    if (!typed) throw new Error("Không điền được prompt vào ô nhập của Flow.");
    if (!(await submit(box, typed, before)))
      throw new Error("Đã điền prompt nhưng Flow không bắt đầu tạo. Kiểm tra thanh thông báo “đang gỡ lỗi” của Chrome có bị bấm Huỷ không, rồi chạy lại.");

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

  // ---------------------------------------------------------- messages from the studio
  const onMsg = (msg, _sender, reply) => {
    if (!msg || !String(msg.type).startsWith("flow-")) return;
    (async () => {
      try {
        if (msg.type === "flow-ping") { const box = await promptBox();
          return reply({ ok: true, ready: !!box, url: location.href, button: !!(await generateButton(box, true)), signedOut: /accounts\.google|sign in|đăng nhập/i.test(document.title) }); }
        if (msg.type === "flow-setup") return reply({ ok: true, ...(await setup(msg)) });
        if (msg.type === "flow-newproject") return reply({ ok: true, ...(await newProject()) });
        if (msg.type === "flow-generate") return reply({ ok: true, ...(await generate(msg)) });
        reply({ ok: false, error: "unknown message" });
      } catch (e) { reply({ ok: false, error: e.message || String(e) }); }
    })();
    return true;
  };
  chrome.runtime.onMessage.addListener(onMsg);

  // ---------------------------------------------------------- small "StickStory" tab on the right edge of Flow
  if (window.top === window && /flow/i.test(location.href + " " + document.title)) {
    document.getElementById("stickstory-launcher")?.remove();
    const host = document.createElement("div"); host.id = "stickstory-launcher";
    const root = host.attachShadow({ mode: "open" });
    root.innerHTML = `<style>
      button{all:unset;position:fixed;right:0;top:42%;z-index:2147483646;writing-mode:vertical-rl;transform:rotate(180deg);
        background:linear-gradient(180deg,#0a7a6c,#12a58a 50%,#4fd1b0);color:#fff;font:700 13px system-ui;padding:12px 7px;border:0;
        border-radius:0 12px 12px 0;cursor:pointer;box-shadow:0 4px 14px rgba(10,111,99,.4);opacity:.9}
      button:hover{opacity:1}</style><button title="Mở StickStory ở cạnh phải">▶ StickStory</button>`;
    root.querySelector("button").onclick = () => chrome.runtime.sendMessage({ type: "ss-open-panel" }).catch(() => {});
    (document.body || document.documentElement).appendChild(host);
  }
  window.__stickstoryFlowOff = () => chrome.runtime.onMessage.removeListener(onMsg);
})();
