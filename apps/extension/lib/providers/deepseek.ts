import { BrainProviderDefinition } from "./types";

// DeepSeek provider — resilient, no build-hash classnames (.f9bf7997 style is volatile)
export const DeepSeekProvider: BrainProviderDefinition = {
  id: 'deepseek',
  displayName: 'DeepSeek',
  origins: [
    'https://chat.deepseek.com',
    'https://www.chat.deepseek.com',
  ],
  matchPatterns: [
    'https://chat.deepseek.com/*',
    'https://www.chat.deepseek.com/*',
  ],
  tosUrl: 'https://www.deepseek.com/terms',
  autoSendDefaults: {
    // DeepSeek observed stricter limits — wider jitter
    minDelayMs: 5000,
    maxDelayMs: 12000,
  },
  healthPhrases: {
    rateLimit: [
      'rate limit',
      'too many requests',
      'server busy',
      'try again later',
      'frequency exceeded',
      'busy now',
      'high traffic',
      '服务器繁忙',
      '请稍后再试',
      '请求过于频繁',
      '系统繁忙',
    ],
    login: ['log in', 'sign in', 'login', 'authenticate', '登录'],
    challenge: ['captcha', 'challenge', 'verify you are human', '人机验证'],
    serverBusy: ['server busy', 'try again later', 'high traffic', 'busy now', '服务器繁忙', '请稍后再试'],
  },
  selectorOverrides: {
    textarea: [
      "textarea[placeholder*='Message DeepSeek' i]",
      "textarea[placeholder*='Ask DeepSeek' i]",
      "textarea[placeholder*='DeepSeek' i]",
      "textarea[placeholder*='Send a message' i]",
      "textarea[placeholder*='message' i]",
      "[data-testid='chat-input']",
      "textarea#chat-input",
      "[role='textbox']",
      "[contenteditable='true']",
      "[contenteditable='true'][role='textbox']",
      ".chat-input textarea",
      "textarea",
    ],
    sendButton: [
      "button[aria-label*='Send' i]",
      "[data-testid='send-button']",
      "[data-testid*='send' i]",
      "button[type='submit']",
      ".send-button",
      ".send-btn",
      "button[class*='send' i]",
      "button:has(svg)",
    ],
    stopButton: [
      "[aria-label*='Stop' i]",
      "[data-testid='stop-button']",
      ".stop-button",
      // generic
      "[aria-label*='Stop generating' i]",
    ],
    responseContainer: [
      // semantic preferred, avoid hashed .f9bf7997
      "[data-role='assistant']",
      "[data-message-author-role='assistant']",
      "[role='listitem'] .markdown",
      "article",
      ".ds-message--assistant",
      "[class*='assistant-message']",
      "[class*='markdown']",
      ".markdown-body",
      ".prose",
      ".message-list > *:last-child",
      ".chat-messages > *:last-child",
    ],
    copyButton: [
      "[aria-label='Copy' i]",
      ".copy-button",
      "[data-testid='copy-button']",
    ],
    loginWall: [
      ".login-modal",
      "[data-testid='login-modal']",
      "[class*='login-modal']",
      ".auth-modal",
      "[role='dialog']",
    ],
    challengeBanner: [
      "[class*='challenge']",
      "[data-testid='challenge']",
      ".captcha-modal",
    ],
    rateLimitBanner: [
      ".ds-toast-error",
      ".ant-message-error",
      ".ant-alert-error",
      "[data-testid='toast-error']",
      ".system-error-banner",
      "[class*='toast'][class*='error']",
    ],
  },
};
