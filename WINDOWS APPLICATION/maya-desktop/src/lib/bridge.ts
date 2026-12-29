import type {
  BridgeStatus,
  ChatPayload,
  ChatStreamEvent,
  Diagnostics,
  MonitorSnapshot,
  NativeSelfTest,
  NativeStatus,
  PhonePin,
  PhoneQr,
  PhoneStatus,
  SecurityPayload,
  SettingsPayload,
  TeacherPayload,
  VoiceStatus,
} from '@/types';

declare global {
  interface Window {
    __MAYA_BRIDGE__?: { baseUrl: string; token?: string };
    __TAURI_INTERNALS__?: unknown;
  }
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

interface BridgeTarget {
  baseUrl: string;
  token: string;
}

type InvokeFn = <T>(cmd: string, args?: Record<string, unknown>) => Promise<T>;
type ListenFn = (
  event: string,
  handler: (event: { payload: unknown }) => void,
) => Promise<() => void>;

let target: BridgeTarget | null = null;
let invokeFn: InvokeFn | null = null;
let listenFn: ListenFn | null = null;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export function isTauri(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;
}

export function isBridgeConnected(): boolean {
  return target !== null;
}

async function loadTauriApis(): Promise<void> {
  if (invokeFn && listenFn) return;
  const [core, event] = await Promise.all([
    import('@tauri-apps/api/core'),
    import('@tauri-apps/api/event'),
  ]);
  invokeFn = core.invoke as InvokeFn;
  listenFn = event.listen as unknown as ListenFn;
}

function setTarget(baseUrl: string, token?: string | null): void {
  target = { baseUrl: baseUrl.replace(/\/+$/, ''), token: token ?? '' };
}

async function probeHealth(baseUrl: string): Promise<boolean> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    const res = await fetch(`${baseUrl.replace(/\/+$/, '')}/health`, {
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!res.ok) return false;
    const data = (await res.json()) as { service?: string };
    return data.service === 'maya-bridge';
  } catch {
    return false;
  }
}

/**
 * Resolve the local Python bridge.
 *
 * - Tauri: ask the Rust shell (`bridge_status`) and poll until the sidecar
 *   prints its port + token.
 * - Browser dev / tests: use `window.__MAYA_BRIDGE__` or Vite env vars.
 */
export async function connectBridge(
  onState?: (status: BridgeStatus) => void,
): Promise<BridgeStatus> {
  if (typeof window !== 'undefined' && window.__MAYA_BRIDGE__) {
    const manual = window.__MAYA_BRIDGE__;
    setTarget(manual.baseUrl, manual.token);
    if (await probeHealth(manual.baseUrl)) {
      const ok: BridgeStatus = { state: 'ready', base_url: manual.baseUrl };
      onState?.(ok);
      return ok;
    }
    target = null;
    const failed: BridgeStatus = {
      state: 'error',
      error: `No Maya bridge answered at ${manual.baseUrl}.`,
    };
    onState?.(failed);
    return failed;
  }

  if (isTauri()) {
    await loadTauriApis();
    let last: BridgeStatus = { state: 'starting' };
    for (let attempt = 0; attempt < 200; attempt += 1) {
      try {
        last = await invokeFn!<BridgeStatus>('bridge_status');
      } catch (error) {
        last = {
          state: 'error',
          error: error instanceof Error ? error.message : String(error),
        };
      }
      onState?.(last);
      if (last.state === 'ready' && last.base_url) {
        setTarget(last.base_url, last.token);
        return last;
      }
      if (last.state === 'error') {
        target = null;
        return last;
      }
      await sleep(250);
    }
    const timeout: BridgeStatus = {
      state: 'error',
      error: 'Maya backend did not start in time.',
    };
    onState?.(timeout);
    return timeout;
  }

  // Browser preview: VITE_MAYA_BRIDGE_URL + VITE_MAYA_BRIDGE_TOKEN.
  const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env ?? {};
  const url = env.VITE_MAYA_BRIDGE_URL;
  if (url) {
    setTarget(url, env.VITE_MAYA_BRIDGE_TOKEN);
    if (await probeHealth(url)) {
      const ok: BridgeStatus = { state: 'ready', base_url: url };
      onState?.(ok);
      return ok;
    }
    target = null;
    const failed: BridgeStatus = {
      state: 'error',
      error: `No Maya bridge answered at ${url}.`,
    };
    onState?.(failed);
    return failed;
  }

  const missing: BridgeStatus = {
    state: 'error',
    error:
      'Browser preview needs a running bridge. Launch the desktop app (npm run tauri dev), or set VITE_MAYA_BRIDGE_URL and VITE_MAYA_BRIDGE_TOKEN.',
  };
  onState?.(missing);
  return missing;
}

export async function restartBridge(): Promise<void> {
  if (!isTauri()) return;
  await loadTauriApis();
  target = null;
  await invokeFn!('restart_bridge');
}

export async function setCloseToTray(enabled: boolean): Promise<void> {
  if (!isTauri()) return;
  try {
    await loadTauriApis();
    await invokeFn!('set_close_to_tray', { enabled });
  } catch {
    // Non-fatal: only affects the native shell close button.
  }
}

export async function subscribeNavigate(
  handler: (target: string) => void,
): Promise<() => void> {
  if (!isTauri()) return () => undefined;
  try {
    await loadTauriApis();
    return await listenFn!('navigate', (event) => {
      if (typeof event.payload === 'string') handler(event.payload);
    });
  } catch {
    return () => undefined;
  }
}

async function request<T>(
  path: string,
  options: { method?: string; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  if (!target) throw new ApiError(0, 'Maya bridge is not connected.');
  const headers: Record<string, string> = {};
  if (target.token) headers.Authorization = `Bearer ${target.token}`;
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  let res: Response;
  try {
    res = await fetch(`${target.baseUrl}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Cannot reach the Maya backend.');
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (typeof data.detail === 'string' && data.detail) detail = data.detail;
    } catch {
      // keep generic message
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

/* ── native ─────────────────────────────────────────────────────────── */

export const getNativeStatus = () => request<NativeStatus>('/api/native/status');
export const runNativeSelfTest = () =>
  request<NativeSelfTest>('/api/native/selftest', { method: 'POST' });
export const resetNative = () =>
  request<{ ok: boolean; status: NativeStatus; error?: string }>('/api/native/reset', {
    method: 'POST',
  });

/* ── monitor ────────────────────────────────────────────────────────── */

export const getMonitor = (signal?: AbortSignal) =>
  request<MonitorSnapshot>('/api/monitor', { signal });

/* ── settings ───────────────────────────────────────────────────────── */

export const getSettings = () => request<SettingsPayload>('/api/settings');
export const updateSettings = (changes: Record<string, unknown>) =>
  request<SettingsPayload>('/api/settings', { method: 'POST', body: { changes } });

/* ── chat ───────────────────────────────────────────────────────────── */

export const getChat = () => request<ChatPayload>('/api/chat');
export const newChat = () => request<ChatPayload>('/api/chat/new', { method: 'POST' });
export const cancelChat = () => request<{ ok: boolean }>('/api/chat/cancel', { method: 'POST' });
export const setChatPersona = (persona: string) =>
  request<ChatPayload>('/api/chat/persona', { method: 'POST', body: { persona } });

export async function streamChat(
  message: string,
  persona: string | null,
  onEvent: (event: ChatStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  if (!target) throw new ApiError(0, 'Maya bridge is not connected.');
  const res = await fetch(`${target.baseUrl}/api/chat`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${target.token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ message, persona }),
    signal,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (typeof data.detail === 'string' && data.detail) detail = data.detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
  if (!res.body) throw new ApiError(0, 'Streaming is unavailable.');
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let boundary = buffer.indexOf('\n\n');
    while (boundary >= 0) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const payload = block
        .split('\n')
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trim())
        .join('\n');
      if (payload) {
        try {
          onEvent(JSON.parse(payload) as ChatStreamEvent);
        } catch {
          // ignore malformed keep-alive fragments
        }
      }
      boundary = buffer.indexOf('\n\n');
    }
  }
}

/* ── voice ──────────────────────────────────────────────────────────── */

export const getVoiceStatus = () => request<VoiceStatus>('/api/voice/status');
export const voiceListen = (lang?: string, seconds?: number) =>
  request<{ text: string }>('/api/voice/listen', {
    method: 'POST',
    body: { lang: lang ?? null, seconds: seconds ?? null },
  });
export const voiceSpeak = (text: string, lang = 'english') =>
  request<{ message: string }>('/api/voice/speak', {
    method: 'POST',
    body: { text, lang },
  });
export const voiceStop = () =>
  request<{ stopped: boolean }>('/api/voice/stop', { method: 'POST' });

/* ── phone remote ───────────────────────────────────────────────────── */

export const getPhoneStatus = () => request<PhoneStatus>('/api/phone/status');
export const startPhone = () => request<PhoneStatus>('/api/phone/start', { method: 'POST' });
export const stopPhone = () => request<PhoneStatus>('/api/phone/stop', { method: 'POST' });
export const getPhonePin = () => request<PhonePin>('/api/phone/pin', { method: 'POST' });
export const getPhoneQr = () => request<PhoneQr>('/api/phone/qr', { method: 'POST' });

/* ── security ───────────────────────────────────────────────────────── */

export const getSecurityStatus = () => request<SecurityPayload>('/api/security/status');
export const securityLock = () =>
  request<{ message: string; status: SecurityPayload }>('/api/security/lock', { method: 'POST' });
export const securityUnlock = (pin: string) =>
  request<{ message: string; unlocked: boolean; status: SecurityPayload }>(
    '/api/security/unlock',
    { method: 'POST', body: { pin } },
  );
export const securitySetPin = (pin: string, oldPin?: string) =>
  request<{ message: string; status: SecurityPayload }>('/api/security/set-pin', {
    method: 'POST',
    body: { pin, old_pin: oldPin ?? null },
  });

/* ── teacher / diagnostics ──────────────────────────────────────────── */

export const getTeacher = () => request<TeacherPayload>('/api/teacher');
export const getDiagnostics = () => request<Diagnostics>('/api/diagnostics');

/* ── helpers ────────────────────────────────────────────────────────── */

export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fall through to legacy path (WebView2 custom scheme)
  }
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return String(error);
}
