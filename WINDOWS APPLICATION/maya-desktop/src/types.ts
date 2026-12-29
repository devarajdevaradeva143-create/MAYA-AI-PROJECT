export type PageKey =
  | 'chat'
  | 'voice'
  | 'monitor'
  | 'phone_remote'
  | 'teacher'
  | 'security'
  | 'settings';

export type ThemeMode = 'dark' | 'light' | 'system';

export interface BridgeStatus {
  state: 'starting' | 'ready' | 'error';
  base_url?: string | null;
  token?: string | null;
  error?: string | null;
}

export interface NativePart {
  name: string;
  available: boolean;
  active: boolean;
  detail?: string;
  dir?: string;
  version?: string;
  [key: string]: unknown;
}

export interface NativeStatus {
  disabled?: boolean;
  dir?: string;
  python: NativePart;
  rust: NativePart;
  cpp: NativePart;
}

export interface NativeSelfTest {
  ok: boolean;
  summary: string;
  disabled?: boolean;
  rust?: { available?: boolean; passed?: boolean | null; detail?: string; [k: string]: unknown };
  cpp?: { available?: boolean; passed?: boolean | null; detail?: string; [k: string]: unknown };
  [k: string]: unknown;
}

export interface SettingsPayload {
  values: Record<string, unknown>;
  cloud_configured: boolean;
  path: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system' | string;
  content: string;
}

export interface ChatPayload {
  messages: ChatMessage[];
  persona: string;
  personas: Record<string, string>;
  model: string;
  engine_enabled: boolean;
  cloud_enabled: boolean;
  cloud_configured: boolean;
  cloud_model: string;
}

export type ChatStreamEvent =
  | { type: 'chunk'; text: string }
  | { type: 'done'; chat: ChatPayload }
  | { type: 'error'; message: string };

export interface MonitorSnapshot {
  ts: number;
  cpu: { percent: number | null; cores: number; freq_mhz: number | null };
  ram: { total_gb: number | null; used_gb: number | null; percent: number | null };
  gpu: { name: string; percent: number | null };
  npu: { name: string; tops: number | null; percent: number | null };
  battery: { percent: number | null; plugged: boolean | null; seconds_left: number | null };
  temps: { cpu_c: number | null };
  disks: { mount: string; total_gb: number; used_gb: number; percent: number }[];
  uptime_s: number;
  network: {
    adapter: string | null;
    down_mbps: number | null;
    up_mbps: number | null;
    link_mbps: number | null;
  };
  phone_devices?: {
    device_id?: string;
    name?: string;
    battery_percent?: number | null;
    ram_percent?: number | null;
    storage_percent?: number | null;
  }[];
  top_processes?: { pid: number; name: string; memory_percent: number }[];
}

export interface VoiceStatus {
  stt: {
    engine: string;
    configured_engine: string;
    available: boolean;
    languages: string[];
    default_lang: string;
    listen_seconds: number;
    whisper_available: boolean;
    whisper_model: string | null;
    tamil_stt_available: boolean;
  };
  tts: {
    engine: string;
    selected: string;
    available: boolean;
    voices: string[];
    tamil_available: boolean;
    kuyil: { available: boolean; voices: string[]; selected_voice: string | null };
    piper: { available: boolean; voices: string[] };
  };
  native?: NativeStatus;
}

export interface PhoneDevice {
  device_id: string;
  name: string;
  battery_percent: number | null;
  last_seen: number | null;
}

export interface PhoneStatus {
  running: boolean;
  host: string;
  port: number;
  lan_ip: string;
  url: string;
  enabled: boolean;
  auto_start: boolean;
  devices: PhoneDevice[];
}

export interface PhonePin {
  pin: string;
  expires_in: number;
  expires_at: number;
}

export interface PhoneQr {
  png_base64: string;
  expires_in: number;
  host: string;
  port: number;
}

export interface SecurityAlert {
  ts?: number;
  time?: number;
  timestamp?: string | number;
  message?: string;
  detail?: string;
  reason?: string;
  kind?: string;
  [k: string]: unknown;
}

export interface SecurityStatus {
  pin_set: boolean;
  locked: boolean;
  session_locked?: boolean;
  last_unlock?: Record<string, unknown> | null;
  failed_attempts?: number;
  locked_out?: boolean;
  backup_code_set?: boolean;
  unauthorized_alerts?: number;
  [k: string]: unknown;
}

export interface SecurityPayload {
  status: SecurityStatus;
  alerts: Array<SecurityAlert | string>;
  pin_set: boolean;
  locked: boolean;
  voiceprint_enrolled?: boolean;
  face_available?: boolean;
}

export interface TeacherItem {
  title: string;
  tip: string;
  example: string;
}

export interface TeacherPayload {
  content: {
    daily_word: { word: string; meaning: string; example: string };
    grammar: TeacherItem[];
    pronunciation: TeacherItem[];
    idioms: { title: string; meaning: string; example: string }[];
    conversation: string[];
  };
  progress: Record<string, unknown>;
  topics: string[];
  levels: string[];
}

export interface Diagnostics {
  app_version: string;
  python: string;
  platform: string;
  native: NativeStatus;
  paths: { settings: string; logs: string };
  log_tail: string[];
}

export interface ToastItem {
  id: number;
  kind: 'success' | 'error' | 'info';
  title: string;
  message?: string;
}
