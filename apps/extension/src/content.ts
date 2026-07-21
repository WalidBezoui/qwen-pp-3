/// <reference types="wxt" />
import { QwenDomAdapter } from "./dom-adapter";

let adapter = new QwenDomAdapter();
let observerCleanup: (() => void) | null = null;
let armed = false;

function injectSidebar() {
  if (document.getElementById("qpp-sidebar-root")) return;
  const host = document.createElement("div");
  host.id = "qpp-sidebar-root";
  host.style.cssText = "position:fixed;top:0;right:0;width:320px;height:100vh;z-index:99999;background:#1a1a2e;border-left:1px solid #333;overflow:auto;";
  const shadow = host.attachShadow({ mode: "open" });
  const container = document.createElement("div");
  container.id = "qpp-app";
  shadow.appendChild(container);
  document.body.appendChild(host);
  // Note: in a full build, React would mount here via portal or shadow root
  // For this spike, we inject a basic HTML sidebar directly
  container.innerHTML = `
    <div style="font-family:system-ui,sans-serif;padding:1rem;color:#eee;">
      <h2>Qwen-PP</h2>
      <p>Interceptor: <strong id="qpp-interceptor-state">DISARMED</strong></p>
      <button id="qpp-start-run" style="padding:0.5rem 1rem;background:#2196f3;border:none;border-radius:4px;color:#fff;">Start Run</button>
      <button id="qpp-pause" style="margin-top:0.5rem;padding:0.4rem;background:#777;border:none;border-radius:4px;color:#fff;">Pause / Cancel</button>
      <div id="qpp-manual-panel" style="margin-top:0.5rem;border:1px solid #333;border-radius:4px;padding:0.5rem;font-size:0.8rem;display:none;">
        <p>Manual Relay</p>
        <textarea id="qpp-manual-paste" placeholder="Paste Qwen response..." style="width:100%;height:60px;background:#111;color:#eee;border:1px solid #444;border-radius:2px;"></textarea>
        <button id="qpp-manual-submit" style="margin-top:0.25rem;padding:0.25rem;background:#2196f3;border:none;border-radius:2px;color:#fff;">Submit</button>
      </div>
    </div>
  `;

  (document.getElementById("qpp-start-run") as HTMLButtonElement)?.addEventListener("click", () => {
    chrome.runtime.sendMessage({ type: "start_run" }).then((res: any) => {
      if (res?.runId) {
        armed = true;
        document.getElementById("qpp-interceptor-state")!.textContent = "ARMED";
        chrome.storage.local.set({ armed: true, runId: res.runId, boundTabId: chrome.runtime.id });
        // Arm interceptor
        armInterceptor(res.runId);
      }
    });
  });

  (document.getElementById("qpp-pause") as HTMLButtonElement)?.addEventListener("click", () => {
    chrome.runtime.sendMessage({ type: "cancel_run", runId: chrome.storage.local.get("runId").then(r => r.runId) });
    disarmInterceptor();
  });

  (document.getElementById("qpp-manual-submit") as HTMLButtonElement)?.addEventListener("click", () => {
    const text = (document.getElementById("qpp-manual-paste") as HTMLTextAreaElement)?.value ?? "";
    chrome.runtime.sendMessage({ type: "manual_relay", responseText: text });
  });
}

function armInterceptor(runId: string) {
  adapter = new QwenDomAdapter();
  observerCleanup = adapter.observeResponse((text) => {
    chrome.runtime.sendMessage({ type: "response_observed", text, runId });
  });
}

function disarmInterceptor() {
  armed = false;
  observerCleanup?.();
  observerCleanup = null;
  document.getElementById("qpp-interceptor-state")!.textContent = "DISARMED";
  chrome.storage.local.set({ armed: false });
}

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === "inject_sidebar") {
    injectSidebar();
  }
  if (msg.type === "state_change") {
    if (!msg.armed) disarmInterceptor();
  }
});

// Only inject sidebar when page is fully loaded
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => chrome.runtime.sendMessage({ type: "content_ready" }));
} else {
  chrome.runtime.sendMessage({ type: "content_ready" });
}
