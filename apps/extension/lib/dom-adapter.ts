export type SelectorStrategy = "data-attribute" | "aria-label" | "placeholder" | "role" | "visible-text" | "dom-heuristic";

export interface SelectorConfig {
  strategy: SelectorStrategy;
  selectors: string[];
  fallbackSelectors?: string[];
}

export interface DomAdapter {
  getSelectorStrategy(): SelectorStrategy;
  findTextarea(): HTMLElement | null;
  findSendButton(): HTMLElement | null;
  findStopButton(): HTMLElement | null;
  findCopyButton(): HTMLElement | null;
  findLoginWall(): HTMLElement | null;
  findChallengeBanner(): HTMLElement | null;
  injectPrompt(text: string): boolean;
  clickSend(): boolean;
  stripAbComparison(text: string): string;
  readResponseText(): string;
  isStreaming(): boolean;
  isComplete(): boolean;
  observeResponse(callback: (text: string) => void, onStreamingChange?: (isStreaming: boolean) => void): () => void;
}

export const SELECTOR_CONFIGS: SelectorConfig[] = [
  {
    strategy: "data-attribute",
    selectors: ["[data-testid='chat-input']", "[data-role='input']"],
  },
  {
    strategy: "aria-label",
    selectors: ["[aria-label='Type a message']", "[aria-label='Message input']"],
  },
  {
    strategy: "placeholder",
    selectors: ["textarea[placeholder*='message']", "textarea[placeholder*='prompt']"],
  },
  {
    strategy: "role",
    selectors: ["[role='textbox']", "[contenteditable='true']"],
  },
  {
    strategy: "visible-text",
    selectors: [
      ".chat-input textarea",
      ".message-box textarea",
      ".prompt-area textarea",
    ],
  },
  {
    strategy: "dom-heuristic",
    selectors: [
      "textarea",
      ".input-area textarea",
    ],
    fallbackSelectors: ["textarea", ".textarea"],
  },
];

export class QwenDomAdapter implements DomAdapter {
  private observer: MutationObserver | null = null;
  private strategyIndex = 0;

  getSelectorStrategy(): SelectorStrategy {
    return SELECTOR_CONFIGS[this.strategyIndex]?.strategy ?? "data-attribute";
  }

  private isElementVisible(el: HTMLElement | null): boolean {
    if (!el || !el.isConnected) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  private query(selector: string): HTMLElement | null {
    return document.querySelector(selector) as HTMLElement | null;
  }

  private queryAll(selectors: string[]): HTMLElement | null {
    for (const s of selectors) {
      const el = this.query(s);
      if (el) return el;
    }
    return null;
  }

  findTextarea(): HTMLElement | null {
    const resolveInput = (el: HTMLElement | null): HTMLElement | null => {
      if (!el) return null;
      if (el.tagName === "TEXTAREA" || el.tagName === "INPUT" || el.getAttribute("contenteditable") === "true" || el.getAttribute("role") === "textbox") {
        return el;
      }
      const inner = el.querySelector("textarea, input[type='text'], [contenteditable='true'], [role='textbox']") as HTMLElement | null;
      return inner || el;
    };

    // Gather all candidate input elements from all selectors
    const candidates: HTMLElement[] = [];
    const allSelectors = [
      ...SELECTOR_CONFIGS.flatMap(c => c.selectors),
      "textarea",
      "[contenteditable='true']",
      "[role='textbox']",
      "input[type='text']"
    ];

    for (const sel of allSelectors) {
      const elements = Array.from(document.querySelectorAll(sel)) as HTMLElement[];
      for (const raw of elements) {
        const resolved = resolveInput(raw);
        if (resolved && this.isElementVisible(resolved) && !candidates.includes(resolved)) {
          candidates.push(resolved);
        }
      }
    }

    if (candidates.length === 0) return null;
    // Prefer the last visible candidate in DOM order (as the conversation input bar is positioned at the bottom)
    return candidates[candidates.length - 1];
  }

  findSendButton(): HTMLElement | null {
    const activeTa = this.findTextarea();
    
    // Strategy 1: Look inside the active textarea's container tree
    if (activeTa) {
      let parent: HTMLElement | null = activeTa.parentElement;
      let depth = 0;
      while (parent && depth < 6) {
        const containerBtn = parent.querySelector(
          "[aria-label*='Send' i], [data-testid*='send' i], button[type='submit'], .send-button, .send-btn, button[class*='send' i], button:has(svg)"
        ) as HTMLElement | null;
        if (containerBtn && this.isElementVisible(containerBtn)) {
          return containerBtn;
        }
        parent = parent.parentElement;
        depth++;
      }
    }

    // Strategy 2: Global document search for all visible candidate send buttons
    const sendSelectors = [
      "[aria-label*='Send' i]",
      "[data-testid*='send' i]",
      "button[type='submit']",
      ".send-button",
      ".send-btn",
      "button[class*='send' i]"
    ];

    for (const sel of sendSelectors) {
      const buttons = Array.from(document.querySelectorAll(sel)) as HTMLElement[];
      for (const btn of buttons) {
        if (this.isElementVisible(btn)) {
          return btn;
        }
      }
    }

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

    // Fallback Strategy: Dispatch Enter key on the active textarea directly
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
    return this.query("[aria-label='Stop generating']") ?? this.query(".stop-button");
  }

  findCopyButton(): HTMLElement | null {
    return this.query("[aria-label='Copy']") ?? this.query(".copy-button");
  }

  findLoginWall(): HTMLElement | null {
    return this.query(".login-wall") ?? this.query("[data-testid='login-wall']") ?? this.query(".challenge-banner");
  }

  findChallengeBanner(): HTMLElement | null {
    return this.query(".challenge-banner") ?? this.query("[data-testid='challenge']");
  }

  injectPrompt(text: string): boolean {
    const ta = this.findTextarea();
    if (!ta) return false;

    ta.focus();

    // Check if there's existing user text so we prepend prompt instead of wiping out their prompt
    let existingText = "";
    if (ta instanceof HTMLTextAreaElement || ta instanceof HTMLInputElement) {
      existingText = ta.value || "";
    } else {
      existingText = ta.innerText || ta.textContent || "";
    }
    const finalContent = existingText.trim() &&
      !existingText.includes("[Qwen-PP Protocol") &&
      !existingText.includes(text.substring(0, Math.min(40, text.length)))
      ? `${text}\n\nUser Task: ${existingText.trim()}`
      : text;

    if (ta instanceof HTMLTextAreaElement || ta instanceof HTMLInputElement || ta.tagName === "TEXTAREA" || ta.tagName === "INPUT") {
      try {
        if (document.activeElement === ta && typeof document.execCommand === "function") {
          ta.select();
          document.execCommand("insertText", false, finalContent);
        }
      } catch (e) {}

      const tracker = (ta as any)._valueTracker;
      if (tracker && typeof tracker.setValue === "function") {
        tracker.setValue("");
      }
      const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set ?? Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set;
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
      } catch (e) {}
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
    } catch (e) {}
    ta.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, key: "Enter", code: "Enter" }));
    ta.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true, cancelable: true, key: "Enter", code: "Enter" }));

    // Verify successful injection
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

  readResponseText(): string {
    const candidates = [
      ...Array.from(document.querySelectorAll("[data-message-author-role='assistant'], [data-role='assistant'], [class*='assistant-message'], [class*='message-assistant']")),
      ...Array.from(document.querySelectorAll(".message:last-child, .response-container, .chat-message:last-child, [class*='msg-content']:last-child")),
      ...Array.from(document.querySelectorAll(".markdown-body, .prose"))
    ];
    let lastContainer: HTMLElement | null = null;
    if (candidates.length > 0) {
      lastContainer = candidates[candidates.length - 1] as HTMLElement;
    } else {
      lastContainer = document.querySelector(".message:last-child") as HTMLElement ?? document.body;
    }
    if (!lastContainer) return "";

    const abCards = Array.from(document.querySelectorAll("[class*='card'], [class*='panel'], [class*='response'], div")).filter(el => {
      const txt = (el as HTMLElement).innerText || el.textContent || "";
      return txt.includes("Response 1") && txt.includes("I prefer this response") && !txt.includes("Response 2");
    });
    if (abCards.length > 0 && (lastContainer.innerText || "").includes("Response 2")) {
      lastContainer = abCards[0] as HTMLElement;
    }

    const codeElements = Array.from(lastContainer.querySelectorAll("pre code, pre, .code-block code, [class*='code-content']"));
    for (const codeEl of codeElements) {
      let rawCode = (codeEl as HTMLElement).innerText || codeEl.textContent || "";
      rawCode = this.stripAbComparison(rawCode.replace(/\u00A0/g, " ").replace(/[\u200B-\u200D\uFEFF]/g, ""));
      if (rawCode.includes('"tool"') || rawCode.includes('"nonce"')) {
        let cleanedCode = rawCode.split("\n").map(line => {
          return line.replace(/^\s*\d+\s*(?=[{"}\]a-zA-Z_`0-9-]+)/, "").replace(/^\s*\d+\s*$/, "").replace(/^(json|javascript|python|bash)\s*/i, "");
        }).filter(line => line.trim().length > 0).join("\n");
        cleanedCode = cleanedCode.replace(/^\s*\d+(?=\{)/, "").replace(/^\s*\d+(?=```)/, "").trim();
        return cleanedCode;
      }
    }

    let rawText = lastContainer.innerText || lastContainer.textContent || "";
    rawText = this.stripAbComparison(rawText.replace(/\u00A0/g, " ").replace(/[\u200B-\u200D\uFEFF]/g, ""));
    let cleanedText = rawText.split("\n").map(line => {
      return line.replace(/^\s*\d+\s*(?=[{"}\]a-zA-Z_`0-9-]+)/, "").replace(/^\s*\d+\s*$/, "").replace(/^(json|javascript|python|bash)\s*/i, "");
    }).filter(line => line.trim().length > 0).join("\n");
    cleanedText = cleanedText.replace(/^\s*\d+(?=\{)/, "").replace(/^\s*\d+(?=```)/, "").trim();
    return cleanedText;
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
      } catch (e) {
        if (this.observer) { this.observer.disconnect(); this.observer = null; }
        if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
        return;
      }

      const currentlyStreaming = this.isStreaming();
      if (currentlyStreaming !== wasStreaming) {
        wasStreaming = currentlyStreaming;
        if (onStreamingChange) onStreamingChange(currentlyStreaming);
      }

      if (currentlyStreaming) {
        return;
      }

      if (this.isComplete()) {
        const text = this.readResponseText();
        if (text && text !== lastReportedText) {
          lastReportedText = text;
          callback(text);
        }
      }
    };

    this.observer = new MutationObserver(() => checkState());
    const container = document.querySelector(".message-container") ?? document.body;
    this.observer.observe(container, { childList: true, subtree: true, characterData: true });

    let pollTimer: any = setInterval(() => checkState(), 500);

    return () => {
      if (this.observer) {
        this.observer.disconnect();
        this.observer = null;
      }
      if (pollTimer) {
        clearInterval(pollTimer);
        pollTimer = null;
      }
    };
  }
}
