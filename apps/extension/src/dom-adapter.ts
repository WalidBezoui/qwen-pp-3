import type { DomAdapter, SelectorStrategy, SelectorConfig } from "./dom-adapter";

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
    const cfg = SELECTOR_CONFIGS[this.strategyIndex];
    return this.queryAll(cfg.selectors) ?? this.queryAll(cfg.fallbackSelectors ?? cfg.selectors);
  }

  findSendButton(): HTMLElement | null {
    return this.query("[aria-label='Send']") ?? this.query("button[type='submit']") ?? this.query(".send-button");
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
    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set;
    if (nativeSetter) {
      nativeSetter.call(ta, text);
    } else {
      (ta as any).value = text;
    }
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    ta.dispatchEvent(new Event("change", { bubbles: true }));
    // Verify
    return (ta as HTMLTextAreaElement).value === text || (ta as HTMLTextAreaElement).value.includes(text);
  }

  readResponseText(): string {
    const lastMessage = document.querySelector(".message:last-child") ?? document.querySelector(".response-container");
    return (lastMessage as HTMLElement)?.innerText ?? "";
  }

  isStreaming(): boolean {
    return !!this.findStopButton();
  }

  isComplete(): boolean {
    return !this.isStreaming() && !!this.readResponseText();
  }

  observeResponse(callback: (text: string) => void): () => void {
    this.observer = new MutationObserver((mutations) => {
      for (const m of mutations) {
        if (m.type === "childList" || m.type === "characterData") {
          const text = this.readResponseText();
          if (text) callback(text);
        }
      }
    });
    const container = document.querySelector(".message-container") ?? document.body;
    this.observer.observe(container, { childList: true, subtree: true, characterData: true });
    return () => {
      this.observer?.disconnect();
      this.observer = null;
    };
  }
}
