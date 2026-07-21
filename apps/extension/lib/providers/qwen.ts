import { BrainProviderDefinition } from "./types";

export const QwenProvider: BrainProviderDefinition = {
  id: 'qwen',
  displayName: 'Qwen',
  origins: ['https://chat.qwen.ai'],
  matchPatterns: ['https://chat.qwen.ai/*'],
  tosUrl: 'https://chat.qwen.ai/tos',
  autoSendDefaults: {
    minDelayMs: 3000,
    maxDelayMs: 8000,
  },
  healthPhrases: {
    rateLimit: ['rate limit', 'too many requests', 'frequency exceeded'],
    login: ['log in', 'sign in', 'login wall'],
    challenge: ['challenge', 'captcha', 'verify you are human'],
    serverBusy: [],
  },
  selectorOverrides: {
    textarea: [
      "[data-testid='chat-input']",
      "[data-role='input']",
      "[aria-label='Type a message']",
      "[aria-label='Message input']",
      "textarea[placeholder*='message']",
      "textarea[placeholder*='prompt']",
      "[role='textbox']",
      "[contenteditable='true']",
      ".chat-input textarea",
      ".message-box textarea",
      "textarea",
    ],
    sendButton: [
      "[aria-label*='Send' i]",
      "[data-testid*='send' i]",
      "button[type='submit']",
      ".send-button",
      ".send-btn",
      "button[class*='send' i]",
    ],
    stopButton: [
      "[aria-label='Stop generating']",
      ".stop-button",
    ],
    responseContainer: [
      "[data-message-author-role='assistant']",
      "[data-role='assistant']",
      "[class*='assistant-message']",
      ".message:last-child",
      ".response-container",
      ".markdown-body",
      ".prose",
    ],
    copyButton: [
      "[aria-label='Copy']",
      ".copy-button",
    ],
    loginWall: [
      ".login-wall",
      "[data-testid='login-wall']",
      ".challenge-banner",
    ],
    challengeBanner: [
      ".challenge-banner",
      "[data-testid='challenge']",
    ],
    rateLimitBanner: [
      ".ant-message-error",
      ".ant-alert-error",
      "[data-testid='toast-error']",
      ".system-error-banner",
    ],
  },
};
