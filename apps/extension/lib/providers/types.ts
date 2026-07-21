export type ProviderId = 'qwen' | 'deepseek';

export interface SelectorConfigSet {
  textarea: string[];
  sendButton: string[];
  stopButton: string[];
  responseContainer: string[];
  copyButton: string[];
  loginWall: string[];
  challengeBanner: string[];
  rateLimitBanner: string[];
}

export interface BrainProviderDefinition {
  id: ProviderId;
  displayName: string;
  origins: string[];
  matchPatterns: string[];
  selectorOverrides: SelectorConfigSet;
  healthPhrases: {
    rateLimit: string[];
    login: string[];
    challenge: string[];
    serverBusy: string[];
  };
  tosUrl: string;
  autoSendDefaults: {
    minDelayMs: number;
    maxDelayMs: number;
  };
}
