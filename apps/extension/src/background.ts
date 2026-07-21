/// <reference types="wxt" />
import { reconnectWebSocket, heartbeatInterval } from "./ws";

export default defineBackground(() => {
  reconnectWebSocket();
  chrome.alarms.create("heartbeat", { periodInMinutes: 0.25 });
  chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === "heartbeat") heartbeatInterval();
  });
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.type === "tab_registered") {
      chrome.storage.local.set({ boundTabId: sender.tab?.id, runId: msg.runId });
    }
  });
});
