/// <reference types="wxt" />
import { reconnectWebSocket, heartbeatInterval, ws, addWsMessageListener, removeWsMessageListener } from "../lib/ws";

function safeSendMessage(tabId: any, message: any) {
  const numericTabId = typeof tabId === "number" ? tabId : parseInt(tabId, 10);
  if (Number.isInteger(numericTabId) && numericTabId > 0) {
    chrome.tabs.sendMessage(numericTabId, message).catch(() => {});
  }
}

export default defineBackground(() => {
  chrome.runtime.onInstalled.addListener(() => {
    chrome.storage.local.set({ auto_send_enabled: true });
  });
  chrome.storage.local.get("auto_send_enabled").then((res) => {
    if (res.auto_send_enabled === undefined) {
      chrome.storage.local.set({ auto_send_enabled: true });
    }
  });

  reconnectWebSocket();
  // Global listener for daemon messages (for parsing results, etc.)
  addWsMessageListener((event) => {
    try {
      const data = JSON.parse(event.data);
      if (["parsed_response", "parse_error", "tool_result", "tool_error", "final_answer", "run_state", "multi_part_ack"].includes(data.type)) {
        // Forward to the content script of bound tab, active tab, and all chat.qwen.ai tabs
        chrome.storage.local.get("boundTabId").then((stored) => {
          const boundTabId = stored?.boundTabId;
          const sentTabIds = new Set<number>();
          if (boundTabId && typeof boundTabId === "number") {
            safeSendMessage(boundTabId, { type: "daemon_message", payload: data });
            sentTabIds.add(boundTabId);
          }
          chrome.tabs.query({ url: "*://chat.qwen.ai/*" }, (tabs) => {
            tabs?.forEach((tab) => {
              if (tab.id && !sentTabIds.has(tab.id)) {
                safeSendMessage(tab.id, { type: "daemon_message", payload: data });
                sentTabIds.add(tab.id);
              }
            });
          });
          chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
            const tabId = tabs[0]?.id;
            if (tabId && !sentTabIds.has(tabId)) {
              safeSendMessage(tabId, { type: "daemon_message", payload: data });
            }
          });
        });
      }
    } catch (e) { /* ignore */ }
  });
  chrome.alarms.create("heartbeat", { periodInMinutes: 0.25 });
  chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === "heartbeat") heartbeatInterval();
  });

  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.type === "start_run") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "create_run" }));
        const handler = (event: MessageEvent) => {
          try {
            const data = JSON.parse(event.data);
            if (data.run_id) {
              chrome.storage.local.set({ boundTabId: sender.tab?.id, runId: data.run_id, nonce: data.nonce });
              chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
                const tabId = tabs[0]?.id;
                if (tabId) {
                  safeSendMessage(tabId, { type: "state_change", armed: true, runId: data.run_id, nonce: data.nonce });
                }
              });
              sendResponse({ runId: data.run_id, nonce: data.nonce });
              removeWsMessageListener(handler);
            }
          } catch (e) {}
        };
        addWsMessageListener(handler);
        return true; // keep channel open for async response
      } else {
        sendResponse({ error: "Daemon not connected" });
      }
    }

    if (msg.type === "tab_registered") {
      const validTabId = sender.tab?.id;
      if (validTabId && Number.isInteger(validTabId)) {
        chrome.storage.local.set({ boundTabId: validTabId, runId: msg.runId });
      }
    }

    if (msg.type === "cancel_run") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "cancel_run", run_id: msg.runId }));
      }
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        const tabId = tabs[0]?.id;
        if (tabId) {
          safeSendMessage(tabId, { type: "state_change", armed: false });
        }
      });
    }

    if (msg.type === "manual_relay") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "manual_relay", text: msg.responseText }));
      }
    }

    if (msg.type === "response_observed") {
      // Forward observed DOM text to daemon
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "response_observed", text: msg.text, run_id: msg.runId }));
      }
    }
  });
});