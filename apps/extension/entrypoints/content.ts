/// <reference types="wxt" />
import { defineContentScript } from 'wxt/sandbox';
import { QwenDomAdapter } from "../lib/dom-adapter";

export default defineContentScript({
  matches: ['https://chat.qwen.ai/*'],
  runAt: 'document_idle',
  main() {
    let adapter = new QwenDomAdapter();
    let observerCleanup: (() => void) | null = null;
    let armed = false;
    let currentRunId: string | null = null;
    let currentNonce: string | null = null;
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
          `Now proceed to analyze all parts combined and output your next tool call (or ALL DONE if finished) according to the Qwen-PP protocol.\n\n` +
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
      logAuditEvent("MULTI_PART_SEND", `Sending chunk ${partNum}/${total} (${chunks[currentIdx].length} chars)`);

      const attemptInjectChunk = (retries = 4) => {
        if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
        const success = adapter.injectPrompt(formattedPart);
        if (!success && retries > 0) {
          setTimeout(() => attemptInjectChunk(retries - 1), 250);
        } else if (success) {
          scheduleAutoSend(formattedPart);
        } else {
          stopAutoSend(`DOM contract failure: Failed to inject chunk ${partNum}/${total}`);
        }
      };
      attemptInjectChunk();
    }

    function isContextValid(): boolean {
      try {
        return !!chrome?.runtime?.id;
      } catch (e) {
        return false;
      }
    }

    function safeRuntimeSendMessage(msg: any): Promise<any> {
      if (!isContextValid()) return Promise.resolve(null);
      return new Promise((resolve) => {
        try {
          chrome.runtime.sendMessage(msg).then(resolve).catch(() => resolve(null));
        } catch (e) {
          resolve(null);
        }
      });
    }

    function safeStorageSet(data: any): void {
      if (!isContextValid()) return;
      try {
        chrome.storage.local.set(data);
      } catch (e) {}
    }

    function safeStorageGet(key: string): Promise<any> {
      if (!isContextValid()) return Promise.resolve({});
      return new Promise((resolve) => {
        try {
          chrome.storage.local.get(key).then(resolve).catch(() => resolve({}));
        } catch (e) {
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
        action,
        details: details ?? "",
        delayMs: delayMs ?? 0
      };
      console.info("[Qwen-PP Auto-Send Audit]", entry);
      safeStorageGet("auditLogs").then((res: any) => {
        const logs = Array.isArray(res?.auditLogs) ? res.auditLogs : [];
        logs.unshift(entry);
        if (logs.length > 100) logs.length = 100;
        safeStorageSet({ auditLogs: logs });
      });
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

      if (badge1) { badge1.textContent = badgeText; badge1.style.background = badgeBg; }
      if (badge2) { badge2.textContent = badgeText; badge2.style.background = badgeBg; }
      if (btn1) { btn1.textContent = btnText; btn1.style.background = btnBg; }
      if (btn2) { btn2.textContent = btnText; btn2.style.background = btnBg; }
    }

    function checkStopConditions(): string | null {
      if (adapter.findChallengeBanner()) return "Challenge detected (CAPTCHA)";
      if (adapter.findLoginWall()) return "Login wall detected";
      
      // Look strictly for system-level rate limit toasts/alerts outside the assistant message markdown containers
      const systemErrorEl = document.querySelector(".ant-message-error, .ant-alert-error, [data-testid='toast-error'], .system-error-banner") as HTMLElement | null;
      if (systemErrorEl && systemErrorEl.offsetWidth > 0 && systemErrorEl.offsetHeight > 0) {
        const errorText = systemErrorEl.innerText ?? "";
        if (/too many requests|rate limit|frequency exceeded/i.test(errorText)) {
          return "Suspected rate limit detected in system banner";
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
        lastToolEl.textContent = `Auto-Send Stopped: ${reason}\nFallback to manual relay enabled.`;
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

      const delayMs = Math.floor(3000 + Math.random() * 5000);
      logAuditEvent("SCHEDULED_SEND", `Scheduling send of ${promptText.length} chars`, delayMs);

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

          // First check if the prompt is already in the input and button is enabled (from the initial attemptInject)
          const clickedRightAway = adapter.clickSend();
          if (clickedRightAway) {
            logAuditEvent("AUTO_SEND_EXEC", `Automatically sent ${promptText.length} chars`, delayMs);
            updateStatusUI("AWAITING_BRAIN");
            return;
          }

          if (retries <= 0) {
            stopAutoSend("DOM contract failure: Send button not found or disabled");
            return;
          }

          // If button wasn't ready right away, re-inject the prompt and wait 350ms for React/Vue to re-render before clicking
          adapter.injectPrompt(promptText);
          setTimeout(() => {
            if (!autoSendEnabled || !autoSendActiveForRun || !armed) return;
            const clickedAfterWait = adapter.clickSend();
            if (clickedAfterWait) {
              logAuditEvent("AUTO_SEND_EXEC", `Automatically sent ${promptText.length} chars`, delayMs);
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
        overlayStatusEl.style.background = bg;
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
            .message-container, .chat-container, .messages, [class*='message-list'], [class*='conversation-body'], .response-container {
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

      // Sidebar container on the right
      const container = document.createElement("div");
      container.id = "qpp-app";
      container.style.cssText = "position:absolute;top:0;right:0;width:320px;height:100vh;background:#1a1a2e;border-left:1px solid #333;overflow:auto;pointer-events:auto;font-family:system-ui,sans-serif;padding:1rem;color:#eee;box-sizing:border-box;z-index:20;";
      shadow.appendChild(container);

      // UX Overlay covering Qwen conversation area
      const overlay = document.createElement("div");
      overlay.id = "qpp-overlay";
      overlay.style.cssText = "position:absolute;top:0;left:0;width:calc(100vw - 320px);height:calc(100vh - 140px);background:#0f1019;color:#e0e0e0;font-family:system-ui,-apple-system,sans-serif;overflow-y:auto;pointer-events:auto;display:none;padding:2rem;box-sizing:border-box;z-index:10;";
      shadow.appendChild(overlay);

      // Floating button to reopen overlay when showConversation is active and run is armed
      const overlayRestore = document.createElement("button");
      overlayRestore.id = "qpp-overlay-restore";
      overlayRestore.style.cssText = "position:absolute;top:12px;left:50%;transform:translateX(-50%);background:#2196f3;color:#fff;border:1px solid #64b5f6;border-radius:20px;padding:0.5rem 1.2rem;font-size:0.9rem;font-weight:bold;cursor:pointer;box-shadow:0 4px 16px rgba(0,0,0,0.6);z-index:30;pointer-events:auto;display:none;align-items:center;gap:0.5rem;font-family:system-ui,sans-serif;";
      overlayRestore.innerHTML = `🎯 Return to Active Run Overlay`;
      shadow.appendChild(overlayRestore);

      document.body.appendChild(host);

      container.innerHTML = `
        <button id="qpp-sidebar-restore" style="display:none;background:#1a1a2e;border:1px solid #444;border-radius:20px;color:#fff;cursor:pointer;padding:0.5rem 1rem;font-size:0.85rem;font-weight:bold;box-shadow:0 4px 12px rgba(0,0,0,0.5);align-items:center;gap:0.4rem;" title="Expand Qwen-PP Sidebar">
          ⚡ Qwen-PP <span style="font-size:0.75rem;background:#2196f3;padding:0.15rem 0.5rem;border-radius:10px;color:#fff;">Expand</span>
        </button>

        <div id="qpp-sidebar-body" style="display:block;">
          <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #333;padding-bottom:0.5rem;margin-bottom:0.8rem;">
            <h2 style="margin:0;font-size:1.2rem;color:#fff;">Qwen-PP</h2>
            <button id="qpp-sidebar-minimize" style="background:#2a2b3d;border:1px solid #444;border-radius:4px;color:#ccc;cursor:pointer;padding:0.25rem 0.6rem;font-size:0.8rem;display:flex;align-items:center;gap:0.3rem;" title="Minimize sidebar">
              Minimize <span>➖</span>
            </button>
          </div>
          <p>Interceptor: <strong id="qpp-interceptor-state">DISARMED</strong></p>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.6rem;">
            <span id="qpp-sidebar-auto-send-badge" style="background:#4caf50;color:#fff;padding:0.2rem 0.6rem;border-radius:10px;font-size:0.75rem;font-weight:bold;">AUTO-SEND ACTIVE</span>
            <button id="qpp-sidebar-auto-send-toggle" style="background:#ff9800;border:none;border-radius:4px;color:#fff;cursor:pointer;padding:0.25rem 0.6rem;font-size:0.75rem;font-weight:bold;">Pause Auto-Send</button>
          </div>
          <button id="qpp-start-run" style="padding:0.5rem 1rem;background:#2196f3;border:none;border-radius:4px;color:#fff;cursor:pointer;font-weight:bold;width:100%;">Start Run</button>
          <button id="qpp-pause" style="margin-top:0.5rem;padding:0.4rem;background:#777;border:none;border-radius:4px;color:#fff;cursor:pointer;width:100%;">Pause / Cancel</button>
          <button id="qpp-sidebar-manual-toggle" style="margin-top:0.5rem;display:block;width:100%;padding:0.4rem;background:#2a2b3d;border:1px solid #444;border-radius:4px;color:#eee;cursor:pointer;">Manual Relay Fallback</button>
          <div id="qpp-manual-panel" style="margin-top:0.5rem;border:1px solid #333;border-radius:4px;padding:0.5rem;font-size:0.8rem;display:none;">
            <p style="margin:0 0 0.4rem 0;">Manual Relay</p>
            <textarea id="qpp-manual-paste" placeholder="Paste Qwen response..." style="width:100%;height:60px;background:#111;color:#eee;border:1px solid #444;border-radius:2px;box-sizing:border-box;font-family:monospace;"></textarea>
            <button id="qpp-manual-submit" style="margin-top:0.25rem;padding:0.25rem 0.5rem;background:#2196f3;border:none;border-radius:2px;color:#fff;cursor:pointer;width:100%;">Submit</button>
          </div>
        </div>
      `;

      overlay.innerHTML = `
        <div style="max-width: 800px; margin: 0 auto;">
          <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #2a2b3d; padding-bottom: 1rem; margin-bottom: 1.5rem;">
            <div>
              <h1 style="margin: 0; font-size: 1.5rem; color: #fff;">Qwen-PP Active Run</h1>
              <div style="margin-top: 0.4rem; font-size: 0.9rem; color: #9fa0b5; display: flex; align-items: center; gap: 0.6rem;">
                <span>Status: <strong id="qpp-overlay-status" style="background: #607d8b; color: #fff; padding: 0.2rem 0.6rem; border-radius: 12px; font-weight: bold; font-size: 0.8rem;">DISARMED</strong></span>
                <span id="qpp-overlay-auto-send-badge" style="background: #4caf50; color: #fff; padding: 0.2rem 0.6rem; border-radius: 12px; font-weight: bold; font-size: 0.8rem;">AUTO-SEND ACTIVE</span>
                <button id="qpp-overlay-auto-send-toggle" style="background: #ff9800; border: none; border-radius: 4px; color: #fff; cursor: pointer; padding: 0.2rem 0.6rem; font-size: 0.8rem; font-weight: bold;">Pause Auto-Send</button>
              </div>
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

          <div style="margin-bottom: 1.5rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;">
              <h3 style="margin: 0; font-size: 1.1rem; color: #ddd;">Last Tool Call & Result</h3>
              <button id="qpp-overlay-manual-btn" style="background: #2a2b3d; color: #e0e0e0; border: 1px solid #44455e; padding: 0.3rem 0.8rem; border-radius: 4px; cursor: pointer; font-size: 0.85rem;">
                Toggle Manual Relay
              </button>
            </div>
            <div id="qpp-overlay-last-tool" style="background: #181926; border: 1px solid #2a2b3d; border-radius: 6px; padding: 1rem; font-family: monospace; font-size: 0.9rem; white-space: pre-wrap; word-break: break-all; min-height: 80px; color: #a6e22e;">No tool execution recorded yet...</div>
          </div>

          <div id="qpp-overlay-manual-panel" style="background: #181926; border: 1px solid #32334a; border-radius: 6px; padding: 1rem; display: none;">
            <h4 style="margin: 0 0 0.5rem 0; color: #fff;">Manual Relay Fallback</h4>
            <p style="margin: 0 0 0.5rem 0; font-size: 0.85rem; color: #9fa0b5;">If automatic capture is delayed or fails, paste Qwen's response below and submit.</p>
            <textarea id="qpp-overlay-manual-paste" placeholder="Paste Qwen response here..." style="width: 100%; height: 80px; background: #0f1019; color: #eee; border: 1px solid #44455e; border-radius: 4px; padding: 0.5rem; font-family: monospace; font-size: 0.85rem; box-sizing: border-box;"></textarea>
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
        safeRuntimeSendMessage({ type: "start_run" }).then((res: any) => {
          if (res?.runId) {
            armed = true;
            currentRunId = res.runId;
            currentNonce = res.nonce ?? null;
            updateStatusUI("PROMPT_BUILDING");
            safeStorageSet({ armed: true, runId: res.runId, nonce: currentNonce });
            armInterceptor(res.runId, currentNonce, true /* shouldInjectPrompt */);
          }
        });
      });

      getEl("qpp-pause")?.addEventListener("click", () => {
        if (!isContextValid()) return;
        safeStorageGet("runId").then((r: any) => {
          safeRuntimeSendMessage({ type: "cancel_run", runId: currentRunId ?? r?.runId });
        });
        disarmInterceptor();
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
        safeRuntimeSendMessage({ type: "manual_relay", responseText: text });
        updateStatusUI("TOOL_EXECUTING");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) lastToolEl.textContent = "Manual Relay Submitted:\n" + text;
        const ta1 = getEl("qpp-manual-paste") as HTMLTextAreaElement;
        const ta2 = getEl("qpp-overlay-manual-paste") as HTMLTextAreaElement;
        if (ta1) ta1.value = "";
        if (ta2) ta2.value = "";
      };
      getEl("qpp-manual-submit")?.addEventListener("click", () => submitManualRelay("qpp-manual-paste"));
      getEl("qpp-overlay-manual-submit")?.addEventListener("click", () => submitManualRelay("qpp-overlay-manual-paste"));
    }

    function armInterceptor(runId: string, nonce?: string | null, shouldInjectPrompt?: boolean) {
      if (observerCleanup) {
        observerCleanup();
        observerCleanup = null;
      }
      armed = true;
      currentRunId = runId;
      if (nonce !== undefined) currentNonce = nonce;
      adapter = new QwenDomAdapter();

      isSidebarMinimized = true;
      updateSidebarSize();
      updateOverlayVisibility();

      if (shouldInjectPrompt) {
        updateStatusUI("PROMPT_BUILDING");
        const systemPrompt = [
          `You are a helpful coding assistant. I have a local project, and I can run commands on my machine for you. When you need to see a file, search for text, list directories, or get git status, just output a simple JSON request like this:`,
          ``,
          `{"nonce": "${currentNonce ?? ''}", "tool":"repo.list_files","parameters":{"directory":"."}}`,
          ``,
          `I will run that tool on my local machine and paste the result back. Then you can continue with the next step.`,
          ``,
          `Available tools I can run:`,
          `- repo.list_files(directory) – List files in a directory`,
          `- repo.read_file(path) – Read a file`,
          `- repo.read_range(path, start, end) – Read specific lines`,
          `- repo.search_text(pattern, path?) – Search for text`,
          `- git.status() – Show git status`,
          `- git.diff() – Show unstaged diff`,
          `- memory.store(content, type?, scope?, title?) – Save a note`,
          `- memory.retrieve(query?) – Find saved notes`,
          `- memory.forget(id) – Delete a note`,
          `- artifact.store(content) – Save a file content`,
          `- artifact.get(hash) – Get a saved file`,
          ``,
          `Now, please do the following tasks step by step. After each step, wait for me to give you the result before moving on.`,
          ``,
          `Tasks:`,
          `1. List all files in the root directory.`,
          `2. Read the file "README.md" and tell me its first line.`,
          `3. Search for the word "safety" in all files.`,
          `4. Read lines 5-10 of "pyproject.toml".`,
          `5. Store a memory: "Test completed successfully".`,
          ``,
          `Start with task 1. Output only the JSON for the first tool call.`
        ].join("\n");

        const attemptInject = (retries = 4) => {
          const success = adapter.injectPrompt(systemPrompt);
          if (!success && retries > 0) {
            setTimeout(() => attemptInject(retries - 1), 250);
          } else if (success) {
            updateStatusUI("AWAITING_BRAIN");
            if (autoSendEnabled && autoSendActiveForRun) {
              scheduleAutoSend(systemPrompt);
            }
          } else {
            updateStatusUI("AWAITING_BRAIN");
            stopAutoSend("DOM contract failure: Failed to inject initial prompt");
          }
        };
        setTimeout(() => attemptInject(), 100);
      } else if (runStatus === "DISARMED") {
        updateStatusUI("AWAITING_BRAIN");
      }

      observerCleanup = adapter.observeResponse((text) => {
        if (!isContextValid()) {
          if (observerCleanup) { observerCleanup(); observerCleanup = null; }
          return;
        }
        safeRuntimeSendMessage({ type: "manual_relay", responseText: text });
        updateStatusUI("TOOL_EXECUTING");
        const lastToolEl = getEl("qpp-overlay-last-tool");
        if (lastToolEl) lastToolEl.textContent = "Observed Response Captured:\n" + text;
      }, (isStreaming) => {
        if (isStreaming) {
          updateStatusUI("STREAMING");
        }
      });

      // Hide manual panel by default when auto-capture is active
      const manualPanel1 = getEl("qpp-manual-panel");
      const manualPanel2 = getEl("qpp-overlay-manual-panel");
      if (manualPanel1) manualPanel1.style.display = "none";
      if (manualPanel2) manualPanel2.style.display = "none";
    }

    function disarmInterceptor() {
      armed = false;
      autoSendActiveForRun = false;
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

    try {
      chrome.runtime.onMessage.addListener((msg) => {
        if (!isContextValid()) return;
        if (msg.type === "inject_sidebar") {
          injectSidebar();
        }
        if (msg.type === "state_change") {
          if (msg.armed && msg.runId) {
            if (!armed || currentRunId !== msg.runId) {
              armed = true;
              currentRunId = msg.runId;
              if (msg.nonce) currentNonce = msg.nonce;
              safeStorageSet({ armed: true, runId: msg.runId, nonce: currentNonce });
              armInterceptor(msg.runId, currentNonce, false);
            }
          } else if (!msg.armed) {
            disarmInterceptor();
          }
        }
      if (msg.type === "daemon_message") {
        const payload = msg.payload;
        if (payload.type === "multi_part_ack" || payload.type === "final_answer" || payload.type === "parse_error" || payload.type === "parsed_response") {
          if (pendingChunksQueue && pendingChunksQueue.currentIdx < pendingChunksQueue.chunks.length - 1) {
            consecutiveParseErrors = 0;
            pendingChunksQueue.currentIdx++;
            logAuditEvent("MULTI_PART_ACK", `Received acknowledgment for chunk ${pendingChunksQueue.currentIdx}/${pendingChunksQueue.chunks.length}. Queueing next...`);
            setTimeout(() => sendNextChunk(), 800);
            return;
          } else if (pendingChunksQueue && pendingChunksQueue.currentIdx === pendingChunksQueue.chunks.length - 1) {
            pendingChunksQueue = null;
          }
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
        } else if (payload.type === "parsed_response") {
          consecutiveParseErrors = 0;
          updateStatusUI("TOOL_EXECUTING");
          const lastToolEl = getEl("qpp-overlay-last-tool");
          if (lastToolEl) {
            lastToolEl.textContent = "Parsed Response:\n" + JSON.stringify(payload.parsed, null, 2);
          }
          if (payload.turn !== undefined) {
            updateTurnUI(payload.turn, payload.budget ?? budgetCount);
          }
        } else if (payload.type === "parse_error") {
          updateStatusUI("ERROR");
          const lastToolEl = getEl("qpp-overlay-last-tool");
          if (lastToolEl) {
            lastToolEl.textContent = "Parse Error:\n" + payload.error;
          }
          consecutiveParseErrors++;
          if (consecutiveParseErrors >= 2) {
            stopAutoSend("Repeated parse failure (2 consecutive errors)");
          }
        } else if (payload.type === "tool_result") {
          consecutiveParseErrors = 0;
          updateStatusUI("AWAITING_BRAIN");
          const res = payload.result;
          const content = (res && typeof res === "object" && res.content !== undefined)
            ? res.content
            : (typeof res === "string" ? res : JSON.stringify(res, null, 2));
          const toolName = payload.tool_name ?? payload.tool ?? "tool";
          const lastToolEl = getEl("qpp-overlay-last-tool");
          if (lastToolEl) {
            lastToolEl.textContent = `Tool Result (${toolName}):\n` + content;
          }
          if (payload.turn !== undefined) {
            updateTurnUI(payload.turn, payload.budget ?? budgetCount);
          }
          if (autoSendEnabled && autoSendActiveForRun && armed) {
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
            lastToolEl.textContent = `Tool Error (${toolName}):\n` + (payload.error ?? JSON.stringify(payload, null, 2));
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
            lastToolEl.textContent = "Final Answer:\n" + (payload.text ?? "");
          }
          autoSendActiveForRun = false;
          if (autoSendTimer) { clearTimeout(autoSendTimer); autoSendTimer = null; }
          pendingAutoSend = null;
          pendingChunksQueue = null;
          updateAutoSendUI();
          logAuditEvent("RUN_COMPLETE", "Final answer received, auto-send stopped");
        }
      }
    });
    } catch (e) {}

    injectSidebar();
    safeStorageGet("auto_send_enabled").then((res: any) => {
      autoSendEnabled = res.auto_send_enabled !== false;
      updateAutoSendUI();
    });
  }
});