import { BaseDomAdapter } from "./base";
import { DeepSeekProvider } from "../providers/deepseek";
import { ProviderId } from "../providers/types";

export class DeepSeekDomAdapter extends BaseDomAdapter {
  constructor() {
    super(DeepSeekProvider);
  }

  getProviderId(): ProviderId {
    return 'deepseek';
  }

  // DeepSeek specific quirks:

  // DeepSeek may have DeepThink toggle — we must not click it accidentally
  // Our send button search already prefers near textarea, but we add extra safety
  findSendButton(): HTMLElement | null {
    const base = super.findSendButton();
    if (base) {
      const txt = (base.textContent || base.getAttribute("aria-label") || "").toLowerCase();
      // Avoid DeepThink toggle if it was mistaken as send
      if (txt.includes("deepthink") || txt.includes("deep think")) {
        // try next candidate
        const candidates = this.queryAllVisible(this.provider.selectorOverrides.sendButton);
        for (const c of candidates.reverse()) {
          const ct = (c.textContent || c.getAttribute("aria-label") || "").toLowerCase();
          if (!ct.includes("deepthink")) return c;
        }
      }
      return base;
    }
    return null;
  }

  // DeepSeek streaming indicator may have different selectors
  isStreaming(): boolean {
    const stop = this.findStopButton();
    if (stop) return true;
    // Additional heuristic: check for "Stop" text button visible
    try {
      const btns = Array.from(document.querySelectorAll("button")) as HTMLElement[];
      for (const b of btns) {
        if (!this.isElementVisible(b)) continue;
        const t = (b.innerText || "").toLowerCase();
        if (t.includes("stop generating") || t === "stop") return true;
      }
    } catch {}
    return false;
  }

  readResponseText(): string {
    const raw = super.readResponseText();
    // For DeepSeek, if response contains thinking tags, we still want JSON extraction to work
    // But final answer presentation should strip thinking
    // The base already strips ab comparison; we also strip thinking for cleaner read,
    // however we preserve JSON inside code fences if present (handled in base code-block path)
    // So we return raw (with potential thinking) — base observer will handle parse stripping separately
    // For final answer UI, strip wrapper:
    if (raw.includes("<think>") && raw.includes('"tool"')) {
      // If it's a tool call with thinking prefix, strip thinking before returning to keep tool json visible
      return raw.replace(/<think>[\s\S]*?<\/think>/gi, "").trim();
    }
    return raw;
  }

  stripProviderWrapper(text: string): string {
    // Enhanced stripping: includes alternative markers
    let cleaned = super.stripProviderWrapper(text);
    // Extra DeepSeek markers: sometimes uses <thought> etc already covered, but also check for markdown thought blocks
    cleaned = cleaned.replace(/^.*?(thinking|thought).*?\n/gi, "").trim();
    return cleaned;
  }
}
