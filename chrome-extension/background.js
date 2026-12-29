/**
 * background.js — Manifest V3 Service Worker
 * Mengaktifkan Side Panel saat ikon ekstensi diklik di Chrome / Edge / Brave.
 */

chrome.runtime.onInstalled.addListener(async () => {
  try {
    await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  } catch (err) {
    console.warn("[Logbook 7H 63] setPanelBehavior warning:", err);
  }
});

// Fallback jika browser tidak otomatis memicu openPanelOnActionClick
chrome.action.onClicked.addListener(async (tab) => {
  try {
    if (tab?.windowId !== undefined) {
      await chrome.sidePanel.open({ windowId: tab.windowId });
    }
  } catch (err) {
    console.warn("[Logbook 7H 63] sidePanel.open fallback error:", err);
  }
});
