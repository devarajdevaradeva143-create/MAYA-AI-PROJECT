import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import {
  Boxes,
  Cloud,
  Copy,
  Cpu,
  FlaskConical,
  Monitor,
  Moon,
  RotateCcw,
  Save,
  Server,
  SlidersHorizontal,
  Stethoscope,
  Sun,
  Terminal,
  Undo2,
  Volume2,
  type LucideIcon,
} from 'lucide-react';
import {
  copyText,
  errorMessage,
  getDiagnostics,
  getSettings,
  resetNative,
  runNativeSelfTest,
  setCloseToTray,
  updateSettings,
} from '@/lib/bridge';
import { useApp } from '@/lib/app-context';
import { useToast } from '@/components/Toast';
import { ErrorBanner, InfoRow, PageHeader, Spinner, Toggle } from '@/components/ui';
import type {
  Diagnostics,
  NativePart,
  NativeSelfTest,
  ThemeMode,
} from '@/types';

type SectionKey =
  | 'general'
  | 'engine'
  | 'cloud'
  | 'server'
  | 'voice'
  | 'native'
  | 'diagnostics';

const SECTIONS: { key: SectionKey; label: string; icon: LucideIcon; color: string }[] = [
  { key: 'general', label: 'General', icon: SlidersHorizontal, color: 'var(--cyan)' },
  { key: 'engine', label: 'AI Engine', icon: Cpu, color: 'var(--violet)' },
  { key: 'cloud', label: 'Cloud', icon: Cloud, color: 'var(--blue)' },
  { key: 'server', label: 'Phone Server', icon: Server, color: 'var(--amber)' },
  { key: 'voice', label: 'Voice', icon: Volume2, color: 'var(--pink)' },
  { key: 'native', label: 'Native Cores', icon: Boxes, color: 'var(--green)' },
  { key: 'diagnostics', label: 'Diagnostics', icon: Stethoscope, color: 'var(--cyan)' },
];

const THEME_OPTIONS: { value: ThemeMode; label: string; icon: LucideIcon }[] = [
  { value: 'system', label: 'System', icon: Monitor },
  { value: 'dark', label: 'Dark', icon: Moon },
  { value: 'light', label: 'Light', icon: Sun },
];

function SectionCard({
  title,
  subtitle,
  icon: Icon,
  children,
  actions,
}: {
  title: string;
  subtitle?: string;
  icon?: LucideIcon;
  children: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <section className="glass card-hover p-5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          {Icon ? (
            <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--cyan-soft)', color: 'var(--cyan)' }}>
              <Icon size={15} />
            </span>
          ) : null}
          <div>
            <h3 className="text-[14px] font-semibold">{title}</h3>
            {subtitle ? <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">{subtitle}</p> : null}
          </div>
        </div>
        {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
      </div>
      {children}
    </section>
  );
}

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <label className="block">
      <span className="label mb-1.5 block">{label}</span>
      {children}
      {hint ? <span className="hint mt-1.5 block">{hint}</span> : null}
    </label>
  );
}

function ToggleRow({
  title,
  hint,
  checked,
  onChange,
  disabled,
}: {
  title: string;
  hint?: string;
  checked: boolean;
  onChange: (next: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-[var(--border-soft)] py-3 last:border-b-0">
      <div className="min-w-0">
        <div className="text-[13px] font-medium">{title}</div>
        {hint ? <div className="hint mt-0.5">{hint}</div> : null}
      </div>
      <Toggle checked={checked} onChange={onChange} label={title} disabled={disabled} />
    </div>
  );
}

function CoreCard({
  name,
  part,
  icon: Icon,
  color,
}: {
  name: string;
  part: NativePart | undefined;
  icon: LucideIcon;
  color: string;
}) {
  const active = Boolean(part?.active);
  const available = Boolean(part?.available);
  return (
    <div className="glass-soft p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            className="grid h-9 w-9 place-items-center rounded-xl"
            style={{ background: 'var(--surface-2)', color }}
          >
            <Icon size={16} />
          </span>
          <div>
            <div className="text-[13px] font-semibold">{part?.name || name}</div>
            <div className="text-[10.5px] text-[var(--muted)]">
              {part?.version ? `v${String(part.version)}` : part?.dir ? 'Native binary' : 'Built-in'}
            </div>
          </div>
        </div>
        <span className={`pill ${active ? 'pill-green' : available ? 'pill-amber' : 'pill-red'}`}>
          <span className={`status-dot ${active ? '' : available ? 'warn' : 'err'}`} />
          {active ? 'Active' : available ? 'Idle' : 'Unavailable'}
        </span>
      </div>
      <p className="hint mt-3 min-h-[34px]">
        {typeof part?.detail === 'string' && part.detail
          ? part.detail
          : active
            ? 'Loaded and serving requests.'
            : 'Python fallback is handling this subsystem.'}
      </p>
      {typeof part?.dir === 'string' && part.dir ? (
        <div className="mono mt-2 truncate text-[10.5px] text-[var(--faint)]" title={part.dir}>
          {part.dir}
        </div>
      ) : null}
    </div>
  );
}

export function SettingsPage() {
  const {
    navigate,
    themeMode,
    changeTheme,
    refreshSettings,
    native,
    refreshNative,
  } = useApp();
  const toast = useToast();

  const [section, setSection] = useState<SectionKey>('general');
  const [draft, setDraft] = useState<Record<string, unknown> | null>(null);
  const [baseline, setBaseline] = useState<Record<string, unknown> | null>(null);
  const [cloudConfigured, setCloudConfigured] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');

  const [selfTest, setSelfTest] = useState<NativeSelfTest | null>(null);
  const [selfTestBusy, setSelfTestBusy] = useState(false);
  const [selfTestError, setSelfTestError] = useState('');
  const [resetBusy, setResetBusy] = useState(false);

  const [diag, setDiag] = useState<Diagnostics | null>(null);
  const [diagLoading, setDiagLoading] = useState(false);
  const [diagError, setDiagError] = useState('');

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const data = await getSettings();
      setDraft({ ...data.values });
      setBaseline({ ...data.values });
      setCloudConfigured(data.cloud_configured);
    } catch (error) {
      setLoadError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  // Keep the instantly-saved theme value in sync with the form baseline.
  useEffect(() => {
    setDraft((current) => (current ? { ...current, 'ui.theme': themeMode } : current));
    setBaseline((current) => (current ? { ...current, 'ui.theme': themeMode } : current));
  }, [themeMode]);

  useEffect(() => {
    if (section !== 'native' || native) return;
    void refreshNative();
  }, [section, native, refreshNative]);

  const loadDiagnostics = useCallback(async () => {
    setDiagLoading(true);
    setDiagError('');
    try {
      setDiag(await getDiagnostics());
    } catch (error) {
      setDiagError(errorMessage(error));
    } finally {
      setDiagLoading(false);
    }
  }, []);

  useEffect(() => {
    if (section === 'diagnostics') void loadDiagnostics();
  }, [section, loadDiagnostics]);

  const setValue = (key: string, value: unknown) => {
    setDraft((current) => (current ? { ...current, [key]: value } : current));
  };

  const dirtyKeys = useMemo(() => {
    if (!draft || !baseline) return [];
    return Object.keys(draft).filter(
      (key) => key !== 'ui.theme' && JSON.stringify(draft[key]) !== JSON.stringify(baseline[key]),
    );
  }, [draft, baseline]);

  const str = (key: string, fallback = ''): string => {
    const value = draft?.[key];
    return typeof value === 'string' ? value : value == null ? fallback : String(value);
  };

  const bool = (key: string, fallback = false): boolean => {
    const value = draft?.[key];
    return typeof value === 'boolean' ? value : fallback;
  };

  const save = async () => {
    if (!draft || dirtyKeys.length === 0 || saving) return;
    setSaving(true);
    setSaveError('');
    const changes: Record<string, unknown> = {};
    for (const key of dirtyKeys) {
      let value = draft[key];
      if (key === 'server.port' || key === 'voice.tts.volume') {
        value = Number(value);
      }
      changes[key] = value;
    }
    try {
      const next = await updateSettings(changes);
      setDraft({ ...next.values, 'ui.theme': themeMode });
      setBaseline({ ...next.values, 'ui.theme': themeMode });
      setCloudConfigured(next.cloud_configured);
      await refreshSettings();
      await setCloseToTray(Boolean(next.values['ui.close_to_tray']));
      toast.success('Settings saved', `${dirtyKeys.length} change(s) written · backup created automatically.`);
    } catch (error) {
      const message = errorMessage(error);
      setSaveError(message);
      toast.error('Could not save settings', message);
    } finally {
      setSaving(false);
    }
  };

  const applyTheme = async (mode: ThemeMode) => {
    if (mode === themeMode) return;
    await changeTheme(mode, true);
    toast.success('Theme updated', mode === 'system' ? 'Following your Windows theme.' : `Using ${mode} appearance.`);
  };

  const handleSelfTest = async () => {
    if (selfTestBusy) return;
    setSelfTestBusy(true);
    setSelfTestError('');
    try {
      const result = await runNativeSelfTest();
      setSelfTest(result);
      if (result.ok) toast.success('Native self-test passed', result.summary);
      else toast.error('Native self-test reported problems', result.summary);
      await refreshNative();
    } catch (error) {
      const message = errorMessage(error);
      setSelfTestError(message);
      toast.error('Self-test failed to run', message);
    } finally {
      setSelfTestBusy(false);
    }
  };

  const handleResetNative = async () => {
    if (resetBusy) return;
    setResetBusy(true);
    try {
      const result = await resetNative();
      if (result.ok) toast.success('Native cores reset', 'Next request will reload the binaries.');
      else toast.error('Reset failed', result.error ?? 'Unknown error');
      await refreshNative();
    } catch (error) {
      toast.error('Reset failed', errorMessage(error));
    } finally {
      setResetBusy(false);
    }
  };

  const copyReport = async () => {
    if (!diag) return;
    const ok = await copyText(JSON.stringify(diag, null, 2));
    if (ok) toast.success('Diagnostics copied', 'Full report copied as JSON.');
    else toast.error('Could not copy diagnostics');
  };

  if (loading && !draft) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Loading settings…
        </div>
      </div>
    );
  }

  if (loadError && !draft) {
    return <ErrorBanner message={loadError} onRetry={() => void loadSettings()} />;
  }

  if (!draft) return null;

  const rust = native?.rust;
  const cpp = native?.cpp;
  const python = native?.python;
  const activeCount = [python, rust, cpp].filter((part) => part?.active).length;

  return (
    <div className="page-enter">
      <PageHeader
        title="Settings"
        subtitle="Personalise Maya, tune the engine, voice and phone server."
        actions={
          dirtyKeys.length > 0 ? (
            <>
              <span className="pill pill-amber">{dirtyKeys.length} unsaved</span>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setDraft(baseline ? { ...baseline } : draft)}
                disabled={saving}
              >
                <Undo2 size={13} /> Discard
              </button>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => void save()} disabled={saving}>
                {saving ? <Spinner size={13} /> : <Save size={13} />} Save changes
              </button>
            </>
          ) : undefined
        }
      />

      {loadError ? (
        <div className="mb-4">
          <ErrorBanner message={loadError} onRetry={() => void loadSettings()} />
        </div>
      ) : null}
      {saveError ? (
        <div className="mb-4">
          <ErrorBanner message={`Could not save: ${saveError}`} />
        </div>
      ) : null}

      <div className="max-w-[1000px]">
        {/* Section tabs */}
        <nav className="glass mb-4 flex gap-1 overflow-x-auto p-1.5" aria-label="Settings sections">
          {SECTIONS.map((item) => {
            const Icon = item.icon;
            const active = section === item.key;
            return (
              <button
                key={item.key}
                type="button"
                aria-current={active ? 'page' : undefined}
                className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-[12.5px] font-medium transition-colors ${
                  active
                    ? 'bg-[var(--cyan-soft)] text-[var(--cyan)] shadow-[inset_0_0_0_1px_var(--border)]'
                    : 'text-[var(--muted)] hover:bg-[var(--surface-hover)] hover:text-[var(--text)]'
                }`}
                onClick={() => setSection(item.key)}
              >
                <Icon size={14} style={{ color: item.color }} />
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Content */}
        <div className="flex flex-col gap-4">
          {section === 'general' ? (
            <>
              <SectionCard title="Appearance" subtitle="Theme and reply language." icon={SlidersHorizontal}>
                <div className="grid gap-4 sm:grid-cols-2 max-w-[720px]">
                  <div>
                    <span className="label mb-1.5 block">Theme</span>
                    <div className="glass-inset flex items-center gap-1 p-1">
                      {THEME_OPTIONS.map((option) => {
                        const Icon = option.icon;
                        const active = themeMode === option.value;
                        return (
                          <button
                            key={option.value}
                            type="button"
                            className={`flex flex-1 items-center justify-center gap-1.5 rounded-lg px-2 py-1.5 text-[12px] font-medium transition-colors ${
                              active
                                ? 'bg-[var(--cyan-soft)] text-[var(--cyan)]'
                                : 'text-[var(--muted)] hover:text-[var(--text)]'
                            }`}
                            onClick={() => void applyTheme(option.value)}
                          >
                            <Icon size={13} /> {option.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                  <Field label="Language" hint="Maya's reply language across the app.">
                    <select
                      className="select"
                      value={str('language', 'tanglish')}
                      onChange={(event) => setValue('language', event.target.value)}
                    >
                      <option value="tanglish">Tanglish</option>
                      <option value="tamil">Tamil</option>
                      <option value="english">English</option>
                    </select>
                  </Field>
                </div>
              </SectionCard>

              <SectionCard title="Window" subtitle="How Maya behaves when you close it." icon={Monitor}>
                <ToggleRow
                  title="Close to system tray"
                  hint="Closing the window keeps Maya running in the tray so voice and phone features stay available."
                  checked={bool('ui.close_to_tray', true)}
                  onChange={(next) => setValue('ui.close_to_tray', next)}
                />
              </SectionCard>
            </>
          ) : null}

          {section === 'engine' ? (
            <>
              <SectionCard title="Local AI engine" subtitle="OpenAI-compatible local engine used when cloud is off." icon={Cpu}>
                <ToggleRow
                  title="Engine enabled"
                  hint="Turn off only if you use the cloud engine exclusively."
                  checked={bool('engine.enabled', true)}
                  onChange={(next) => setValue('engine.enabled', next)}
                />
                <div className="mt-4 grid gap-4 sm:grid-cols-2 max-w-[720px]">
                  <Field label="Model" hint="Leave empty for the engine's default model.">
                    <input
                      className="input"
                      placeholder="e.g. llama-3.2-3b"
                      value={str('engine.model')}
                      onChange={(event) => setValue('engine.model', event.target.value)}
                    />
                  </Field>
                  <Field label="Hardware target">
                    <select
                      className="select"
                      value={str('engine.hardware', 'auto')}
                      onChange={(event) => setValue('engine.hardware', event.target.value)}
                    >
                      <option value="auto">Auto</option>
                      <option value="cpu">CPU</option>
                      <option value="gpu">GPU</option>
                      <option value="npu">NPU</option>
                    </select>
                  </Field>
                  <div className="sm:col-span-2">
                    <Field label="Engine host" hint="Must be a valid URL, e.g. http://localhost:8080">
                      <input
                        className="input mono"
                        placeholder="http://localhost:8080"
                        value={str('engine.host')}
                        onChange={(event) => setValue('engine.host', event.target.value)}
                      />
                    </Field>
                  </div>
                </div>
              </SectionCard>
            </>
          ) : null}

          {section === 'cloud' ? (
            <SectionCard
              title="Cloud fallback"
              subtitle="Gemini answers when the local engine is unavailable."
              icon={Cloud}
              actions={
                <span className={`pill ${cloudConfigured ? 'pill-green' : 'pill-amber'}`}>
                  <span className={`status-dot ${cloudConfigured ? '' : 'warn'}`} />
                  {cloudConfigured ? 'API key configured' : 'API key missing'}
                </span>
              }
            >
              <ToggleRow
                title="Allow cloud engine"
                hint="Lets Maya reach Gemini when a cloud model is selected."
                checked={bool('cloud.enabled', true)}
                onChange={(next) => setValue('cloud.enabled', next)}
              />
              <div className="mt-4 max-w-[720px]">
                <Field label="Cloud system prompt" hint="Extra instructions for cloud replies.">
                  <textarea
                    className="textarea min-h-[120px]"
                    placeholder="Optional instructions for the cloud model…"
                    value={str('cloud.system_prompt')}
                    onChange={(event) => setValue('cloud.system_prompt', event.target.value)}
                  />
                </Field>
              </div>
            </SectionCard>
          ) : null}

          {section === 'server' ? (
            <SectionCard
              title="Phone server"
              subtitle="LAN-only pairing server for the Maya phone app."
              icon={Server}
              actions={
                <button type="button" className="btn btn-sm" onClick={() => navigate('phone_remote')}>
                  Open Phone Remote →
                </button>
              }
            >
              <ToggleRow
                title="Server enabled"
                hint="Allow the local phone server to be started."
                checked={bool('server.enabled', true)}
                onChange={(next) => setValue('server.enabled', next)}
              />
              <ToggleRow
                title="Auto-start on launch"
                hint="Start listening as soon as Maya opens."
                checked={bool('server.auto_start', false)}
                onChange={(next) => setValue('server.auto_start', next)}
              />
              <div className="mt-4 grid gap-4 sm:grid-cols-2 max-w-[720px]">
                <Field label="Bind address" hint="0.0.0.0 shares on your LAN; localhost is laptop-only.">
                  <select
                    className="select"
                    value={str('server.host', '0.0.0.0')}
                    onChange={(event) => setValue('server.host', event.target.value)}
                  >
                    <option value="0.0.0.0">0.0.0.0 — all interfaces</option>
                    <option value="localhost">localhost — this laptop only</option>
                    <option value="127.0.0.1">127.0.0.1 — this laptop only</option>
                  </select>
                </Field>
                <Field label="Port" hint="1 – 65535. Restart the server after changing it.">
                  <input
                    type="number"
                    className="input"
                    min={1}
                    max={65535}
                    value={str('server.port', '8420')}
                    onChange={(event) => setValue('server.port', event.target.value === '' ? '' : Number(event.target.value))}
                  />
                </Field>
              </div>
            </SectionCard>
          ) : null}

          {section === 'voice' ? (
            <SectionCard title="Speech output" subtitle="Text-to-speech engine and loudness." icon={Volume2}>
              <div className="grid gap-4 sm:grid-cols-2 max-w-[720px]">
                <Field label="TTS engine" hint="Auto picks the best installed engine (Kuyil / Piper / SAPI).">
                  <select
                    className="select"
                    value={str('voice.tts.engine', 'auto')}
                    onChange={(event) => setValue('voice.tts.engine', event.target.value)}
                  >
                    <option value="auto">Auto</option>
                    <option value="kuyil">Kuyil</option>
                    <option value="piper">Piper</option>
                    <option value="sapi">Windows SAPI</option>
                  </select>
                </Field>
                <div>
                  <span className="label mb-1.5 block">Volume · {Number(draft['voice.tts.volume'] ?? 100)}%</span>
                  <input
                    type="range"
                    className="range mt-3"
                    min={0}
                    max={100}
                    step={5}
                    value={Number(draft['voice.tts.volume'] ?? 100)}
                    onChange={(event) => setValue('voice.tts.volume', Number(event.target.value))}
                  />
                  <div className="mt-2 flex justify-between text-[10.5px] text-[var(--faint)]">
                    <span>Muted</span>
                    <span>Loud</span>
                  </div>
                </div>
              </div>
              <div className="mt-4 flex items-center gap-2">
                <button type="button" className="btn btn-sm" onClick={() => navigate('voice')}>
                  Open Voice →
                </button>
              </div>
            </SectionCard>
          ) : null}

          {section === 'native' ? (
            <>
              <SectionCard
                title="Hybrid native core"
                subtitle="Rust security and C++ audio cores with automatic Python fallback."
                icon={Boxes}
                actions={
                  <>
                    <span className="pill pill-cyan">{activeCount}/3 active</span>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => void handleResetNative()}
                      disabled={resetBusy || selfTestBusy}
                      title="Unload native libraries so the next call reloads them"
                    >
                      {resetBusy ? <Spinner size={13} /> : <RotateCcw size={13} />} Reset
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => void handleSelfTest()}
                      disabled={selfTestBusy}
                    >
                      {selfTestBusy ? <Spinner size={13} /> : <FlaskConical size={13} />}
                      {selfTestBusy ? 'Testing…' : 'Run self-test'}
                    </button>
                  </>
                }
              >
                <div className="grid gap-3 md:grid-cols-3">
                  <CoreCard name="Python runtime" part={python} icon={Terminal} color="var(--cyan)" />
                  <CoreCard name="Rust core" part={rust} icon={Cpu} color="var(--violet)" />
                  <CoreCard name="C++ audio core" part={cpp} icon={Volume2} color="var(--green)" />
                </div>

                {native?.disabled ? (
                  <div className="mt-3 rounded-xl px-3.5 py-2.5 text-[12.5px]" style={{ background: 'var(--amber-soft)' }}>
                    Native cores are disabled by the environment — Maya is running with pure Python fallbacks.
                  </div>
                ) : null}

                {selfTestError ? (
                  <div className="mt-4">
                    <ErrorBanner message={selfTestError} />
                  </div>
                ) : null}

                {selfTest ? (
                  <div
                    className="mt-4 rounded-2xl p-4"
                    style={{
                      background: selfTest.ok ? 'var(--green-soft)' : 'var(--amber-soft)',
                      border: '1px solid var(--border-soft)',
                    }}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <div className="text-[12.5px] font-semibold">
                        {selfTest.ok ? 'Self-test passed' : 'Self-test needs attention'}
                      </div>
                      <span className={`pill ${selfTest.ok ? 'pill-green' : 'pill-amber'}`}>
                        {selfTest.ok ? 'All checks OK' : 'Check details'}
                      </span>
                    </div>
                    <p className="mt-1.5 text-[12.5px] text-[var(--text-soft)]">{selfTest.summary}</p>
                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      {(['rust', 'cpp'] as const).map((key) => {
                        const part = selfTest[key];
                        if (!part) return null;
                        return (
                          <div key={key} className="glass-inset px-3 py-2 text-[11.5px]">
                            <span className="font-semibold uppercase tracking-wide">
                              {key === 'rust' ? 'Rust' : 'C++'}
                            </span>
                            <span className="ml-2 text-[var(--muted)]">
                              {part.available === false
                                ? 'unavailable'
                                : part.passed
                                  ? 'passed'
                                  : part.passed === false
                                    ? 'failed'
                                    : 'n/a'}
                            </span>
                            {typeof part.detail === 'string' && part.detail ? (
                              <div className="mt-1 break-words text-[var(--muted)]">{part.detail}</div>
                            ) : null}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ) : null}
              </SectionCard>
            </>
          ) : null}

          {section === 'diagnostics' ? (
            <>
              <SectionCard
                title="Diagnostics"
                subtitle="Version, app paths and recent log lines."
                icon={Stethoscope}
                actions={
                  <>
                    <button type="button" className="btn btn-sm" onClick={() => void loadDiagnostics()} disabled={diagLoading}>
                      {diagLoading ? <Spinner size={13} /> : <RotateCcw size={13} />} Refresh
                    </button>
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => void copyReport()} disabled={!diag}>
                      <Copy size={13} /> Copy report
                    </button>
                  </>
                }
              >
                {diagError ? <ErrorBanner message={diagError} onRetry={() => void loadDiagnostics()} /> : null}
                {diagLoading && !diag ? (
                  <div className="flex items-center gap-2 text-[13px] text-[var(--muted)]">
                    <Spinner /> Collecting diagnostics…
                  </div>
                ) : null}
                {diag ? (
                  <>
                    <div className="mb-4 grid gap-4 sm:grid-cols-2">
                      <div>
                        <InfoRow label="Maya version">{diag.app_version}</InfoRow>
                        <InfoRow label="Python">{diag.python}</InfoRow>
                        <InfoRow label="Platform">{diag.platform}</InfoRow>
                      </div>
                      <div>
                        <InfoRow label="Rust core">
                          {diag.native.rust?.active ? 'Active' : diag.native.rust?.available ? 'Available' : 'Unavailable'}
                        </InfoRow>
                        <InfoRow label="C++ core">
                          {diag.native.cpp?.active ? 'Active' : diag.native.cpp?.available ? 'Available' : 'Unavailable'}
                        </InfoRow>
                        <InfoRow label="Native folder">
                          <span className="mono text-[11px]">{diag.native.dir || '—'}</span>
                        </InfoRow>
                      </div>
                    </div>
                    <div className="glass-inset mb-4 px-3.5 py-3">
                      <div className="grid gap-2 sm:grid-cols-2">
                        <div>
                          <div className="label mb-1">Settings path</div>
                          <div className="mono break-all text-[11px] text-[var(--text-soft)]">{diag.paths.settings}</div>
                        </div>
                        <div>
                          <div className="label mb-1">Logs folder</div>
                          <div className="mono break-all text-[11px] text-[var(--text-soft)]">{diag.paths.logs}</div>
                        </div>
                      </div>
                    </div>
                    <div>
                      <div className="label mb-1.5">Recent log lines</div>
                      <pre
                        className="mono max-h-[260px] overflow-auto rounded-xl border border-[var(--border-soft)] bg-[var(--input-bg)] p-3.5 text-[11px] leading-relaxed text-[var(--text-soft)]"
                      >
                        {diag.log_tail.length > 0 ? diag.log_tail.join('\n') : 'No log lines yet.'}
                      </pre>
                    </div>
                  </>
                ) : null}
              </SectionCard>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
