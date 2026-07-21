import { ProviderId } from "./types";

export function detectProviderFromUrl(url: string): ProviderId {
  if (!url) return 'qwen';
  const lower = url.toLowerCase();
  if (lower.includes('chat.deepseek.com') || lower.includes('www.chat.deepseek.com')) return 'deepseek';
  if (lower.includes('deepseek.com')) return 'deepseek';
  if (lower.includes('chat.qwen.ai') || lower.includes('qwen.ai')) return 'qwen';
  return 'qwen'; // backward compat fallback
}

export function isDeepSeekUrl(url: string): boolean {
  return detectProviderFromUrl(url) === 'deepseek';
}
export function isQwenUrl(url: string): boolean {
  return detectProviderFromUrl(url) === 'qwen';
}
