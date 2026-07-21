/**
 * BaseDomAdapter — shared generic-scan logic for all providers.
 * Implements resilient heuristics, visibility checks, injection, observer.
 * Provider-specific adapters supply selectors + small overrides.
 */
import { BrainProviderDefinition } from "../providers/types";

export type SelectorStrategy = "data-attribute" | "aria-label" | "placeholder" | "role" | "visible-text" | "dom-heuristic";

export interface SelectorConfig {
  strategy: SelectorStrategy;
  selectors: string[];
  fallbackSelectors?: string[];
}

export interface DomAdapter {
  getProviderId(): import("../providers/types").ProviderId;
  getSelectorStrategy(): SelectorStrategy;
  findTextarea(): HTMLElement | null;
  findSendButton(): HTMLElement | null;
  findStopButton(): HTMLElement | null;
  findCopyButton(): HTMLElement | null;
  findLoginWall(): HTMLElement | null;
  findChallengeBanner(): HTMLElement | null;
  findRateLimitBanner(): HTMLElement | null;
  injectPrompt(text: string): boolean;
  clickSend(): boolean;
  stripAbComparison(text: string): string;
  stripProviderWrapper(text: string): string; // strips <think> etc.
  readResponseText(): string;
  isStreaming(): boolean;
  isComplete(): boolean;
  observeResponse(callback: (text: string) => void, onStreamingChange?: (isStreaming: boolean) => void): () => void;
}

export abstract class BaseDomAdapter implements DomAdapter {
  protected observer: MutationObserver | null = null;
  protected strategyIndex = 0;
  protected provider: BrainProviderDefinition;
  protected selectorConfigs: SelectorConfig[] = [];

  constructor(provider: BrainProviderDefinition) {
    this.provider = provider;
    this.selectorConfigs = this.buildSelectorConfigs();
  }

  abstract getProviderId(): import("../providers/types").ProviderId;

  getSelectorStrategy(): SelectorStrategy {
    return this.selectorConfigs[this.strategyIndex]?.strategy ?? "data-attribute";
  }

  protected buildSelectorConfigs(): SelectorConfig[] {
    const s = this.provider.selectorOverrides;
    return [
      { strategy: "data-attribute", selectors: [...(s.textarea || []), ...(s.sendButton || [])] },
      { strategy: "aria-label", selectors: s.sendButton || [] },
      { strategy: "placeholder", selectors: s.textarea || [] },
      { strategy: "role", selectors: ["[role='textbox']", "[contenteditable='true']"] },
      { strategy: "visible-text", selectors: s.responseContainer || [] },
      { strategy: "dom-heuristic", selectors: ["textarea", ".input-area textarea"], fallbackSelectors: ["textarea", ".textarea"] },
    ];
  }

  protected isElementVisible(el: HTMLElement | null): boolean {
    if (!el || !el.isConnected) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  protected query(selector: string): HTMLElement | null {
    try {
      return document.querySelector(selector) as HTMLElement | null;
    } catch {
      // Invalid selector (e.g. :has(text) in some browsers) — ignore
      return null;
    }
  }

  protected queryAll(selectors: string[]): HTMLElement[] {
    const results: HTMLElement[] = [];
    for (const sel of selectors) {
      try {
        const els = Array.from(document.querySelectorAll(sel)) as HTMLElement[];
        results.push(...els);
      } catch {
        // ignore invalid selector
      }
    }
    return results;
  }

  protected queryAllVisible(selectors: string[]): HTMLElement[] {
    return this.queryAll(selectors).filter(el => this.isElementVisible(el));
  }

  findTextarea(): HTMLElement | null {
    const resolveInput = (el: HTMLElement | null): HTMLElement | null => {
      if (!el) return null;
      if (el.tagName === "TEXTAREA" || el.tagName === "INPUT" || el.getAttribute("contenteditable") === "true" || el.getAttribute("role") === "textbox") {
        return el;
      }
      try {
        const inner = el.querySelector("textarea, input[type='text'], [contenteditable='true'], [role='textbox']") as HTMLElement | null;
        return inner || el;
      } catch {
        return el;
      }
    };

    const allSelectors = [
      ...(this.provider.selectorOverrides.textarea || []),
      "textarea",
      "[contenteditable='true']",
      "[role='textbox']",
      "input[type='text']"
    ];

    const candidates: HTMLElement[] = [];
    for (const sel of allSelectors) {
      try {
        const elements = Array.from(document.querySelectorAll(sel)) as HTMLElement[];
        for (const raw of elements) {
          const resolved = resolveInput(raw);
          if (resolved && this.isElementVisible(resolved) && !candidates.includes(resolved)) {
            candidates.push(resolved);
          }
        }
      } catch {}
    }

    if (candidates.length === 0) return null;
    // Prefer last visible candidate (input bar usually at bottom)
    return candidates[candidates.length - 1];
  }

  findSendButton(): HTMLElement | null {
    const activeTa = this.findTextarea();

    if (activeTa) {
      let parent: HTMLElement | null = activeTa.parentElement;
      let depth = 0;
      while (parent && depth < 6) {
        const selectors = this.provider.selectorOverrides.sendButton || [];
        for (const sel of selectors) {
          try {
            const btn = parent.querySelector(sel) as HTMLElement | null;
            if (btn && this.isElementVisible(btn)) return btn;
          } catch {}
        }
        parent = parent.parentElement;
        depth++;
      }
    }

    const visible = this.queryAllVisible(this.provider.selectorOverrides.sendButton || []);
    if (visible.length > 0) return visible[visible.length - 1];
    return null;
  }

  clickSend(): boolean {
    const btn = this.findSendButton();
    if (btn && this.isElementVisible(btn)) {
      const isDisabled = (btn as HTMLButtonElement).disabled ||
        btn.getAttribute("aria-disabled") === "true" ||
        btn.classList.contains("disabled");
      if (!isDisabled) {
        btn.click();
        return true;
      }
    }
    const ta = this.findTextarea();
    if (ta && this.isElementVisible(ta)) {
      ta.focus();
      ta.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, key: "Enter", code: "Enter", keyCode: 13, which: 13 }));
      ta.dispatchEvent(new KeyboardEvent("keypress", { bubbles: true, cancelable: true, key: "Enter", code: "Enter", keyCode: 13, which: 13 }));
      ta.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true, cancelable: true, key: "Enter", code: "Enter", keyCode: 13, which: 13 }));
      return true;
    }
    return false;
  }

  findStopButton(): HTMLElement | null {
    const visible = this.queryAllVisible(this.provider.selectorOverrides.stopButton || []);
    return visible[0] || null;
  }

  findCopyButton(): HTMLElement | null {
    const visible = this.queryAllVisible(this.provider.selectorOverrides.copyButton || []);
    return visible[0] || null;
  }

  findLoginWall(): HTMLElement | null {
    const els = this.queryAll(this.provider.selectorOverrides.loginWall || []);
    for (const el of els) {
      if (!this.isElementVisible(el)) continue;
      const txt = (el.innerText || el.textContent || "").toLowerCase();
      // Generic heuristic: visible overlay containing login keyword
      if (txt.includes("log in") || txt.includes("sign in") || txt.includes("authenticate") || el.getAttribute("role") === "dialog") {
        return el;
      }
      // If selector is specific modal, any visible match counts
      if (el.className.includes("login-modal") || el.className.includes("auth-modal")) {
        return el;
      }
    }
    // Fallback: any selector visible even without text (provider-specific)
    const visibleFallback = this.queryAllVisible(this.provider.selectorOverrides.loginWall || []);
    return visibleFallback[0] || null;
  }

  findChallengeBanner(): HTMLElement | null {
    const visible = this.queryAllVisible(this.provider.selectorOverrides.challengeBanner || []);
    return visible[0] || null;
  }

  findRateLimitBanner(): HTMLElement | null {
    const visible = this.queryAllVisible(this.provider.selectorOverrides.rateLimitBanner || []);
    return visible[0] || null;
  }

  injectPrompt(text: string): boolean {
    const ta = this.findTextarea();
    if (!ta) return false;
    ta.focus();

    let existingText = "";
    if (ta instanceof HTMLTextAreaElement || ta instanceof HTMLInputElement) {
      existingText = ta.value || "";
    } else {
      existingText = ta.innerText || ta.textContent || "";
    }
    const finalContent = existingText.trim() &&
      !existingText.includes("[QPP Protocol") &&
      !existingText.includes(text.substring(0, Math.min(40, text.length)))
      ? `${text}\n\nUser Task: ${existingText.trim()}`
      : text;

    if (ta instanceof HTMLTextAreaElement || ta instanceof HTMLInputElement || ta.tagName === "TEXTAREA" || ta.tagName === "INPUT") {
      try {
        if (document.activeElement === ta && typeof document.execCommand === "function") {
          (ta as HTMLTextAreaElement).select();
          document.execCommand("insertText", false, finalContent);
        }
      } catch {}
      const tracker = (ta as any)._valueTracker;
      if (tracker && typeof tracker.setValue === "function") {
        tracker.setValue("");
      }
      const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set ??
        Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set;
      if (nativeSetter && (ta instanceof HTMLTextAreaElement || ta instanceof HTMLInputElement)) {
        nativeSetter.call(ta, finalContent);
      } else {
        (ta as any).value = finalContent;
      }
    } else {
      try {
        if (document.activeElement === ta && typeof document.execCommand === "function") {
          document.execCommand("selectAll", false);
          document.execCommand("insertText", false, finalContent);
        }
      } catch {}
      if ((ta.innerText || ta.textContent || "") !== finalContent) {
        ta.innerText = finalContent;
        ta.textContent = finalContent;
      }
    }

    ta.dispatchEvent(new Event("focus", { bubbles: true }));
    ta.dispatchEvent(new Event("input", { bubbles: true, cancelable: true }));
    ta.dispatchEvent(new Event("change", { bubbles: true, cancelable: true }));
    try {
      ta.dispatchEvent(new InputEvent("input", { bubbles: true, cancelable: true, inputType: "insertText", data: finalContent }));
    } catch {}
    ta.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, key: "Enter", code: "Enter" }));
    ta.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true, cancelable: true, key: "Enter", code: "Enter" }));

    const verifyText = (ta instanceof HTMLTextAreaElement || ta instanceof HTMLInputElement) ? ta.value : (ta.innerText || ta.textContent || "");
    return verifyText.includes(text.substring(0, Math.min(30, text.length)));
  }

  stripAbComparison(text: string): string {
    if (!text || typeof text !== "string") return "";
    if (text.includes("Response 1") && (text.includes("Response 2") || text.includes("I prefer this response") || text.includes("Which response do you prefer"))) {
      const m = text.match(/Response\s*1\s*([\s\S]*?)(?:I\s*prefer\s*this\s*response|Response\s*2|$)/i);
      if (m && m[1]) {
        let extracted = m[1].trim();
        extracted = extracted.replace(/Thinking\s*(?:completed|process)(?:\s*>)?\s*/gi, "").trim();
        if (extracted) return extracted;
      }
    }
    return text;
  }

  stripProviderWrapper(text: string): string {
    if (!text || typeof text !== "string") return "";
    let cleaned = text;
    cleaned = this.stripAbComparison(cleaned);
    // Strip <think>...</think> generic across providers — handle nested via innermost-first loop
    // Innermost pattern: no nested <think> inside
    const innerThink = /<think>(?:(?!<think>)[\s\S])*?<\/think>/gi;
    const innerThought = /<thought>(?:(?!<thought>)[\s\S])*?<\/thought>/gi;
    const innerAlt = /◁think▷(?:(?!◁think▷)[\s\S])*?◁\/think▷/gi;
    for (let i = 0; i < 20; i++) {
      const prev = cleaned;
      cleaned = cleaned.replace(innerThink, "");
      cleaned = cleaned.replace(innerThought, "");
      cleaned = cleaned.replace(innerAlt, "");
      if (cleaned === prev) break;
    }
    // Fallback broader
    cleaned = cleaned.replace(/<think>[\s\S]*?<\/think>/gi, "");
    cleaned = cleaned.replace(/<thought>[\s\S]*?<\/thought>/gi, "");
    cleaned = cleaned.replace(/◁think▷[\s\S]*?◁\/think▷/gi, "");
    cleaned = cleaned.replace(/\u00A0/g, " ").replace(/[\u200B-\u200D\uFEFF]/g, "");
    return cleaned.trim();
  }

  readResponseText(): string {
    // Scan for code blocks containing tool/nonce first (tool call)
    const candidates = [
      ...this.queryAll(this.provider.selectorOverrides.responseContainer || []),
      ...Array.from(document.querySelectorAll(".message:last-child, .response-container, .chat-message:last-child, [class*='msg-content']:last-child, .markdown-body, .prose")) as HTMLElement[],
    ];

    let lastContainer: HTMLElement | null = null;
    if (candidates.length > 0) {
      const visible = candidates.filter(c => this.isElementVisible(c as HTMLElement));
      lastContainer = (visible[visible.length - 1] as HTMLElement) || (candidates[candidates.length - 1] as HTMLElement);
    } else {
      lastContainer = document.querySelector(".message:last-child") as HTMLElement ?? document.body as unknown as HTMLElement;
    }
    if (!lastContainer) return "";

    // AB cards
    try {
      const abCards = Array.from(document.querySelectorAll("[class*='card'], [class*='panel'], [class*='response'], div")).filter(el => {
        const txt = (el as HTMLElement).innerText || el.textContent || "";
        return txt.includes("Response 1") && txt.includes("I prefer this response") && !txt.includes("Response 2");
      });
      if (abCards.length > 0 && (lastContainer.innerText || "").includes("Response 2")) {
        lastContainer = abCards[0] as HTMLElement;
      }
    } catch {}

    // Look for code blocks with tool/nonce
    try {
      const codeElements = Array.from(lastContainer.querySelectorAll("pre code, pre, .code-block code, [class*='code-content']"));
      for (const codeEl of codeElements) {
        let rawCode = (codeEl as HTMLElement).innerText || codeEl.textContent || "";
        rawCode = this.stripAbComparison(rawCode.replace(/\u00A0/g, " ").replace(/[\u200B-\u200D\uFEFF]/g, ""));
        // Strip think tags innermost-first
        for (let i = 0; i < 10; i++) {
          const prev = rawCode;
          rawCode = rawCode.replace(/<think>(?:(?!<think>)[\s\S])*?<\/think>/gi, "");
          if (rawCode === prev) break;
        }
        if (rawCode.includes('"tool"') || rawCode.includes('"nonce"')) {
          let cleanedCode = rawCode.split("\n").map(line => {
            return line.replace(/^\s*\d+\s*(?=[{"}\\\]a-zA-Z_`0-9-]+)/, "").replace(/^\s*\d+\s*$/, "").replace(/^(json|javascript|python|bash)\s*/i, "");
          }).filter(line => line.trim().length > 0).join("\n");
          cleanedCode = cleanedCode.replace(/^\s*\d+(?=\{)/, "").replace(/^\s*\d+(?=```)/, "").trim();
          return cleanedCode;
        }
      }
    } catch {}

    try {
      let rawText = lastContainer.innerText || lastContainer.textContent || "";
      rawText = this.stripAbComparison(rawText.replace(/\u00A0/g, " ").replace(/[\u200B-\u200D\uFEFF]/g, ""));
      let cleanedText = rawText.split("\n").map(line => {
        return line.replace(/^\s*\d+\s*(?=[{"}\\\]a-zA-Z_`0-9-]+)/, "").replace(/^\s*\d+\s*$/, "").replace(/^(json|javascript|python|bash)\s*/i, "");
      }).filter(line => line.trim().length > 0).join("\n");
      cleanedText = cleanedText.replace(/^\s*\d+(?=\{)/, "").replace(/^\s*\d+(?=```)/, "").trim();
      return cleanedText;
    } catch {
      return "";
    }
  }

  isStreaming(): boolean {
    return !!this.findStopButton();
  }

  isComplete(): boolean {
    return !this.isStreaming() && !!this.readResponseText();
  }

  observeResponse(callback: (text: string) => void, onStreamingChange?: (isStreaming: boolean) => void): () => void {
    let lastReportedText = this.readResponseText();
    let wasStreaming = this.isStreaming();

    const checkState = () => {
      try {
        if (!chrome?.runtime?.id) {
          if (this.observer) { this.observer.disconnect(); this.observer = null; }
          if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
          return;
        }
      } catch {
        if (this.observer) { this.observer.disconnect(); this.observer = null; }
        if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
        return;
      }

      const currentlyStreaming = this.isStreaming();
      if (currentlyStreaming !== wasStreaming) {
        wasStreaming = currentlyStreaming;
        if (onStreamingChange) onStreamingChange(currentlyStreaming);
      }

      if (currentlyStreaming) return;

      if (this.isComplete()) {
        const text = this.readResponseText();
        if (text && text !== lastReportedText) {
          lastReportedText = text;
          callback(text);
        }
      }
    };

    this.observer = new MutationObserver(() => checkState());
    const container = document.querySelector(".message-container, .chat-container, .messages, [class*='message-list'], .chat-messages") ?? document.body;
    this.observer.observe(container, { childList: true, subtree: true, characterData: true });

    let pollTimer: any = setInterval(() => checkState(), 500);

    return () => {
      if (this.observer) { this.observer.disconnect(); this.observer = null; }
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    };
  }
}
