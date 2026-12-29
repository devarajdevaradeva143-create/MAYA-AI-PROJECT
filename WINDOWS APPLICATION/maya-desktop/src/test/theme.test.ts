import { afterEach, describe, expect, it, vi } from 'vitest';
import { applyTheme, resolveTheme, systemPrefersDark, watchSystemTheme } from '@/lib/theme';

function mockMatchMedia(matches: boolean) {
  const listeners: Array<(event: MediaQueryListEvent) => void> = [];
  const media = {
    matches,
    media: '(prefers-color-scheme: dark)',
    onchange: null,
    addEventListener: vi.fn((_type: string, handler: (event: MediaQueryListEvent) => void) => {
      listeners.push(handler);
    }),
    removeEventListener: vi.fn((_type: string, handler: (event: MediaQueryListEvent) => void) => {
      const index = listeners.indexOf(handler);
      if (index >= 0) listeners.splice(index, 1);
    }),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  };
  vi.stubGlobal('matchMedia', vi.fn(() => media));
  return { media, listeners };
}

afterEach(() => {
  vi.unstubAllGlobals();
  delete document.documentElement.dataset.theme;
});

describe('theme helpers', () => {
  it('resolves explicit dark and light modes without consulting the OS', () => {
    mockMatchMedia(false);
    expect(resolveTheme('dark')).toBe('dark');
    expect(resolveTheme('light')).toBe('light');
  });

  it('follows the OS preference for system mode', () => {
    mockMatchMedia(true);
    expect(systemPrefersDark()).toBe(true);
    expect(resolveTheme('system')).toBe('dark');
    expect(applyTheme('system')).toBe('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');

    mockMatchMedia(false);
    expect(resolveTheme('system')).toBe('light');
    expect(applyTheme('system')).toBe('light');
    expect(document.documentElement.dataset.theme).toBe('light');
  });

  it('applies explicit modes and notifies watchers on OS changes', () => {
    const { listeners } = mockMatchMedia(false);
    expect(applyTheme('dark')).toBe('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');

    const onChange = vi.fn();
    const stop = watchSystemTheme(onChange);
    expect(listeners).toHaveLength(1);
    listeners[0]({ matches: true } as MediaQueryListEvent);
    expect(onChange).toHaveBeenCalledWith('dark');
    stop();
    expect(listeners).toHaveLength(0);
  });
});
