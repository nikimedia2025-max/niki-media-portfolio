// StickStory: drives Google Flow (labs.google/fx/tools/flow) like a person would:
// types the prompt, optionally attaches the character picture, clicks Generate,
// waits for the new pictures and hands them back to the studio.
//
// Flow has no public API and its page can change. The script first tries to find the
// prompt box and the Generate button by itself; if that fails, "Dạy vị trí" in the
// studio lets you click them once and the positions are remembered.
(() => {
  if (window.__stickstoryFlow) return;
  window.__stickstoryFlow = true;

  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const visible = el => { if (!el) return false; const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 4 && r.height > 4 && s.visibility !== "hidden" && s.display !== "none"; };

  // ---------------------------------------------------------- remembered selectors
  async function saved() { return (await chrome.storage.local.get("flowSelectors")).flowSelectors || {}; }

  function cssPath(el) {
    if (el.id && !/\d{3,}/.test(el.id)) return "#" + CSS.escape(el.id);
    const parts = [];
    for (let n = el; n && n.nodeType === 1 && n !== document.body; n = n.parentElement) {
      for (const a of ["data-testid", "aria-label", "name", "placeholder"]) {
        const v = n.getAttribute(a);
        if (v && document.querySelectorAll(`${n.localName}[${a}="${CSS.escape(v)}"]`).length === 1) {
          parts.unshift(`${n.localName}[${a}="${CSS.escape(v)}"]`); return parts.join(" > ");
        }
      }
      let i = 1; for (let s = n.previousElementSibling; s; s = s.previousElementSibling) if (s.localName === n.localName) i++;
      parts.unshift(`${n.localName}:nth-of-type(${i})`);
    }
    return "body > " + parts.join(" > ");
  }

  // ---------------------------------------------------------- finding things
  async function promptBox() {
    const s = await saved();
    if (s.prompt) { const el = document.querySelector(s.prompt); if (visible(el)) return el; }
    const cands = [...document.querySelectorAll('textarea, [contenteditable="true"], [role="textbox"]')].filter(visible);
    cands.sort((a, b) => b.getBoundingClientRect().width * b.getBoundingClientRect().height - a.getBoundingClientRect().width * a.getBoundingClientRect().height);
    return cands[0] || null;
  }

  const GEN = /(generate|create|send|submit|tạo|gửi|arrow_forward|arrow_upward|spark)/i;
  async function generateButton(box) {
    const s = await saved();
    if (s.button) { const el = document.querySelector(s.button); if (visible(el)) return el; }
    const btns = [...document.querySelectorAll("button, [role=button]")].filter(b => visible(b) && !b.disabled && b.getAttribute("aria-disabled") !== "true");
    const label = b => [b.getAttribute("aria-label"), b.title, b.textContent].join(" ");
    const named = btns.filter(b => GEN.test(label(b)));
    if (!box) return named[0] || null;
    const br = box.getBoundingClientRect();
    const dist = b => { const r = b.getBoundingClientRect(); return Math.hypot(r.left - br.right, r.top - br.bottom); };
    named.sort((a, b) => dist(a) - dist(b));
    return named[0] || null;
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
    let input = s.file ? document.querySelector(s.file) : null;
    if (!input) input = [...document.querySelectorAll('input[type="file"]')].find(i => !i.accept || /image/.test(i.accept));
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

  const bigImages = () => [...document.querySelectorAll("img")].filter(i => i.complete && i.naturalWidth >= 400 && i.naturalHeight >= 220 && visible(i));

  async function toData(img) {
    const src = img.currentSrc || img.src;
    if (src.startsWith("data:")) return { data: src };
    if (src.startsWith("blob:")) {
      const b = await (await fetch(src)).blob();
      return { data: await new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(b); }) };
    }
    return { url: src };   // the studio downloads it (extension has the host permission)
  }

  // ---------------------------------------------------------- one generation
  async function generate({ prompt, refs = [], timeoutMs = 240000 }) {
    const box = await promptBox();
    if (!box) throw new Error("Không tìm thấy ô nhập prompt trên Flow. Mở một project Flow ở chế độ tạo hình ảnh, hoặc dùng “Dạy vị trí”.");
    const before = new Set(bigImages().map(i => i.currentSrc || i.src));
    let attached = false;
    if (refs.length) attached = await attach(refs);
    setText(box, prompt);
    await sleep(600);
    const btn = await generateButton(box);
    if (btn) btn.click();
    else box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true }));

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
      const over = e => { if (last) last.style.outline = ""; last = e.target; last.style.outline = "3px solid #ff3b30"; };
      const done = v => { document.removeEventListener("mouseover", over, true); document.removeEventListener("click", click, true);
        document.removeEventListener("keydown", key, true); if (last) last.style.outline = ""; tip.remove(); resolve(v); };
      const click = e => { e.preventDefault(); e.stopPropagation(); done(cssPath(e.target.closest("button,[role=button],textarea,[contenteditable],input,label") || e.target)); };
      const key = e => { if (e.key === "Escape") done(null); };
      document.addEventListener("mouseover", over, true);
      document.addEventListener("click", click, true);
      document.addEventListener("keydown", key, true);
    });
  }
  async function calibrate() {
    const s = await saved();
    const p = await pick("StickStory: bấm vào Ô NHẬP PROMPT của Flow"); if (p) s.prompt = p;
    const b = await pick("StickStory: bấm vào NÚT TẠO (Generate)"); if (b) s.button = b;
    await chrome.storage.local.set({ flowSelectors: s });
    return s;
  }

  // ---------------------------------------------------------- messages from the studio
  chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    if (!msg || !String(msg.type).startsWith("flow-")) return;
    (async () => {
      try {
        if (msg.type === "flow-ping") return reply({ ok: true, ready: !!(await promptBox()), url: location.href });
        if (msg.type === "flow-calibrate") return reply({ ok: true, selectors: await calibrate() });
        if (msg.type === "flow-generate") return reply({ ok: true, ...(await generate(msg)) });
        reply({ ok: false, error: "unknown message" });
      } catch (e) { reply({ ok: false, error: e.message || String(e) }); }
    })();
    return true;
  });
})();
