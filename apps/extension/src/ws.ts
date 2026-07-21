export let ws: WebSocket | null = null;
export let reconnectTimer: number | null = null;

export function reconnectWebSocket() {
  if (ws && ws.readyState === WebSocket.OPEN) return;
  try {
    ws = new WebSocket("ws://127.0.0.1:8765/ws");
    ws.onopen = () => {
      ws?.send(JSON.stringify({ token: "temp" }));
    };
    ws.onerror = () => scheduleReconnect();
    ws.onclose = () => scheduleReconnect();
  } catch {
    scheduleReconnect();
  }
}

function scheduleReconnect() {
  if (reconnectTimer) clearTimeout(reconnectTimer);
  reconnectTimer = window.setTimeout(() => reconnectWebSocket(), 5000);
}

export function heartbeatInterval() {
  chrome.storage.local.get(["runId", "sessionNonce"]).then((data) => {
    if (data.runId) {
      ws?.send(JSON.stringify({ type: "heartbeat", runId: data.runId }));
    }
  });
}
