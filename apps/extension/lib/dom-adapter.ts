/**
 * Legacy entry-point kept for backward compat.
 * New code should import from lib/dom-adapter/{base,qwen,deepseek,index}
 */

export * from "./dom-adapter/base";
export { QwenDomAdapter } from "./dom-adapter/qwen";
export { DeepSeekDomAdapter } from "./dom-adapter/deepseek";
export { adapterFactory, detectAdapterFromUrl, getAdapterForProvider } from "./dom-adapter/index";

// For backward compat with old SELECTOR_CONFIGS import (if any)
export const SELECTOR_CONFIGS = [
  {
    strategy: "data-attribute" as const,
    selectors: ["[data-testid='chat-input']", "[data-role='input']"],
  },
  {
    strategy: "aria-label" as const,
    selectors: ["[aria-label='Type a message']", "[aria-label='Message input']"],
  },
  {
    strategy: "placeholder" as const,
    selectors: ["textarea[placeholder*='message']", "textarea[placeholder*='prompt']"],
  },
  {
    strategy: "role" as const,
    selectors: ["[role='textbox']", "[contenteditable='true']"],
  },
  {
    strategy: "visible-text" as const,
    selectors: [".chat-input textarea", ".message-box textarea", ".prompt-area textarea"],
  },
  {
    strategy: "dom-heuristic" as const,
    selectors: ["textarea", ".input-area textarea"],
    fallbackSelectors: ["textarea", ".textarea"],
  },
];
