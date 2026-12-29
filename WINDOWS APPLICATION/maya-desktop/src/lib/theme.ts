import type { ThemeMode } from '@/types';

export type EffectiveTheme = 'dark' | 'light';

const QUERY = '(prefers-color-scheme: dark)';

export function systemPrefersDark(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return true;
  return window.matchMedia(QUERY).matches;
}

export function resolveTheme(mode: ThemeMode): EffectiveTheme {
  if (mode === 'system') return systemPrefersDark() ? 'dark' : 'light';
  return mode === 'light' ? 'light' : 'dark';
}

export function applyTheme(mode: ThemeMode): EffectiveTheme {
  const effective = resolveTheme(mode);
  if (typeof document !== 'undefined') {
    document.documentElement.dataset.theme = effective;
  }
  return effective;
}

export function watchSystemTheme(onChange: (effective: EffectiveTheme) => void): () => void {
  if (typeof window === 'undefined' || !window.matchMedia) return () => undefined;
  const media = window.matchMedia(QUERY);
  const handler = (event: MediaQueryListEvent) => {
    onChange(event.matches ? 'dark' : 'light');
  };
  media.addEventListener?.('change', handler);
  return () => media.removeEventListener?.('change', handler);
}
