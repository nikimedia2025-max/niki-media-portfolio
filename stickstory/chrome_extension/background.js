// Opens the studio in a tab when the toolbar icon is clicked.
chrome.action.onClicked.addListener(async () => {
  const url = chrome.runtime.getURL("studio.html");
  const [tab] = await chrome.tabs.query({ url });
  if (tab) {
    await chrome.tabs.update(tab.id, { active: true });
    await chrome.windows.update(tab.windowId, { focused: true });
  } else {
    await chrome.tabs.create({ url });
  }
});

// Timer for the Flow helper while its tab is hidden (hidden tabs get throttled timers).
chrome.runtime.onMessage.addListener((msg, _s, reply) => {
  if (msg?.type !== "ss-sleep") return;
  setTimeout(() => reply(true), Math.min(+msg.ms || 0, 60000));
  return true;
});
