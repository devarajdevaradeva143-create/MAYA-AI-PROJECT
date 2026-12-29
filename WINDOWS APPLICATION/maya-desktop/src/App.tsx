import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  FlaskConical,
  Lock,
  Plus,
  RefreshCw,
  Smartphone,
  Sparkles,
  Stethoscope,
  SunMoon,
} from 'lucide-react';
import { CommandPalette, type PaletteAction } from '@/components/CommandPalette';
import { Header } from '@/components/Header';
import { QuickAsk } from '@/components/QuickAsk';
import { NAV_ITEMS, Sidebar } from '@/components/Sidebar';
import { ToastProvider, useToast } from '@/components/Toast';
import { Spinner } from '@/components/ui';
import {
  connectBridge,
  copyText,
  errorMessage,
  getDiagnostics,
  getNativeStatus,
  getPhoneStatus,
  getSettings,
  restartBridge,
  securityLock,
  setCloseToTray,
  startPhone,
  stopPhone,
  subscribeNavigate,
  updateSettings,
  runNativeSelfTest,
} from '@/lib/bridge';
import { AppContext, type AppContextValue, type ChatSeed } from '@/lib/app-context';
import { applyTheme, resolveTheme, watchSystemTheme, type EffectiveTheme } from '@/lib/theme';
import { ChatPage } from '@/pages/ChatPage';
import { MonitorPage } from '@/pages/MonitorPage';
import { PhonePage } from '@/pages/PhonePage';
import { SecurityPage } from '@/pages/SecurityPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { TeacherPage } from '@/pages/TeacherPage';
import { VoicePage } from '@/pages/VoicePage';
import type {
  NativeStatus,
  PageKey,
  SettingsPayload,
  ThemeMode,
} from '@/types';

const PAGE_KEYS: PageKey[] = [
  'chat',
  'voice',
  'monitor',
  'phone_remote',
  'teacher',
  'security',
  'settings',
];

function normalizeTheme(value: unknown): ThemeMode {
  return value === 'light' || value === 'dark' ? value : 'system';
}

function ConnectionScreen({
  phase,
  error,
  onRetry,
}: {
  phase: 'connecting' | 'error';
  error: string;
  onRetry: () => void;
}) {
  return (
    <div className="app-bg flex h-screen w-screen items-center justify-center p-6">
      <div className="glass relative z-10 w-full max-w-md p-8 text-center">
        <div className="orb mx-auto h-16 w-16">
          <span className="text-[26px] font-bold text-white">M</span>
        </div>
        <div className="mt-4 text-[22px] font-bold tracking-[0.04em]">
          <span className="text-[var(--text)]">MAYA</span> <span style={{ color: 'var(--cyan)' }}>AI</span>
        </div>
        {phase === 'connecting' ? (
          <>
            <div className="mt-6 flex items-center justify-center gap-2.5 text-[13px] text-[var(--muted)]">
              <Spinner size={16} /> Starting Maya services…
            </div>
            <p className="hint mt-3">
              The local Python bridge is loading your settings, voice engines and native cores.
            </p>
          </>
        ) : (
          <>
            <div className="mt-5 text-[14px] font-semibold">Maya backend is offline</div>
            <p
              className="mt-2 break-words rounded-xl px-3 py-2.5 text-left text-[12px]"
              style={{ background: 'var(--red-soft)', color: 'var(--text)' }}
            >
              {error || 'The local bridge did not start.'}
            </p>
            <button type="button" className="btn btn-primary mt-5" onClick={onRetry}>
              <RefreshCw size={14} /> Retry connection
            </button>
            <p className="hint mt-4">
              In development, make sure the Windows app venv exists at{' '}
              <span className="mono">WINDOWS APPLICATION\windows\.venv</span> and that{' '}
              <span className="mono">app.bridge_server</span> is importable.
            </p>
          </>
        )}
      </div>
    </div>
  );
}

function Shell() {
  const toast = useToast();
  const [phase, setPhase] = useState<'connecting' | 'ready' | 'error'>('connecting');
  const [bridgeError, setBridgeError] = useState('');
  const [page, setPage] = useState<PageKey>('chat');
  const [themeMode, setThemeMode] = useState<ThemeMode>('system');
  const [effectiveTheme, setEffectiveTheme] = useState<EffectiveTheme>(() => resolveTheme('system'));
  const [native, setNative] = useState<NativeStatus | null>(null);
  const [settings, setSettings] = useState<SettingsPayload | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [quickAskOpen, setQuickAskOpen] = useState(false);
  const [newChatKey, setNewChatKey] = useState(0);
  const [chatSeed, setChatSeed] = useState<ChatSeed | null>(null);

  const refreshNative = useCallback(async () => {
    try {
      setNative(await getNativeStatus());
    } catch {
      // header keeps its previous reading; pages surface real errors
    }
  }, []);

  const refreshSettings = useCallback(async () => {
    try {
      const next = await getSettings();
      setSettings(next);
      const mode = normalizeTheme(next.values['ui.theme']);
      setThemeMode(mode);
      setEffectiveTheme(applyTheme(mode));
    } catch {
      // keep the last known settings payload
    }
  }, []);

  const boot = useCallback(
    async (restart = false) => {
      setPhase('connecting');
      setBridgeError('');
      if (restart) {
        try {
          await restartBridge();
        } catch {
          // connectBridge polling below reports the real failure
        }
      }
      const status = await connectBridge((state) => {
        if (state.state === 'starting') setPhase('connecting');
      });
      if (status.state !== 'ready') {
        setBridgeError(status.error ?? 'Could not connect to the Maya bridge.');
        setPhase('error');
        return;
      }
      try {
        const loaded = await getSettings();
        setSettings(loaded);
        const mode = normalizeTheme(loaded.values['ui.theme']);
        setThemeMode(mode);
        setEffectiveTheme(applyTheme(mode));
        void setCloseToTray(Boolean(loaded.values['ui.close_to_tray'] ?? true));
      } catch {
        setThemeMode('system');
        setEffectiveTheme(applyTheme('system'));
      }
      await refreshNative();
      setPhase('ready');
    },
    [refreshNative],
  );

  useEffect(() => {
    void boot();
  }, [boot]);

  useEffect(() => {
    if (themeMode !== 'system') return;
    return watchSystemTheme(() => {
      setEffectiveTheme(applyTheme('system'));
    });
  }, [themeMode]);

  const changeTheme = useCallback(
    async (mode: ThemeMode, persist = true) => {
      setThemeMode(mode);
      setEffectiveTheme(applyTheme(mode));
      if (!persist) return;
      try {
        const next = await updateSettings({ 'ui.theme': mode });
        setSettings(next);
      } catch (error) {
        toast.error('Could not save theme', errorMessage(error));
      }
    },
    [toast],
  );

  const navigate = useCallback((next: PageKey) => {
    setPage(next);
  }, []);

  const openPalette = useCallback(() => setPaletteOpen(true), []);
  const openQuickAsk = useCallback(() => setQuickAskOpen(true), []);

  const requestNewChat = useCallback(() => {
    setPage('chat');
    setNewChatKey((value) => value + 1);
  }, []);

  const seedChat = useCallback((text: string, persona?: string, autoSend = false) => {
    setChatSeed({ id: Date.now() + Math.random(), text, persona, autoSend });
  }, []);

  const clearChatSeed = useCallback(() => setChatSeed(null), []);

  // Tray / native menu navigation events.
  useEffect(() => {
    let disposed = false;
    let unlisten: (() => void) | undefined;
    void subscribeNavigate((target) => {
      if (target === 'new-chat') {
        setPage('chat');
        setNewChatKey((value) => value + 1);
      } else if (target === 'quick-ask') {
        setQuickAskOpen(true);
      } else if ((PAGE_KEYS as string[]).includes(target)) {
        setPage(target as PageKey);
      }
    }).then((fn) => {
      if (disposed) fn();
      else unlisten = fn;
    });
    return () => {
      disposed = true;
      unlisten?.();
    };
  }, []);

  // Keyboard shortcuts: Ctrl+K palette, Ctrl+Shift+Space quick ask.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const mod = event.ctrlKey || event.metaKey;
      if (mod && !event.shiftKey && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setPaletteOpen(true);
      } else if (mod && event.shiftKey && event.code === 'Space') {
        event.preventDefault();
        setQuickAskOpen(true);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const paletteActions = useMemo<PaletteAction[]>(() => {
    const actions: PaletteAction[] = NAV_ITEMS.map((item) => ({
      id: `nav-${item.key}`,
      label: `Go to ${item.label}`,
      hint: 'Page',
      keywords: item.description,
      icon: item.icon,
      run: () => navigate(item.key),
    }));
    actions.push(
      {
        id: 'new-chat',
        label: 'New chat',
        hint: 'Chat',
        icon: Plus,
        run: requestNewChat,
      },
      {
        id: 'quick-ask',
        label: 'Open Quick Ask',
        hint: 'Ctrl+Shift+Space',
        icon: Sparkles,
        keywords: 'overlay popup ask',
        run: openQuickAsk,
      },
      {
        id: 'toggle-theme',
        label: `Switch to ${effectiveTheme === 'dark' ? 'light' : 'dark'} theme`,
        hint: 'Appearance',
        icon: SunMoon,
        keywords: 'theme dark light appearance',
        run: () => changeTheme(effectiveTheme === 'dark' ? 'light' : 'dark', true),
      },
      {
        id: 'lock',
        label: 'Lock Maya now',
        hint: 'Security',
        icon: Lock,
        keywords: 'security pin lock',
        run: async () => {
          try {
            const result = await securityLock();
            toast.success('Maya locked', result.message);
            navigate('security');
          } catch (error) {
            toast.error('Could not lock Maya', errorMessage(error));
          }
        },
      },
      {
        id: 'native-selftest',
        label: 'Run native core self-test',
        hint: 'Native',
        icon: FlaskConical,
        keywords: 'rust cpp hybrid pbkdf2 diagnostics test',
        run: async () => {
          try {
            const result = await runNativeSelfTest();
            if (result.ok) toast.success('Native self-test passed', result.summary);
            else toast.error('Native self-test needs attention', result.summary);
            await refreshNative();
          } catch (error) {
            toast.error('Self-test failed', errorMessage(error));
          }
        },
      },
      {
        id: 'phone-toggle',
        label: 'Start / stop phone server',
        hint: 'Phone Remote',
        icon: Smartphone,
        keywords: 'phone pair lan server wifi remote',
        run: async () => {
          try {
            const status = await getPhoneStatus();
            const next = status.running ? await stopPhone() : await startPhone();
            if (next.running) toast.success('Phone server started', next.url);
            else toast.info('Phone server stopped');
          } catch (error) {
            toast.error('Phone server action failed', errorMessage(error));
          }
        },
      },
      {
        id: 'copy-diagnostics',
        label: 'Copy diagnostics report',
        hint: 'JSON',
        icon: Stethoscope,
        keywords: 'logs debug support report',
        run: async () => {
          try {
            const diag = await getDiagnostics();
            const ok = await copyText(JSON.stringify(diag, null, 2));
            if (ok) toast.success('Diagnostics copied', 'Full JSON report is on your clipboard.');
            else toast.error('Could not copy diagnostics');
          } catch (error) {
            toast.error('Could not collect diagnostics', errorMessage(error));
          }
        },
      },
    );
    return actions;
  }, [
    changeTheme,
    effectiveTheme,
    navigate,
    openQuickAsk,
    refreshNative,
    requestNewChat,
    toast,
  ]);

  const contextValue = useMemo<AppContextValue>(
    () => ({
      page,
      navigate,
      themeMode,
      effectiveTheme,
      changeTheme,
      native,
      refreshNative,
      settings,
      refreshSettings,
      openPalette,
      openQuickAsk,
      newChatKey,
      requestNewChat,
      chatSeed,
      seedChat,
      clearChatSeed,
    }),
    [
      page,
      navigate,
      themeMode,
      effectiveTheme,
      changeTheme,
      native,
      refreshNative,
      settings,
      refreshSettings,
      openPalette,
      openQuickAsk,
      newChatKey,
      requestNewChat,
      chatSeed,
      seedChat,
      clearChatSeed,
    ],
  );

  if (phase !== 'ready') {
    return (
      <ConnectionScreen
        phase={phase}
        error={bridgeError}
        onRetry={() => void boot(true)}
      />
    );
  }

  const renderPage = () => {
    switch (page) {
      case 'chat':
        return <ChatPage />;
      case 'voice':
        return <VoicePage />;
      case 'monitor':
        return <MonitorPage />;
      case 'phone_remote':
        return <PhonePage />;
      case 'teacher':
        return <TeacherPage />;
      case 'security':
        return <SecurityPage />;
      case 'settings':
        return <SettingsPage />;
      default:
        return null;
    }
  };

  return (
    <AppContext.Provider value={contextValue}>
      <div className="app-bg flex h-screen w-screen overflow-hidden">
        <Sidebar page={page} onNavigate={navigate} native={native} />
        <div className="relative z-10 flex min-w-0 flex-1 flex-col">
          <Header
            page={page}
            native={native}
            effectiveTheme={effectiveTheme}
            onToggleTheme={() => void changeTheme(effectiveTheme === 'dark' ? 'light' : 'dark', true)}
            onOpenPalette={openPalette}
          />
          <main className="min-h-0 flex-1 overflow-y-auto px-6 py-5">
            <div className={page === 'chat' ? 'page-enter h-full' : ''}>{renderPage()}</div>
          </main>
        </div>

        <CommandPalette
          open={paletteOpen}
          onClose={() => setPaletteOpen(false)}
          actions={paletteActions}
        />
        <QuickAsk
          open={quickAskOpen}
          onClose={() => setQuickAskOpen(false)}
          onOpenChat={() => {
            setPage('chat');
          }}
        />
      </div>
    </AppContext.Provider>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <Shell />
    </ToastProvider>
  );
}
