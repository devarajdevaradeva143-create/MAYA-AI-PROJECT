import type { ReactElement } from 'react';
import { render, type RenderResult } from '@testing-library/react';
import { vi } from 'vitest';
import { AppContext, type AppContextValue } from '@/lib/app-context';
import { ToastProvider } from '@/components/Toast';
import { nativeStatusFixture, settingsPayloadFixture } from '@/test/fixtures';

export function makeAppContext(overrides: Partial<AppContextValue> = {}): AppContextValue {
  return {
    page: 'chat',
    navigate: vi.fn(),
    themeMode: 'dark',
    effectiveTheme: 'dark',
    changeTheme: vi.fn().mockResolvedValue(undefined),
    native: nativeStatusFixture,
    refreshNative: vi.fn().mockResolvedValue(undefined),
    settings: settingsPayloadFixture,
    refreshSettings: vi.fn().mockResolvedValue(undefined),
    openPalette: vi.fn(),
    openQuickAsk: vi.fn(),
    newChatKey: 0,
    requestNewChat: vi.fn(),
    chatSeed: null,
    seedChat: vi.fn(),
    clearChatSeed: vi.fn(),
    ...overrides,
  };
}

export function renderWithApp(
  ui: ReactElement,
  context: Partial<AppContextValue> = {},
): RenderResult & { app: AppContextValue } {
  const app = makeAppContext(context);
  const result = render(
    <ToastProvider>
      <AppContext.Provider value={app}>{ui}</AppContext.Provider>
    </ToastProvider>,
  );
  return { ...result, app };
}
