import { DomAdapter } from "./base";
import { QwenDomAdapter } from "./qwen";
import { DeepSeekDomAdapter } from "./deepseek";
import { ProviderId } from "../providers/types";
import { detectProviderFromUrl } from "../providers/detector";
import { getProvider } from "../providers/registry";

export function adapterFactory(providerId: ProviderId): DomAdapter {
  const pid = (providerId || 'qwen').toLowerCase() as ProviderId;
  if (pid === 'deepseek') return new DeepSeekDomAdapter();
  return new QwenDomAdapter();
}

export function detectAdapterFromUrl(url: string): DomAdapter {
  const pid = detectProviderFromUrl(url);
  return adapterFactory(pid);
}

export function getAdapterForProvider(id: string): DomAdapter {
  return adapterFactory(id as ProviderId);
}

export * from "./base";
export { QwenDomAdapter } from "./qwen";
export { DeepSeekDomAdapter } from "./deepseek";
