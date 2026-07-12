const openPanelForTab = async (tab) => {
  if (!tab?.id) return;
  await chrome.sidePanel.setOptions({ tabId: tab.id, path: "sidepanel.html", enabled: true });
  await chrome.sidePanel.open({ tabId: tab.id });
};

chrome.runtime.onInstalled.addListener(async () => {
  await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
});

chrome.action.onClicked.addListener(openPanelForTab);
