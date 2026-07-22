/// <reference types="wxt" />
import { defineContentScript } from 'wxt/sandbox';
import { detectProviderFromUrl } from "../lib/providers/detector";
import { getProvider } from "../lib/providers/registry";
import { adapterFactory } from "../lib/dom-adapter/index";
import { DomAdapter } from "../lib/dom-adapter/base";
import { ProviderId } from "../lib/providers/types";
import { renderMarkdownToHtml } from "../lib/ui/markdown_renderer";
import { renderStepperView, PlanData } from "../lib/ui/stepper_view";

export default defineContentScript({
  matches: ['https://chat.qwen.ai/*', 'https://chat.deepseek.com/*', 'https://www.chat.deepseek.com/*'],
  runAt: 'document_idle',
  main() {
    let currentProviderId: ProviderId = detectProviderFromUrl(window.location.href);
    let adapter: DomAdapter = adapterFactory(currentProviderId);
    let observerCleanup: (() => void) | null = null;
    let armed = false;
    let currentRunId: string | null = null;
    let currentNonce: string | null = null;
    let currentProvider: ProviderId = currentProviderId;
    let shadowRoot: ShadowRoot | null = null;
    let showConversation = false;
    let turnCount = 0;
    let budgetCount = 20;
    let runStatus = "DISARMED";
    let isSidebarMinimized = false;
    let autoSendEnabled = true;
    let autoSendActiveForRun = true;
    let consecutiveParseErrors = 0;
    let autoSendTimer: any = null;
    let pendingAutoSend: (() => void) | null = null;
    let pendingChunksQueue: { chunks: string[], toolName: string, currentIdx: number } | null = null;
    let isTabVisible = document.visibilityState !== "hidden";
    let providerMismatchDetected: { expected: ProviderId, attempted: ProviderId } | null = null;

    function splitTextIntoChunks(text: string, maxLen = 3000): string[] {
      if (!text || text.length <= maxLen || text.length < 130) return [text];
      const chunks: string[] = [];
      let remaining = text;
      while (remaining.length > 0) {
        if (remaining.length <= maxLen) {
          chunks.push(remaining);
          break;
        }
        let splitIdx = remaining.lastIndexOf("\n", maxLen);
        if (splitIdx < maxLen * 0.4) {
          splitIdx = remaining.lastIndexOf(" ", maxLen);
          if (splitIdx < maxLen * 0.4) {
            splitIdx = maxLen;
          }
        }
        chunks.push(remaining.substring(0, splitIdx));
        remaining = remaining.substring(splitIdx).trimStart();
      }
      return chunks;
    }

    function sendNextChunk() {
      if (!pendingChunksQueue || !autoSendEnabled || !autoSendActiveForRun || !armed) return;
      const { chunks, toolName, currentIdx } = pendingChunksQueue;
      const total = chunks.length;
      const partNum = currentIdx + 1;
      const isFinalPart = partNum === total;

      let formattedPart = "";
      if (isFinalPart) {
        formattedPart = `[MULTI-PART TRANSMISSION: PART ${partNum} OF ${total} (${toolName}) - FINAL PART]\n` +
          `All ${total} parts of the payload have now been transmitted. You now have the complete payload.\n` +
          `Now proceed to analyze all parts combined and output your next tool call (or ALL DONE if finished) according to the QPP protocol.\n\n` +
          `${chunks[currentIdx]}\n--- END OF PART ${partNum}/${total} ---`;
      } else {
        formattedPart = `[MULTI-PART TRANSMISSION: PART ${partNum} OF ${total} (${toolName})]\n` +
          `NOTE: Due to length restrictions, this payload is split into ${total} parts.\n` +
          `CRITICAL INSTRUCTION: Do NOT execute tools or provide a final answer yet. Respond EXACTLY with the single line: "ACK PART ${partNum}/${total}" and wait for the remaining parts.\n\n` +
          `${chunks[currentIdx]}\n--- END OF PART ${partNum}/${total} ---`;
      }

      const lastToolEl = getEl("qpp-overlay-last-tool");
      if (lastToolEl) {
        lastToolEl.textContent = `Transmitting Chunk (${partNum}/${total} for ${toolName}):\n` + chunks[currentIdx].substring(0, 300) + (chunks[currentIdx].length > 300 ? "..." : "");
      }

      updateStatusUI("AWAITING_BRAIN");
      logAuditEvent("MULTI_PART_SEND", `Sending chunk ${partNum}/${total} (${chunks[currentIdx].length} chars) provider=${currentProvider}`);

      const attemptInjectChunk = (retries = 4) => {
        if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
        const success = adapter.injectPrompt(formattedPart);
        if (!success && retries > 0) {
          setTimeout(() => attemptInjectChunk(retries - 1), 250);
        } else if (success) {
          scheduleAutoSend(formattedPart);
        } else {
          stopAutoSend(`DOM contract failure: Failed to inject chunk ${partNum}/${total} (provider=${currentProvider})`);
        }
      };
      attemptInjectChunk();
    }

    function isContextValid(): boolean {
      try {
        return !!chrome?.runtime?.id;
      } catch {
        return false;
      }
    }

    function safeRuntimeSendMessage(msg: any): Promise<any> {
      if (!isContextValid()) return Promise.resolve(null);
      return new Promise((resolve) => {
        try {
          chrome.runtime.sendMessage(msg).then(resolve).catch(() => resolve(null));
        } catch {
          resolve(null);
        }
      });
    }

    function safeStorageSet(data: any): void {
      if (!isContextValid()) return;
      try {
        chrome.storage.local.set(data);
      } catch {}
    }

    function safeStorageGet(key: string): Promise<any> {
      if (!isContextValid()) return Promise.resolve({});
      return new Promise((resolve) => {
        try {
          chrome.storage.local.get(key).then(resolve).catch(() => resolve({}));
        } catch {
          resolve({});
        }
      });
    }

    function getEl(id: string): HTMLElement | null {
      return (shadowRoot?.getElementById(id) as HTMLElement) ?? document.getElementById(id);
    }

    function logAuditEvent(action: string, details?: string | number, delayMs?: number) {
      const entry = {
        timestamp: new Date().toISOString(),
        runId: currentRunId,
        provider: currentProvider,
        action,
        details: details ?? "",
        delayMs: delayMs ?? 0
      };
      console.info("[QPP Auto-Send Audit]", entry);
      safeStorageGet("auditLogs").then((res: any) => {
        const logs = Array.isArray(res?.auditLogs) ? res.auditLogs : [];
        logs.unshift(entry);
        if (logs.length > 150) logs.length = 150;
        safeStorageSet({ auditLogs: logs });
      });
    }

    function updateProviderBadge() {
      const badgeProvider1 = getEl("qpp-provider-badge");
      const badgeProvider2 = getEl("qpp-overlay-provider-badge");
      const provDef = getProvider(currentProvider);
      const text = provDef ? provDef.displayName : currentProvider;
      const bg = currentProvider === 'deepseek' ? '#0d7c66' : '#4a0d8a';
      if (badgeProvider1) { badgeProvider1.textContent = text; (badgeProvider1 as any).style.background = bg; }
      if (badgeProvider2) { badgeProvider2.textContent = `Provider: ${text}`; (badgeProvider2 as any).style.background = bg; }
      const mismatchEl = getEl("qpp-provider-mismatch");
      if (mismatchEl) {
        if (providerMismatchDetected) {
          mismatchEl.style.display = 'block';
          mismatchEl.textContent = `⚠️ PROVIDER MISMATCH: Run bound to ${providerMismatchDetected.expected} but this tab is ${providerMismatchDetected.attempted}. Rebind required.`;
        } else {
          mismatchEl.style.display = 'none';
        }
      }
    }

    function updateAutoSendUI() {
      const badge1 = getEl("qpp-overlay-auto-send-badge");
      const badge2 = getEl("qpp-sidebar-auto-send-badge");
      const btn1 = getEl("qpp-overlay-auto-send-toggle");
      const btn2 = getEl("qpp-sidebar-auto-send-toggle");
      const isActive = autoSendEnabled && autoSendActiveForRun && armed;
      const badgeText = isActive ? "AUTO-SEND ACTIVE" : "AUTO-SEND PAUSED";
      const badgeBg = isActive ? "#4caf50" : "#777";
      const btnText = isActive ? "Pause Auto-Send" : "Resume Auto-Send";
      const btnBg = isActive ? "#ff9800" : "#4caf50";
      if (badge1) { badge1.textContent = badgeText; (badge1 as any).style.background = badgeBg; }
      if (badge2) { badge2.textContent = badgeText; (badge2 as any).style.background = badgeBg; }
      if (btn1) { btn1.textContent = btnText; (btn1 as any).style.background = btnBg; }
      if (btn2) { btn2.textContent = btnText; (btn2 as any).style.background = btnBg; }
      updateProviderBadge();
    }

    function checkStopConditions(): string | null {
      if (adapter.findChallengeBanner()) return "Challenge detected (CAPTCHA)";
      if (adapter.findLoginWall()) return "Login wall detected";
      // Rate limit banners generic + provider specific
      const rateBanner = (adapter as any).findRateLimitBanner ? (adapter as any).findRateLimitBanner() : null;
      if (rateBanner && rateBanner.offsetWidth > 0 && rateBanner.offsetHeight > 0) {
        const errorText = rateBanner.innerText ?? "";
        if (/too many requests|rate limit|frequency exceeded|server busy|try again later|high traffic|busy now/i.test(errorText)) {
          return `Suspected rate limit detected in system banner (${currentProvider}): ${errorText.substring(0, 80)}`;
        }
      }
      // Also check generic system error els
      const systemErrorEl = document.querySelector(".ant-message-error, .ant-alert-error, [data-testid='toast-error'], .system-error-banner, .ds-toast-error") as HTMLElement | null;
      if (systemErrorEl && systemErrorEl.offsetWidth > 0 && systemErrorEl.offsetHeight > 0) {
        const errorText = systemErrorEl.innerText ?? "";
        if (/too many requests|rate limit|frequency exceeded|server busy|try again later/i.test(errorText)) {
          return `Rate limit in system banner (${currentProvider})`;
        }
      }
      if (consecutiveParseErrors >= 2) return "Repeated parse failure (2 consecutive errors)";
      if (turnCount >= budgetCount && budgetCount > 0) return "Budget exceeded";
      return null;
    }

    function stopAutoSend(reason: string) {
      if (!autoSendActiveForRun) return;
      autoSendActiveForRun = false;
      if (autoSendTimer) { clearTimeout(autoSendTimer); autoSendTimer = null; }
      pendingAutoSend = null;
      pendingChunksQueue = null;
      logAuditEvent("STOP_CONDITION", reason);
      updateAutoSendUI();
      const lastToolEl = getEl("qpp-overlay-last-tool");
      if (lastToolEl) {
        lastToolEl.textContent = `Auto-Send Stopped: ${reason}\nFallback to manual relay enabled. Provider: ${currentProvider}`;
      }
      const manualPanel1 = getEl("qpp-manual-panel");
      const manualPanel2 = getEl("qpp-overlay-manual-panel");
      if (manualPanel1) manualPanel1.style.display = "block";
      if (manualPanel2) manualPanel2.style.display = "block";
    }

    function scheduleAutoSend(promptText: string) {
      if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
      const stopReason = checkStopConditions();
      if (stopReason) {
        stopAutoSend(stopReason);
        return;
      }
      if (autoSendTimer) clearTimeout(autoSendTimer);
      // Provider-aware delay
      const provDef = getProvider(currentProvider);
      const minDelay = provDef?.autoSendDefaults?.minDelayMs ?? 3000;
      const maxDelay = provDef?.autoSendDefaults?.maxDelayMs ?? 8000;
      const delayMs = Math.floor(minDelay + Math.random() * (maxDelay - minDelay));
      logAuditEvent("SCHEDULED_SEND", `Scheduling send of ${promptText.length} chars provider=${currentProvider}`, delayMs);

      autoSendTimer = setTimeout(() => {
        autoSendTimer = null;
        if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
        const lateStopReason = checkStopConditions();
        if (lateStopReason) {
          stopAutoSend(lateStopReason);
          return;
        }
        const attemptClickSend = (retries = 8) => {
          if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
          const clickedRightAway = adapter.clickSend();
          if (clickedRightAway) {
            logAuditEvent("AUTO_SEND_EXEC", `Automatically sent ${promptText.length} chars provider=${currentProvider}`, delayMs);
            updateStatusUI("AWAITING_BRAIN");
            return;
          }
          if (retries <= 0) {
            stopAutoSend(`DOM contract failure: Send button not found or disabled (provider=${currentProvider})`);
            return;
          }
          adapter.injectPrompt(promptText);
          setTimeout(() => {
            if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
            const clickedAfterWait = adapter.clickSend();
            if (clickedAfterWait) {
              logAuditEvent("AUTO_SEND_EXEC", `Automatically sent ${promptText.length} chars provider=${currentProvider}`, delayMs);
              updateStatusUI("AWAITING_BRAIN");
            } else {
              setTimeout(() => attemptClickSend(retries - 1), 400);
            }
          }, 350);
        };
        attemptClickSend();
      }, delayMs);
    }

    document.addEventListener("visibilitychange", () => {
      isTabVisible = document.visibilityState !== "hidden";
      if (isTabVisible && pendingAutoSend && autoSendActiveForRun && autoSendEnabled) {
        const fn = pendingAutoSend;
        pendingAutoSend = null;
        logAuditEvent("RESUME_TAB_VISIBLE", "Tab became visible, executing deferred auto-send");
        fn();
      }
    });

    function updateStatusUI(status: string) {
      runStatus = status;
      const statusEl = getEl("qpp-interceptor-state");
      if (statusEl) statusEl.textContent = status;
      const overlayStatusEl = getEl("qpp-overlay-status");
      if (overlayStatusEl) {
        overlayStatusEl.textContent = status;
        let bg = "#607d8b";
        if (status === "PROMPT_BUILDING" || status === "ARMED") bg = "#ff9800";
        else if (status === "AWAITING_BRAIN") bg = "#9c27b0";
        else if (status === "STREAMING") bg = "#00bcd4";
        else if (status === "TOOL_EXECUTING" || status.startsWith("PARSED")) bg = "#4caf50";
        else if (status === "ERROR" || status.includes("ERROR")) bg = "#f44336";
        else if (status === "PROVIDER_MISMATCH") bg = "#e91e63";
        (overlayStatusEl as any).style.background = bg;
      }
      updateAutoSendUI();
    }

    function updateTurnUI(turn: number, budget: number) {
      turnCount = turn;
      budgetCount = budget;
      const turnEl = getEl("qpp-overlay-turn");
      if (turnEl) turnEl.textContent = `${turnCount} / ${budgetCount}`;
    }

    function updateSidebarSize() {
      const container = getEl("qpp-app");
      const restoreBtn = getEl("qpp-sidebar-restore");
      const bodyDiv = getEl("qpp-sidebar-body");
      const overlay = getEl("qpp-overlay");
      if (isSidebarMinimized) {
        if (container) {
          container.style.cssText = "position:absolute;top:12px;right:12px;width:auto;height:auto;background:transparent;border:none;padding:0;overflow:visible;pointer-events:auto;z-index:20;font-family:system-ui,sans-serif;";
        }
        if (restoreBtn) restoreBtn.style.display = "flex";
        if (bodyDiv) bodyDiv.style.display = "none";
        if (overlay) overlay.style.width = "100vw";
      } else {
        if (container) {
          container.style.cssText = "position:absolute;top:0;right:0;width:320px;height:100vh;background:#1a1a2e;border-left:1px solid #333;overflow:auto;pointer-events:auto;font-family:system-ui,sans-serif;padding:1rem;color:#eee;box-sizing:border-box;z-index:20;";
        }
        if (restoreBtn) restoreBtn.style.display = "none";
        if (bodyDiv) bodyDiv.style.display = "block";
        if (overlay) overlay.style.width = "calc(100vw - 320px)";
      }
    }

    function updateOverlayVisibility() {
      const overlay = getEl("qpp-overlay");
      const overlayRestore = getEl("qpp-overlay-restore");
      let styleEl = document.getElementById("qpp-conversation-hide");
      if (armed && !showConversation) {
        if (overlay) {
          overlay.style.display = "block";
          overlay.style.width = isSidebarMinimized ? "100vw" : "calc(100vw - 320px)";
        }
        if (overlayRestore) overlayRestore.style.display = "none";
        if (!styleEl) {
          styleEl = document.createElement("style");
          styleEl.id = "qpp-conversation-hide";
          styleEl.textContent = `
            .message-container, .chat-container, .messages, [class*='message-list'], [class*='conversation-body'], .response-container, .chat-messages {
              visibility: hidden !important;
            }
          `;
          document.head.appendChild(styleEl);
        }
      } else {
        if (overlay) overlay.style.display = "none";
        if (overlayRestore && armed && showConversation) {
          overlayRestore.style.display = "flex";
        } else if (overlayRestore) {
          overlayRestore.style.display = "none";
        }
        if (styleEl) styleEl.remove();
      }
    }

    function injectSidebar() {
      if (document.getElementById("qpp-sidebar-root")) return;
      const host = document.createElement("div");
      host.id = "qpp-sidebar-root";
      host.style.cssText = "position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:99999;pointer-events:none;";
      const shadow = host.attachShadow({ mode: "open" });
      shadowRoot = shadow;

      const container = document.createElement("div");
      container.id = "qpp-app";
      container.style.cssText = "position:absolute;top:0;right:0;width:320px;height:100vh;background:#1a1a2e;border-left:1px solid #333;overflow:auto;pointer-events:auto;font-family:system-ui,sans-serif;padding:1rem;color:#eee;box-sizing:border-box;z-index:20;";
      shadow.appendChild(container);

      const overlay = document.createElement("div");
      overlay.id = "qpp-overlay";
      overlay.style.cssText = "position:absolute;top:0;left:0;width:calc(100vw - 320px);height:calc(100vh - 140px);background:#0f1019;color:#e0e0e0;font-family:system-ui,-apple-system,sans-serif;overflow-y:auto;pointer-events:auto;display:none;padding:2rem;box-sizing:border-box;z-index:10;";
      shadow.appendChild(overlay);

      const overlayRestore = document.createElement("button");
      overlayRestore.id = "qpp-overlay-restore";
      overlayRestore.style.cssText = "position:absolute;top:12px;left:50%;transform:translateX(-50%);background:#2196f3;color:#fff;border:1px solid #64b5f6;border-radius:20px;padding:0.5rem 1.2rem;font-size:0.9rem;font-weight:bold;cursor:pointer;box-shadow:0 4px 16px rgba(0,0,0,0.6);z-index:30;pointer-events:auto;display:none;align-items:center;gap:0.5rem;font-family:system-ui,sans-serif;";
      overlayRestore.innerHTML = `🎯 Return to Active Run Overlay`;
      shadow.appendChild(overlayRestore);

      document.body.appendChild(host);

      container.innerHTML = `
        <button id="qpp-sidebar-restore" style="display:none;background:#1a1a2e;border:1px solid #444;border-radius:20px;color:#fff;cursor:pointer;padding:0.5rem 1rem;font-size:0.85rem;font-weight:bold;box-shadow:0 4px 12px rgba(0,0,0,0.5);align-items:center;gap:0.4rem;" title="Expand QPP Sidebar">
          ⚡ QPP <span style="font-size:0.75rem;background:#2196f3;padding:0.15rem 0.5rem;border-radius:10px;color:#fff;">Expand</span>
        </button>

        <div id="qpp-sidebar-body" style="display:block;">
          <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #333;padding-bottom:0.5rem;margin-bottom:0.8rem;">
            <h2 style="margin:0;font-size:1.2rem;color:#fff;">QPP v1.8</h2>
            <button id="qpp-sidebar-minimize" style="background:#2a2b3d;border:1px solid #444;border-radius:4px;color:#ccc;cursor:pointer;padding:0.25rem 0.6rem;font-size:0.8rem;display:flex;align-items:center;gap:0.3rem;" title="Minimize sidebar">
              Minimize <span>➖</span>
            </button>
          </div>
          <p>Interceptor: <strong id="qpp-interceptor-state">DISARMED</strong></p>
          <p>Provider: <strong id="qpp-provider-badge" style="background:#4a0d8a;color:#fff;padding:0.2rem 0.5rem;border-radius:10px;font-size:0.8rem;">${getProvider(currentProvider).displayName}</strong></p>
          <div id="qpp-provider-mismatch" style="display:none;background:#e91e63;color:#fff;padding:0.4rem;border-radius:4px;font-size:0.8rem;margin-bottom:0.5rem;"></div>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.6rem;">
            <span id="qpp-sidebar-auto-send-badge" style="background:#4caf50;color:#fff;padding:0.2rem 0.6rem;border-radius:10px;font-size:0.75rem;font-weight:bold;">AUTO-SEND ACTIVE</span>
            <button id="qpp-sidebar-auto-send-toggle" style="background:#ff9800;border:none;border-radius:4px;color:#fff;cursor:pointer;padding:0.25rem 0.6rem;font-size:0.75rem;font-weight:bold;">Pause Auto-Send</button>
          </div>
          <div style="margin-bottom:0.5rem;">
            <label style="font-size:0.8rem;">Provider override (when auto_detect false):</label>
            <select id="qpp-provider-select" style="width:100%;background:#111;color:#eee;border:1px solid #444;border-radius:4px;padding:0.25rem;margin-top:0.2rem;">
              <option value="qwen">Qwen — chat.qwen.ai</option>
              <option value="deepseek">DeepSeek — chat.deepseek.com</option>
            </select>
          </div>
          <button id="qpp-start-run" style="padding:0.5rem 1rem;background:#2196f3;border:none;border-radius:4px;color:#fff;cursor:pointer;font-weight:bold;width:100%;">Start Run</button>
          <button id="qpp-pause" style="margin-top:0.5rem;padding:0.4rem;background:#777;border:none;border-radius:4px;color:#fff;cursor:pointer;width:100%;">Pause / Cancel</button>
          <button id="qpp-doctor" style="margin-top:0.5rem;display:block;width:100%;padding:0.4rem;background:#2a2b3d;border:1px solid #444;border-radius:4px;color:#eee;cursor:pointer;">Doctor — Check Selectors</button>
          <button id="qpp-sidebar-manual-toggle" style="margin-top:0.5rem;display:block;width:100%;padding:0.4rem;background:#2a2b3d;border:1px solid #444;border-radius:4px;color:#eee;cursor:pointer;">Manual Relay Fallback</button>
          <div id="qpp-manual-panel" style="margin-top:0.5rem;border:1px solid #333;border-radius:4px;padding:0.5rem;font-size:0.8rem;display:none;">
            <p style="margin:0 0 0.4rem 0;">Manual Relay — same parser path as auto</p>
            <textarea id="qpp-manual-paste" placeholder="Paste brain response..." style="width:100%;height:60px;background:#111;color:#eee;border:1px solid #444;border-radius:2px;box-sizing:border-box;font-family:monospace;"></textarea>
            <button id="qpp-manual-submit" style="margin-top:0.25rem;padding:0.25rem 0.5rem;background:#2196f3;border:none;border-radius:2px;color:#fff;cursor:pointer;width:100%;">Submit</button>
          </div>
        </div>
      `;

      overlay.innerHTML = `
        <div style="max-width: 800px; margin: 0 auto;">
          <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #2a2b3d; padding-bottom: 1rem; margin-bottom: 1.5rem;">
            <div>
              <h1 style="margin: 0; font-size: 1.5rem; color: #fff;">QPP Active Run v1.8</h1>
              <div style="margin-top: 0.4rem; font-size: 0.9rem; color: #9fa0b5; display: flex; align-items: center; gap: 0.6rem; flex-wrap:wrap;">
                <span>Status: <strong id="qpp-overlay-status" style="background: #607d8b; color: #fff; padding: 0.2rem 0.6rem; border-radius: 12px; font-weight: bold; font-size: 0.8rem;">DISARMED</strong></span>
                <span id="qpp-overlay-provider-badge" style="background:#4a0d8a;color:#fff;padding:0.2rem 0.6rem;border-radius:12px;font-weight:bold;font-size:0.8rem;">Provider: ${getProvider(currentProvider).displayName}</span>
                <span id="qpp-overlay-auto-send-badge" style="background: #4caf50; color: #fff; padding: 0.2rem 0.6rem; border-radius: 12px; font-weight: bold; font-size: 0.8rem;">AUTO-SEND ACTIVE</span>
                <button id="qpp-overlay-auto-send-toggle" style="background: #ff9800; border: none; border-radius: 4px; color: #fff; cursor: pointer; padding: 0.2rem 0.6rem; font-size: 0.8rem; font-weight: bold;">Pause Auto-Send</button>
              </div>
              <div id="qpp-provider-mismatch-overlay" style="display:none;margin-top:0.5rem;background:#e91e63;color:#fff;padding:0.4rem 0.8rem;border-radius:4px;font-size:0.85rem;"></div>
            </div>
            <div style="display: flex; gap: 1rem; align-items: center;">
              <div style="background: #1e1f31; padding: 0.5rem 1rem; border-radius: 6px; border: 1px solid #32334a; font-size: 0.9rem;">
                <span style="color: #9fa0b5;">Turn:</span> <strong id="qpp-overlay-turn">0 / 20</strong>
              </div>
              <label style="display: flex; align-items: center; gap: 0.4rem; cursor: pointer; font-size: 0.9rem; color: #ccc; background: #1e1f31; padding: 0.5rem 0.8rem; border-radius: 6px; border: 1px solid #32334a; user-select: none;">
                <input type="checkbox" id="qpp-toggle-conversation" style="cursor: pointer;" />
                Show Conversation
              </label>
            </div>
          </div>

          <div id="qpp-overlay-stepper" style="margin-bottom: 1.5rem;"></div>

          <div style="margin-bottom: 1.5rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;">
              <h3 style="margin: 0; font-size: 1.1rem; color: #ddd;">Last Tool Call & Result</h3>
              <button id="qpp-overlay-manual-btn" style="background: #2a2b3d; color: #e0e0e0; border: 1px solid #44455e; padding: 0.3rem 0.8rem; border-radius: 4px; cursor: pointer; font-size: 0.85rem;">
                Toggle Manual Relay
              </button>
            </div>
            <div id="qpp-overlay-last-tool" style="background: #181926; border: 1px solid #2a2b3d; border-radius: 6px; padding: 1rem; font-family: monospace; font-size: 0.9rem; white-space: pre-wrap; word-break: break-all; min-height: 80px; color: #a6e22e;">No tool execution recorded yet... Provider: ${currentProvider}</div>
          </div>

          <div id="qpp-overlay-manual-panel" style="background: #181926; border: 1px solid #32334a; border-radius: 6px; padding: 1rem; display: none;">
            <h4 style="margin: 0 0 0.5rem 0; color: #fff;">Manual Relay Fallback</h4>
            <p style="margin: 0 0 0.5rem 0; font-size: 0.85rem; color: #9fa0b5;">If automatic capture is delayed or fails, paste brain response below and submit. Uses same parser as auto.</p>
            <textarea id="qpp-overlay-manual-paste" placeholder="Paste brain response here..." style="width: 100%; height: 80px; background: #0f1019; color: #eee; border: 1px solid #44455e; border-radius: 4px; padding: 0.5rem; font-family: monospace; font-size: 0.85rem; box-sizing: border-box;"></textarea>
            <button id="qpp-overlay-manual-submit" style="margin-top: 0.5rem; padding: 0.4rem 1rem; background: #2196f3; border: none; border-radius: 4px; color: #fff; cursor: pointer; font-weight: bold;">Submit Relay</button>
          </div>
        </div>
      `;

      getEl("qpp-sidebar-minimize")?.addEventListener("click", () => {
        isSidebarMinimized = true;
        updateSidebarSize();
      });

      getEl("qpp-sidebar-restore")?.addEventListener("click", () => {
        isSidebarMinimized = false;
        updateSidebarSize();
      });

      const toggleAutoSend = () => {
        if (autoSendActiveForRun) {
          autoSendActiveForRun = false;
          if (autoSendTimer) { clearTimeout(autoSendTimer); autoSendTimer = null; }
          pendingAutoSend = null;
          logAuditEvent("USER_PAUSE", "User clicked Pause Auto-Send");
        } else {
          autoSendActiveForRun = true;
          consecutiveParseErrors = 0;
          logAuditEvent("USER_RESUME", "User clicked Resume Auto-Send");
        }
        updateAutoSendUI();
      };
      getEl("qpp-sidebar-auto-send-toggle")?.addEventListener("click", toggleAutoSend);
      getEl("qpp-overlay-auto-send-toggle")?.addEventListener("click", toggleAutoSend);

      getEl("qpp-start-run")?.addEventListener("click", () => {
        if (!isContextValid()) return;
        const providerSelect = getEl("qpp-provider-select") as HTMLSelectElement;
        const chosenProvider = (providerSelect?.value as ProviderId) || currentProvider;
        // Auto-detect if needed, otherwise use override
        safeStorageGet("brain_config").then((cfg: any) => {
          const bc = (cfg?.brain_config || cfg) as any;
          const autoDetect = bc?.auto_detect !== false;
          const providerToUse = autoDetect ? currentProvider : chosenProvider;
          safeRuntimeSendMessage({ type: "start_run", provider: providerToUse, origin: window.location.href }).then((res: any) => {
            if (res?.runId) {
              armed = true;
              currentRunId = res.runId;
              currentNonce = res.nonce ?? null;
              currentProvider = (res.provider as ProviderId) || providerToUse;
              // Re-init adapter if provider changed
              const newAdapter = adapterFactory(currentProvider);
              adapter = newAdapter;
              updateStatusUI("PROMPT_BUILDING");
              safeStorageSet({ armed: true, runId: res.runId, nonce: currentNonce, provider: currentProvider, boundTabId: res.boundTabId });
              // arm interceptor but DON'T inject hardcoded prompt — wait for daemon inject_prompt
              armInterceptor(res.runId, currentNonce, false);
              updateProviderBadge();
            }
          });
        });
      });

      getEl("qpp-pause")?.addEventListener("click", () => {
        if (!isContextValid()) return;
        safeStorageGet("runId").then((r: any) => {
          safeRuntimeSendMessage({ type: "cancel_run", runId: currentRunId ?? r?.runId });
        });
        disarmInterceptor();
      });

      getEl("qpp-doctor")?.addEventListener("click", () => {
        const report = runDoctorCheck();
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          lastToolEl.textContent = "Doctor Report:\n" + JSON.stringify(report, null, 2);
        }
      });

      getEl("qpp-toggle-conversation")?.addEventListener("change", (e) => {
        showConversation = (e.target as HTMLInputElement).checked;
        updateOverlayVisibility();
      });

      getEl("qpp-overlay-restore")?.addEventListener("click", () => {
        showConversation = false;
        const checkbox = getEl("qpp-toggle-conversation") as HTMLInputElement;
        if (checkbox) checkbox.checked = false;
        updateOverlayVisibility();
      });

      const toggleManualPanels = () => {
        const p1 = getEl("qpp-manual-panel");
        const p2 = getEl("qpp-overlay-manual-panel");
        const isHidden = p1?.style.display === "none" || !p1?.style.display;
        if (p1) p1.style.display = isHidden ? "block" : "none";
        if (p2) p2.style.display = isHidden ? "block" : "none";
      };
      getEl("qpp-sidebar-manual-toggle")?.addEventListener("click", toggleManualPanels);
      getEl("qpp-overlay-manual-btn")?.addEventListener("click", toggleManualPanels);

      const submitManualRelay = (textareaId: string) => {
        const text = (getEl(textareaId) as HTMLTextAreaElement)?.value ?? "";
        if (!text.trim() || !isContextValid()) return;
        safeRuntimeSendMessage({ type: "manual_relay", responseText: text, provider: currentProvider, origin: window.location.href, runId: currentRunId });
        updateStatusUI("TOOL_EXECUTING");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) lastToolEl.textContent = `Manual Relay Submitted (provider=${currentProvider}):\n` + text;
        const ta1 = getEl("qpp-manual-paste") as HTMLTextAreaElement;
        const ta2 = getEl("qpp-overlay-manual-paste") as HTMLTextAreaElement;
        if (ta1) ta1.value = "";
        if (ta2) ta2.value = "";
      };
      getEl("qpp-manual-submit")?.addEventListener("click", () => submitManualRelay("qpp-manual-paste"));
      getEl("qpp-overlay-manual-submit")?.addEventListener("click", () => submitManualRelay("qpp-overlay-manual-paste"));

      const providerSelectEl = getEl("qpp-provider-select") as HTMLSelectElement;
      if (providerSelectEl) {
        providerSelectEl.value = currentProvider;
        providerSelectEl.addEventListener("change", (e) => {
          const val = (e.target as HTMLSelectElement).value as ProviderId;
          safeStorageGet("brain_config").then((cfg: any) => {
            const bc = (cfg?.brain_config || cfg) as any;
            const autoDetect = bc?.auto_detect !== false;
            if (!autoDetect) {
              // Only allow override when auto_detect false
              currentProvider = val;
              adapter = adapterFactory(currentProvider);
              updateProviderBadge();
            }
          });
        });
      }
    }

    function runDoctorCheck(): any {
      const provDef = getProvider(currentProvider);
      const checks: any = {
        provider: currentProvider,
        displayName: provDef.displayName,
        url: window.location.href,
        timestamp: new Date().toISOString(),
        selectors: {},
      };
      try {
        const ta = adapter.findTextarea();
        checks.selectors.textarea = { found: !!ta, visible: !!(ta && (ta as any).offsetParent !== null), tag: ta?.tagName || null };
      } catch (e: any) {
        checks.selectors.textarea = { found: false, error: e.message };
      }
      try {
        const send = adapter.findSendButton();
        checks.selectors.sendButton = { found: !!send, visible: !!(send && (send as any).offsetParent !== null), tag: send?.tagName || null };
      } catch (e: any) {
        checks.selectors.sendButton = { found: false, error: e.message };
      }
      try {
        const stop = adapter.findStopButton();
        checks.selectors.stopButton = { found: !!stop };
      } catch (e: any) {
        checks.selectors.stopButton = { found: false, error: e.message };
      }
      try {
        const resp = adapter.readResponseText();
        checks.selectors.responseText = { length: resp.length, preview: resp.substring(0, 200) };
      } catch (e: any) {
        checks.selectors.responseText = { error: e.message };
      }
      try {
        checks.selectors.loginWall = { found: !!adapter.findLoginWall() };
        checks.selectors.challengeBanner = { found: !!adapter.findChallengeBanner() };
        checks.selectors.rateLimitBanner = { found: !!(adapter as any).findRateLimitBanner?.() };
        checks.selectors.isStreaming = adapter.isStreaming();
      } catch {}
      checks.healthStopCondition = checkStopConditions();
      checks.recommendation = checks.healthStopCondition ? `Fail-closed: ${checks.healthStopCondition} — fallback to manual relay` : "Selectors healthy";
      return checks;
    }

    function armInterceptor(runId: string, nonce?: string | null, shouldInjectPrompt?: boolean) {
      // Provider detection on arm — ensure adapter matches currentProvider
      const detected = detectProviderFromUrl(window.location.href);
      if (detected !== currentProvider) {
        // If auto_detect true, switch; else keep but warn
        safeStorageGet("brain_config").then((cfg: any) => {
          const bc = (cfg?.brain_config || cfg) as any;
          const autoDetect = bc?.auto_detect !== false;
          if (autoDetect) {
            currentProvider = detected;
            adapter = adapterFactory(currentProvider);
            updateProviderBadge();
          }
        });
      }

      if (observerCleanup) {
        observerCleanup();
        observerCleanup = null;
      }
      armed = true;
      currentRunId = runId;
      if (nonce !== undefined) currentNonce = nonce;

      isSidebarMinimized = true;
      updateSidebarSize();
      updateOverlayVisibility();

      // NOTE: Fixed prompt-builder bypass — we NO LONGER inject hardcoded demo prompt here.
      // We only update status and wait for daemon's inject_prompt packet.
      if (shouldInjectPrompt) {
        // This path is deprecated; kept only for manual test fallback
        // If daemon does not send prompt within 2s, we show waiting state
        updateStatusUI("AWAITING_BRAIN");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) lastToolEl.textContent = `Waiting for daemon to provide prompt (provider=${currentProvider})...\nRun ID: ${runId}\nIf daemon does not inject within 5s, check daemon logs.`;
        setTimeout(() => {
          if (runStatus === "AWAITING_BRAIN") {
            // Still waiting, hint manual relay
            const manualPanel1 = getEl("qpp-manual-panel");
            if (manualPanel1) manualPanel1.style.display = "block";
          }
        }, 5000);
      } else {
        updateStatusUI("AWAITING_BRAIN");
      }

      observerCleanup = adapter.observeResponse((text) => {
        if (!isContextValid()) {
          if (observerCleanup) { observerCleanup(); observerCleanup = null; }
          return;
        }
        safeRuntimeSendMessage({ type: "response_observed", text, runId: currentRunId, provider: currentProvider, origin: window.location.href });
        updateStatusUI("TOOL_EXECUTING");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) lastToolEl.textContent = `Observed Response Captured (provider=${currentProvider}):\n` + text;
      }, (isStreaming) => {
        if (isStreaming) {
          updateStatusUI("STREAMING");
        }
      });

      const manualPanel1 = getEl("qpp-manual-panel");
      const manualPanel2 = getEl("qpp-overlay-manual-panel");
      if (manualPanel1) manualPanel1.style.display = "none";
      if (manualPanel2) manualPanel2.style.display = "none";
    }

    function disarmInterceptor() {
      armed = false;
      autoSendActiveForRun = false;
      providerMismatchDetected = null;
      if (autoSendTimer) { clearTimeout(autoSendTimer); autoSendTimer = null; }
      pendingAutoSend = null;
      pendingChunksQueue = null;
      currentRunId = null;
      currentNonce = null;
      if (observerCleanup) {
        observerCleanup();
        observerCleanup = null;
      }
      updateStatusUI("DISARMED");
      safeStorageSet({ armed: false });
      isSidebarMinimized = false;
      updateSidebarSize();
      updateOverlayVisibility();
      const manualPanel1 = getEl("qpp-manual-panel");
      const manualPanel2 = getEl("qpp-overlay-manual-panel");
      if (manualPanel1) manualPanel1.style.display = "none";
      if (manualPanel2) manualPanel2.style.display = "none";
    }

    // Central daemon message handler
    function handleDaemonMessage(payload: any) {
      if (!payload) return;
      const providerFromPayload = (payload.provider as ProviderId) || currentProvider;
      // Update current provider if payload carries different provider and we have no mismatch
      if (payload.provider && payload.provider !== currentProvider && !providerMismatchDetected) {
        // Only auto-switch if not yet armed or same run
        if (!armed || payload.run_id === currentRunId) {
          currentProvider = payload.provider as ProviderId;
          adapter = adapterFactory(currentProvider);
          updateProviderBadge();
        }
      }

      // Multi-part ack handling
      if (["multi_part_ack", "final_answer", "parse_error", "parsed_response"].includes(payload.type)) {
        if (pendingChunksQueue && pendingChunksQueue.currentIdx < pendingChunksQueue.chunks.length - 1) {
          consecutiveParseErrors = 0;
          pendingChunksQueue.currentIdx++;
          logAuditEvent("MULTI_PART_ACK", `Received ack for chunk ${pendingChunksQueue.currentIdx}/${pendingChunksQueue.chunks.length} provider=${providerFromPayload}. Queueing next...`);
          setTimeout(() => sendNextChunk(), 800);
          return;
        } else if (pendingChunksQueue && pendingChunksQueue.currentIdx === pendingChunksQueue.chunks.length - 1) {
          pendingChunksQueue = null;
        }
      }

      if (payload.type === "inject_prompt") {
        // Daemon-driven prompt injection — fixes bypass bug
        const promptText = payload.prompt || "";
        const runId = payload.run_id || currentRunId;
        const nonce = payload.nonce || currentNonce;
        const provider = (payload.provider as ProviderId) || currentProvider;
        if (runId) currentRunId = runId;
        if (nonce) currentNonce = nonce;
        if (provider) {
          currentProvider = provider;
          adapter = adapterFactory(currentProvider);
          updateProviderBadge();
        }
        if (!armed) {
          armed = true;
          safeStorageSet({ armed: true, runId: runId, nonce: nonce, provider: provider });
          armInterceptor(runId, nonce, false);
        }
        updateStatusUI("PROMPT_BUILDING");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) lastToolEl.textContent = `Daemon prompt injected (provider=${provider}):\n` + promptText.substring(0, 1000) + (promptText.length > 1000 ? "..." : "");

        const attemptInject = (retries = 4) => {
          const success = adapter.injectPrompt(promptText);
          if (!success && retries > 0) {
            setTimeout(() => attemptInject(retries - 1), 250);
          } else if (success) {
            updateStatusUI("AWAITING_BRAIN");
            if (autoSendEnabled && autoSendActiveForRun) {
              scheduleAutoSend(promptText);
            }
          } else {
            updateStatusUI("AWAITING_BRAIN");
            stopAutoSend(`DOM contract failure: Failed to inject daemon prompt (provider=${provider})`);
          }
        };
        setTimeout(() => attemptInject(), 200);
        return;
      }

      if (payload.type === "run_state") {
        if (payload.state) updateStatusUI(payload.state);
        if (payload.turn !== undefined || payload.budget !== undefined) {
          updateTurnUI(payload.turn ?? turnCount, payload.budget ?? budgetCount);
        }
        if (payload.state === "BUDGET_EXCEEDED") stopAutoSend("Budget exceeded");
        if (payload.state === "CANCELLED" || payload.state === "COMPLETE") {
          autoSendActiveForRun = false;
          if (autoSendTimer) { clearTimeout(autoSendTimer); autoSendTimer = null; }
          pendingAutoSend = null;
          pendingChunksQueue = null;
          updateAutoSendUI();
        }
      } else if (payload.type === "provider_mismatch") {
        providerMismatchDetected = { expected: payload.expected_provider as ProviderId, attempted: payload.attempted_provider as ProviderId };
        updateStatusUI("PROVIDER_MISMATCH");
        updateProviderBadge();
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          lastToolEl.textContent = `PROVIDER MISMATCH:\nExpected: ${payload.expected_provider}\nAttempted: ${payload.attempted_provider}\n\n${payload.message}\n\nOptions:\n- Rebind with explicit consent (background will handle)\n- Start new run on this provider.\n- Close this tab and use original provider tab.`;
        }
        // Show mismatch UI in overlay
        const mismatchOverlay = getEl("qpp-provider-mismatch-overlay");
        if (mismatchOverlay) {
          mismatchOverlay.style.display = "block";
          mismatchOverlay.textContent = `Provider mismatch: ${payload.expected_provider} vs ${payload.attempted_provider}. Explicit rebind required.`;
        }
      } else if (payload.type === "plan_update" || (payload.type === "run_created" && payload.plan)) {
        const stepperEl = getEl("qpp-overlay-stepper");
        if (stepperEl && payload.plan) {
          stepperEl.innerHTML = renderStepperView(payload.plan);
          const proceedBtn = getEl("qpp-proceed-plan-btn");
          if (proceedBtn) {
            proceedBtn.addEventListener("click", () => {
              if (isContextValid()) {
                logAuditEvent("PROCEED_CLICKED", `User clicked Proceed for run ${currentRunId}`);
                safeRuntimeSendMessage({ type: "proceed_plan", runId: currentRunId });
                (proceedBtn as HTMLButtonElement).disabled = true;
                proceedBtn.textContent = "▶ Proceeding...";
              }
            });
          }
        }
        // Show AI reasoning / framing if available
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl && payload.ai_reasoning) {
          lastToolEl.innerHTML = renderMarkdownToHtml(`### 🧠 AI Planning Reasoning\n${payload.ai_reasoning}`);
        }
      } else if (payload.type === "rebind_ok") {
        providerMismatchDetected = null;
        currentProvider = payload.provider as ProviderId;
        adapter = adapterFactory(currentProvider);
        updateProviderBadge();
        updateStatusUI("AWAITING_BRAIN");
      } else if (payload.type === "parsed_response") {
        consecutiveParseErrors = 0;
        updateStatusUI("TOOL_EXECUTING");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          const rawParsed = JSON.stringify(payload.parsed, null, 2);
          lastToolEl.innerHTML = renderMarkdownToHtml(`### Parsed Tool Execution (${providerFromPayload})\n\`\`\`json\n${rawParsed}\n\`\`\``);
        }
        if (payload.turn !== undefined) {
          updateTurnUI(payload.turn, payload.budget ?? budgetCount);
        }
      } else if (payload.type === "parse_error") {
        updateStatusUI("ERROR");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          lastToolEl.innerHTML = renderMarkdownToHtml(`> [!WARNING]\n> **Parse Error (${providerFromPayload}):** ${payload.error}`);
        }
        consecutiveParseErrors++;
        if (consecutiveParseErrors >= 2) {
          stopAutoSend("Repeated parse failure (2 consecutive errors)");
        }
      } else if (payload.type === "tool_result") {
        consecutiveParseErrors = 0;
        updateStatusUI("AWAITING_BRAIN");
        const res = payload.result;
        const content = (res && typeof res === "object" && (res as any).content !== undefined)
          ? (res as any).content
          : (typeof res === "string" ? res : JSON.stringify(res, null, 2));
        const toolName = payload.tool_name ?? payload.tool ?? "tool";
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          lastToolEl.innerHTML = renderMarkdownToHtml(`### Tool Result: \`${toolName}\` (${providerFromPayload})\n${content}`);
        }
        if (payload.turn !== undefined) {
          updateTurnUI(payload.turn, payload.budget ?? budgetCount);
        }
        // If daemon also sent inject_prompt for next turn, that will be handled separately
        // Otherwise we handle auto-send of tool result ourselves (fallback)
        if (!payload.prompt && autoSendEnabled && autoSendActiveForRun && armed) {
          if (content.length > 3000) {
            const chunks = splitTextIntoChunks(content, 3000);
            pendingChunksQueue = { chunks, toolName: toolName, currentIdx: 0 };
            sendNextChunk();
          } else {
            pendingChunksQueue = null;
            const formattedResult = `[Tool Result for ${toolName}]\n` + content;
            const attemptInjectResult = (retries = 4) => {
              if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
              const success = adapter.injectPrompt(formattedResult);
              if (!success && retries > 0) {
                setTimeout(() => attemptInjectResult(retries - 1), 250);
              } else if (success) {
                scheduleAutoSend(formattedResult);
              } else {
                stopAutoSend("DOM contract failure: Failed to inject tool result");
              }
            };
            attemptInjectResult();
          }
        }
      } else if (payload.type === "tool_error") {
        consecutiveParseErrors = 0;
        updateStatusUI("ERROR");
        const toolName = payload.tool_name ?? payload.tool ?? "tool";
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          lastToolEl.innerHTML = renderMarkdownToHtml(`> [!WARNING]\n> **Tool Error (\`${toolName}\`, ${providerFromPayload}):** ${payload.error ?? JSON.stringify(payload, null, 2)}`);
        }
        if (/budget/i.test(payload.error ?? "") || /approval|timeout|policy/i.test(payload.error ?? "")) {
          stopAutoSend(payload.error ?? "Policy or budget condition triggered");
        } else if (autoSendEnabled && autoSendActiveForRun && armed) {
          const errorText = payload.error ?? JSON.stringify(payload, null, 2);
          if (errorText.length > 3000) {
            const chunks = splitTextIntoChunks(errorText, 3000);
            pendingChunksQueue = { chunks, toolName: toolName, currentIdx: 0 };
            sendNextChunk();
          } else {
            pendingChunksQueue = null;
            const formattedError = `[Tool Error for ${toolName}]\n` + errorText;
            const attemptInjectError = (retries = 4) => {
              if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
              const success = adapter.injectPrompt(formattedError);
              if (!success && retries > 0) {
                setTimeout(() => attemptInjectError(retries - 1), 250);
              } else if (success) {
                scheduleAutoSend(formattedError);
              } else {
                stopAutoSend("DOM contract failure: Failed to inject tool error");
              }
            };
            attemptInjectError();
          }
        }
      } else if (payload.type === "final_answer") {
        consecutiveParseErrors = 0;
        updateStatusUI("COMPLETE");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) {
          const cleaned = (adapter as any).stripProviderWrapper ? (adapter as any).stripProviderWrapper(payload.text ?? "") : (payload.text ?? "");
          lastToolEl.innerHTML = renderMarkdownToHtml(`### Final Answer (${providerFromPayload})\n${cleaned}`);
        }
        autoSendActiveForRun = false;
        if (autoSendTimer) { clearTimeout(autoSendTimer); autoSendTimer = null; }
        pendingAutoSend = null;
        pendingChunksQueue = null;
        updateAutoSendUI();
        logAuditEvent("RUN_COMPLETE", `Final answer received, auto-send stopped provider=${providerFromPayload}`);
      }
    }

    try {
      chrome.runtime.onMessage.addListener((msg) => {
        if (!isContextValid()) return;
        if (msg.type === "inject_sidebar") {
          injectSidebar();
          updateProviderBadge();
        }
        if (msg.type === "state_change") {
          if (msg.armed && msg.runId) {
            if (!armed || currentRunId !== msg.runId) {
              armed = true;
              currentRunId = msg.runId;
              if (msg.nonce) currentNonce = msg.nonce;
              if (msg.provider) {
                currentProvider = msg.provider as ProviderId;
                adapter = adapterFactory(currentProvider);
              }
              safeStorageSet({ armed: true, runId: msg.runId, nonce: currentNonce, provider: currentProvider });
              armInterceptor(msg.runId, currentNonce, false);
              updateProviderBadge();
            }
          } else if (!msg.armed) {
            disarmInterceptor();
          }
        }
        if (msg.type === "daemon_message") {
          handleDaemonMessage(msg.payload);
        }
        if (msg.type === "provider_mismatch") {
          handleDaemonMessage(msg.payload ? {...msg.payload, type: "provider_mismatch"} : msg);
        }
      });
    } catch {}

    injectSidebar();
    safeStorageGet("auto_send_enabled").then((res: any) => {
      autoSendEnabled = res.auto_send_enabled !== false;
      updateAutoSendUI();
    });
    safeStorageGet("brain_config").then((res: any) => {
      // If not set, default auto_detect true
      if (res?.brain_config) {
        // ok
      } else {
        safeStorageSet({ brain_config: { auto_detect: true, default: "qwen" } });
      }
    });
    // Update provider badge on load
    setTimeout(() => updateProviderBadge(), 500);
    // Expose doctor check globally for manual console testing
    (window as any).qppDoctor = runDoctorCheck;
    (window as any).qppDetectProvider = () => detectProviderFromUrl(window.location.href);
  }
});
