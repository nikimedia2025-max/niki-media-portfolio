// The studio lives in Chrome's side panel, on the right of the Google Flow tab.
const panelOnClick = () => chrome.sidePanel?.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
chrome.runtime.onInstalled.addListener(panelOnClick);
chrome.runtime.onStartup.addListener(panelOnClick);
panelOnClick();

// ---------------------------------------------------------------- real input for the Flow tab
// Flow ignores clicks made by page scripts, so typing the prompt and pressing → go through Chrome's
// debugger protocol, which delivers them like a real mouse and keyboard (Chrome shows a notice bar meanwhile).
const attached = new Set();
chrome.debugger.onDetach.addListener(src => attached.delete(src.tabId));
async function attach(tabId) {
  if (attached.has(tabId)) return;
  await chrome.debugger.attach({ tabId }, "1.3");
  attached.add(tabId);
}
const cdp = (tabId, method, params) => chrome.debugger.sendCommand({ tabId }, method, params);
const KEYS = {
  Enter: { key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 },
  Delete: { key: "Delete", code: "Delete", windowsVirtualKeyCode: 46 },
  selectAll: { key: "a", code: "KeyA", windowsVirtualKeyCode: 65, commands: ["selectAll"] },
};
async function realInput(tabId, msg) {
  await attach(tabId);
  if (msg.type === "ss-click") {
    const p = { x: msg.x, y: msg.y, button: "left", clickCount: 1, pointerType: "mouse" };
    await cdp(tabId, "Input.dispatchMouseEvent", { type: "mouseMoved", x: msg.x, y: msg.y });
    await cdp(tabId, "Input.dispatchMouseEvent", { type: "mousePressed", ...p });
    await cdp(tabId, "Input.dispatchMouseEvent", { type: "mouseReleased", ...p });
  } else if (msg.type === "ss-key") {
    const k = KEYS[msg.key]; if (!k) throw new Error("unknown key");
    const { commands, ...base } = k;
    await cdp(tabId, "Input.dispatchKeyEvent", { type: "rawKeyDown", ...base, ...(commands ? { commands } : {}) });
    await cdp(tabId, "Input.dispatchKeyEvent", { type: "keyUp", ...base });
  } else if (msg.type === "ss-type") {
    await cdp(tabId, "Input.insertText", { text: msg.text });
  } else if (msg.type === "ss-detach") {
    if (attached.has(tabId)) await chrome.debugger.detach({ tabId }).catch(() => {});
    attached.delete(tabId);
  }
  return true;
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  const t = msg?.type;
  // the "StickStory" tab on the Flow page opens the panel in that window
  if (t === "ss-open-panel" && sender.tab) {
    chrome.sidePanel.open({ windowId: sender.tab.windowId }).then(() => reply(true), e => reply(String(e?.message || e)));
    return true;
  }
  if (["ss-click", "ss-key", "ss-type", "ss-detach"].includes(t)) {
    const tabId = sender.tab?.id ?? msg.tabId;
    if (tabId == null) return;
    realInput(tabId, msg).then(reply, e => reply({ error: String(e?.message || e) }));
    return true;
  }
  // timer for the Flow helper while its tab is hidden (hidden tabs get throttled timers)
  if (t === "ss-sleep") {
    setTimeout(() => reply(true), Math.min(+msg.ms || 0, 60000));
    return true;
  }
});
