import { BrainProviderDefinition, ProviderId } from "./types";
import { QwenProvider } from "./qwen";
import { DeepSeekProvider } from "./deepseek";
import { detectProviderFromUrl } from "./detector";

const providers: Record<ProviderId, BrainProviderDefinition> = {
  qwen: QwenProvider,
  deepseek: DeepSeekProvider,
};

export function getProvider(id: ProviderId | string): BrainProviderDefinition {
  const pid = (id || 'qwen').toLowerCase() as ProviderId;
  return providers[pid] || providers['qwen'];
}

export function listProviders(): BrainProviderDefinition[] {
  return Object.values(providers);
}

export function getProviderByOrigin(url: string): BrainProviderDefinition {
  const id = detectProviderFromUrl(url);
  return getProvider(id);
}

export function getAllMatchPatterns(): string[] {
  const patterns: string[] = [];
  for (const p of listProviders()) {
    patterns.push(...p.matchPatterns);
  }
  return patterns;
}

export function getSupportedIds(): ProviderId[] {
  return Object.keys(providers) as ProviderId[];
}

export function isSupported(id: string): boolean {
  return (id || '').toLowerCase() in providers;
}
