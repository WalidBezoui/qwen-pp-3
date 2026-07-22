/// <reference types="wxt" />
import { reconnectWebSocket, heartbeatInterval, ws, addWsMessageListener, removeWsMessageListener } from "../lib/ws";
import { getAllMatchPatterns } from "../lib/providers/registry";

function safeSendMessage(tabId: any, message: any) {
  const numericTabId = typeof tabId === "number" ? tabId : parseInt(tabId, 10);
  if (Number.isInteger(numericTabId) && numericTabId > 0) {
    chrome.tabs.sendMessage(numericTabId, message).catch(() => {});
  }
}

export default defineBackground(() => {
  chrome.runtime.onInstalled.addListener(() => {
    chrome.storage.local.set({ auto_send_enabled: true, brain_config: { auto_detect: true, default: "qwen" } });
  });
  chrome.storage.local.get(["auto_send_enabled", "brain_config"]).then((res) => {
    if (res.auto_send_enabled === undefined) {
      chrome.storage.local.set({ auto_send_enabled: true });
    }
    if (!res.brain_config) {
      chrome.storage.local.set({ brain_config: { auto_detect: true, default: "qwen" } });
    }
  });

  reconnectWebSocket();

  // Global listener for daemon messages — multi-brain aware
  addWsMessageListener((event) => {
    try {
      const data = JSON.parse(event.data);
      const forwardTypes = [
        "parsed_response",
        "parse_error",
        "tool_result",
        "tool_error",
        "final_answer",
        "run_state",
        "multi_part_ack",
        "inject_prompt",
        "run_created",
        "run_cancelled",
        "provider_mismatch",
        "rebind_ok",
        "rebind_denied",
        "tab_registered_ack",
        "heartbeat_ack",
      ];
      if (forwardTypes.includes(data.type)) {
        chrome.storage.local.get(["boundTabId", "boundProvider", "runId"]).then((stored) => {
          const boundTabId = stored?.boundTabId;
          const sentTabIds = new Set<number>();
          if (boundTabId && typeof boundTabId === "number") {
            safeSendMessage(boundTabId, { type: "daemon_message", payload: data });
            sentTabIds.add(boundTabId);
          }

          // Query all known provider origins
          const patterns = getAllMatchPatterns();
          // chrome.tabs.query with url pattern list — query each pattern
          const queryPromises = patterns.map(pat => new Promise<chrome.tabs.Tab[]>((resolve) => {
            chrome.tabs.query({ url: pat }, (tabs) => resolve(tabs || []));
          }));

          Promise.all(queryPromises).then(allResults => {
            const allTabs = allResults.flat();
            const seen = new Set<number>(sentTabIds);
            allTabs.forEach(tab => {
              if (tab.id && !seen.has(tab.id)) {
                safeSendMessage(tab.id, { type: "daemon_message", payload: data });
                seen.add(tab.id);
              }
            });
            // Also forward to active tab if not already
            chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
              const tabId = tabs[0]?.id;
              if (tabId && !seen.has(tabId)) {
                safeSendMessage(tabId, { type: "daemon_message", payload: data });
              }
            });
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
      const provider = msg.provider || "qwen";
      const origin = msg.origin || sender.tab?.url || "";
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: "create_run",
          provider: provider,
          origin: origin,
          task: msg.task || "",
          skill_prompt: msg.skill_prompt || "",
        }));
        const handler = (event: MessageEvent) => {
          try {
            const data = JSON.parse(event.data);
            if (data.type === "run_created" && data.run_id) {
              // Store provider-aware binding
              chrome.storage.local.set({
                boundTabId: sender.tab?.id,
                boundProvider: data.provider || provider,
                runId: data.run_id,
                nonce: data.nonce,
                provider: data.provider || provider,
              });
              // Also notify background of tab registration for mismatch guard
              if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({
                  type: "tab_registered",
                  run_id: data.run_id,
                  tab_id: sender.tab?.id,
                  provider: data.provider || provider,
                  origin: origin,
                }));
              }
              chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
                const tabId = tabs[0]?.id;
                if (tabId) {
                  safeSendMessage(tabId, {
                    type: "state_change",
                    armed: true,
                    runId: data.run_id,
                    nonce: data.nonce,
                    provider: data.provider || provider,
                  });
                }
              });
              sendResponse({
                runId: data.run_id,
                nonce: data.nonce,
                provider: data.provider || provider,
                boundTabId: sender.tab?.id,
              });
              removeWsMessageListener(handler);
            } else if (data.type === "provider_mismatch") {
              // Forward mismatch to sender tab directly
              safeSendMessage(sender.tab?.id, { type: "daemon_message", payload: data });
            }
          } catch (e) {}
        };
        addWsMessageListener(handler);
        return true;
      } else {
        sendResponse({ error: "Daemon not connected" });
      }
    }

    if (msg.type === "tab_registered") {
      const validTabId = sender.tab?.id;
      if (validTabId && Number.isInteger(validTabId)) {
        chrome.storage.local.set({ boundTabId: validTabId, runId: msg.runId, boundProvider: msg.provider || msg.boundProvider });
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({
            type: "tab_registered",
            run_id: msg.runId,
            tab_id: validTabId,
            provider: msg.provider,
            origin: msg.origin || sender.tab?.url,
          }));
        }
      }
    }

    if (msg.type === "rebind_run") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: "rebind_run",
          run_id: msg.runId,
          provider: msg.provider,
          tab_id: sender.tab?.id,
          consent: !!msg.consent,
        }));
      }
    }

    if (msg.type === "proceed_plan") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "proceed_plan", run_id: msg.runId || msg.run_id }));
      }
    }

    if (msg.type === "cancel_run") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "cancel_run", run_id: msg.runId }));
      }
      chrome.storage.local.set({ armed: false, provider: null, boundProvider: null });
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        const tabId = tabs[0]?.id;
        if (tabId) {
          safeSendMessage(tabId, { type: "state_change", armed: false });
        }
      });
    }

    if (msg.type === "manual_relay") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: "manual_relay",
          text: msg.responseText,
          run_id: msg.runId,
          provider: msg.provider || "qwen",
          origin: msg.origin || sender.tab?.url,
        }));
      }
    }

    if (msg.type === "response_observed") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: "response_observed",
          text: msg.text,
          run_id: msg.runId,
          provider: msg.provider || "qwen",
          origin: msg.origin || sender.tab?.url,
        }));
      }
    }

    if (msg.type === "doctor_report") {
      // Forward doctor report to daemon logs? Just store locally
      chrome.storage.local.set({ lastDoctorReport: msg.report });
    }
  });
});
