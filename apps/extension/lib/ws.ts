export let ws: WebSocket | null = null;
export let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

type MessageHandler = (event: MessageEvent) => void;
const messageHandlers: Set<MessageHandler> = new Set();

export function addWsMessageListener(handler: MessageHandler) {
  messageHandlers.add(handler);
  ws?.addEventListener("message", handler);
}

export function removeWsMessageListener(handler: MessageHandler) {
  messageHandlers.delete(handler);
  ws?.removeEventListener("message", handler);
}

export function reconnectWebSocket() {
  if (ws && ws.readyState === WebSocket.OPEN) return;
  try {
    ws = new WebSocket("ws://127.0.0.1:8765/ws");
    ws.onopen = () => {
      // No token needed; local daemon accepts all connections
      console.log('WebSocket connected');
    };
    for (const h of messageHandlers) {
      ws.addEventListener("message", h);
    }
    ws.onerror = () => scheduleReconnect();
    ws.onclose = () => scheduleReconnect();
  } catch {
    scheduleReconnect();
  }
}

function scheduleReconnect() {
  if (reconnectTimer) clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(() => reconnectWebSocket(), 5000);
}

export function heartbeatInterval() {
  chrome.storage.local.get(["runId", "sessionNonce", "provider", "boundProvider"]).then((data: any) => {
    if (data.runId) {
      ws?.send(JSON.stringify({
        type: "heartbeat",
        runId: data.runId,
        run_id: data.runId,
        provider: data.provider || data.boundProvider || "qwen",
      }));
    }
  });
}