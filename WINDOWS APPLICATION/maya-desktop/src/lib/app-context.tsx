import { createContext, useContext } from 'react';
import type { EffectiveTheme } from '@/lib/theme';
import type { NativeStatus, PageKey, SettingsPayload, ThemeMode } from '@/types';

export interface ChatSeed {
  id: number;
  text: string;
  persona?: string;
  autoSend?: boolean;
}

export interface AppContextValue {
  page: PageKey;
  navigate: (page: PageKey) => void;
  themeMode: ThemeMode;
  effectiveTheme: EffectiveTheme;
  changeTheme: (mode: ThemeMode, persist?: boolean) => Promise<void>;
  native: NativeStatus | null;
  refreshNative: () => Promise<void>;
  settings: SettingsPayload | null;
  refreshSettings: () => Promise<void>;
  openPalette: () => void;
  openQuickAsk: () => void;
  newChatKey: number;
  requestNewChat: () => void;
  chatSeed: ChatSeed | null;
  seedChat: (text: string, persona?: string, autoSend?: boolean) => void;
  clearChatSeed: () => void;
}

export const AppContext = createContext<AppContextValue | null>(null);

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppContext');
  return ctx;
}
