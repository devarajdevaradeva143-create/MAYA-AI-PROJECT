import type {
  ChatPayload,
  Diagnostics,
  MonitorSnapshot,
  NativeStatus,
  PhoneStatus,
  SecurityPayload,
  SettingsPayload,
  TeacherPayload,
  VoiceStatus,
} from '@/types';

export const nativeStatusFixture: NativeStatus = {
  python: { name: 'Python 3.13', available: true, active: true, detail: 'Service runtime' },
  rust: { name: 'maya_core', available: true, active: true, version: '0.1.0', detail: 'PBKDF2, SHA-256, HMAC' },
  cpp: { name: 'maya_native', available: true, active: true, detail: 'Audio pre-processing' },
  dir: '/repo/native/bin',
};

export const settingsPayloadFixture: SettingsPayload = {
  cloud_configured: true,
  path: 'C:\\Users\\devar\\.mayaai\\settings.yaml',
  values: {
    'ui.theme': 'dark',
    'ui.close_to_tray': true,
    'ui.minimize_to_tray': true,
    'ui.start_minimized': false,
    'ui.confirm_destructive': true,
    language: 'tanglish',
    'engine.enabled': true,
    'engine.model': 'llama-3.2-3b',
    'engine.hardware': 'auto',
    'engine.host': 'http://localhost:8080',
    'cloud.enabled': true,
    'cloud.system_prompt': '',
    'server.enabled': true,
    'server.auto_start': false,
    'server.host': '0.0.0.0',
    'server.port': 8420,
    'voice.tts.engine': 'auto',
    'voice.tts.volume': 100,
  },
};

export const chatPayloadFixture: ChatPayload = {
  messages: [{ role: 'assistant', content: 'Hello! I am Maya.' }],
  persona: 'maya',
  personas: { maya: 'Maya', teacher: 'English Teacher' },
  model: 'local-model',
  engine_enabled: true,
  cloud_enabled: false,
  cloud_configured: true,
  cloud_model: 'gemini',
};

export const monitorSnapshotFixture: MonitorSnapshot = {
  ts: 1_800_000_000,
  cpu: { percent: 37.5, cores: 8, freq_mhz: 3200 },
  ram: { total_gb: 16, used_gb: 8.4, percent: 52.5 },
  gpu: { name: 'AMD Radeon Graphics', percent: 18 },
  npu: { name: 'AMD Ryzen AI', tops: 16, percent: 4 },
  battery: { percent: 88, plugged: true, seconds_left: null },
  temps: { cpu_c: 54.2 },
  disks: [{ mount: 'C:\\', total_gb: 512, used_gb: 256, percent: 50 }],
  uptime_s: 90_061,
  network: { adapter: 'Wi-Fi', down_mbps: 12.5, up_mbps: 2.1, link_mbps: 866 },
  phone_devices: [{ device_id: 'device-1234567890', name: 'Deva Pixel', battery_percent: 76 }],
  top_processes: [{ pid: 4242, name: 'maya-desktop.exe', memory_percent: 6.5 }],
};

export const voiceStatusFixture: VoiceStatus = {
  stt: {
    engine: 'faster-whisper',
    configured_engine: 'auto',
    available: true,
    languages: ['en', 'ta'],
    default_lang: 'en',
    listen_seconds: 5,
    whisper_available: true,
    whisper_model: 'small',
    tamil_stt_available: true,
  },
  tts: {
    engine: 'edge-tts',
    selected: 'auto',
    available: true,
    voices: ['en-US-AriaNeural'],
    tamil_available: true,
    kuyil: { available: true, voices: ['Tamil Female'], selected_voice: 'Tamil Female' },
    piper: { available: false, voices: [] },
  },
  native: nativeStatusFixture,
};

export const phoneStatusFixture: PhoneStatus = {
  running: true,
  host: '0.0.0.0',
  port: 8420,
  lan_ip: '192.168.1.20',
  url: 'http://192.168.1.20:8420',
  enabled: true,
  auto_start: false,
  devices: [
    { device_id: 'device-1234567890', name: 'Deva Pixel', battery_percent: 76, last_seen: 1_800_000_000 },
  ],
};

export const securityPayloadFixture: SecurityPayload = {
  pin_set: true,
  locked: false,
  voiceprint_enrolled: true,
  face_available: false,
  status: {
    pin_set: true,
    locked: false,
    failed_attempts: 0,
    locked_out: false,
    backup_code_set: false,
    unauthorized_alerts: 1,
    last_unlock: { method: 'pin', ts: 1_800_000_000 },
  },
  alerts: [{ ts: 1_800_000_000, message: 'Wrong PIN attempt' }],
};

export const teacherPayloadFixture: TeacherPayload = {
  content: {
    daily_word: { word: 'serendipity', meaning: 'Finding something good by chance.', example: 'We met by serendipity.' },
    grammar: [{ title: 'Present perfect', tip: 'Use have/has + past participle.', example: 'I have finished.' }],
    pronunciation: [{ title: 'TH sound', tip: 'Tongue between teeth.', example: 'Think about three things.' }],
    idioms: [{ title: 'Break the ice', meaning: 'Start a conversation.', example: 'A joke can break the ice.' }],
    conversation: ['Tell me about your hometown.'],
  },
  progress: {
    streak: 4,
    best_streak: 9,
    completed: 12,
    totals: { attempts: 20, correct: 15 },
    topics: { Vocabulary: { attempts: 10, correct: 8 } },
  },
  topics: ['Vocabulary', 'Grammar'],
  levels: ['Beginner', 'Intermediate'],
};

export const diagnosticsFixture: Diagnostics = {
  app_version: '2.0.0',
  python: '3.13.18',
  platform: 'Windows 11',
  native: nativeStatusFixture,
  paths: { settings: 'C:\\maya\\settings.yaml', logs: 'C:\\maya\\logs' },
  log_tail: ['line one', 'line two'],
};
