// The studio lives in Chrome's side panel, on the right of the Google Flow tab.
const panelOnClick = () => chrome.sidePanel?.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
chrome.runtime.onInstalled.addListener(panelOnClick);
chrome.runtime.onStartup.addListener(panelOnClick);
panelOnClick();

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  // the "StickStory" tab on the Flow page opens the panel in that window
  if (msg?.type === "ss-open-panel" && sender.tab) {
    chrome.sidePanel.open({ windowId: sender.tab.windowId }).then(() => reply(true), e => reply(String(e?.message || e)));
    return true;
  }
  // timer for the Flow helper while its tab is hidden (hidden tabs get throttled timers)
  if (msg?.type === "ss-sleep") {
    setTimeout(() => reply(true), Math.min(+msg.ms || 0, 60000));
    return true;
  }
});
