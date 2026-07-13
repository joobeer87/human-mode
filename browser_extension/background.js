const rememberActiveOrigin = (tab) => {
  if (!tab?.id) return;
  try {
    const parsed = new URL(tab.url || "");
    if (["http:", "https:"].includes(parsed.protocol)) {
      chrome.storage.session.set({ humanModeActivePage: { tabId: tab.id, origin: parsed.origin } });
    }
  } catch { /* Keep only a sanitized http(s) origin when the browser provides one. */ }
};

chrome.action.onClicked.addListener((tab) => {
  if (!tab?.id) return;
  rememberActiveOrigin(tab);
  chrome.sidePanel.open({ tabId: tab.id }).catch((error) => console.error("Human Mode could not open its side panel.", error));
});
