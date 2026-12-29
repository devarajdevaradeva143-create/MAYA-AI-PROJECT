import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithApp } from '@/test/render';
import {
  chatPayloadFixture,
  diagnosticsFixture,
  monitorSnapshotFixture,
  nativeStatusFixture,
  phoneStatusFixture,
  securityPayloadFixture,
  settingsPayloadFixture,
  teacherPayloadFixture,
  voiceStatusFixture,
} from '@/test/fixtures';
import { ChatPage } from '@/pages/ChatPage';
import { VoicePage } from '@/pages/VoicePage';
import { MonitorPage } from '@/pages/MonitorPage';
import { PhonePage } from '@/pages/PhonePage';
import { TeacherPage } from '@/pages/TeacherPage';
import { SecurityPage } from '@/pages/SecurityPage';
import { SettingsPage } from '@/pages/SettingsPage';
import {
  copyText,
  getChat,
  getDiagnostics,
  getMonitor,
  getPhonePin,
  getPhoneQr,
  getPhoneStatus,
  getSecurityStatus,
  getSettings,
  getTeacher,
  getVoiceStatus,
  newChat,
  resetNative,
  runNativeSelfTest,
  securityLock,
  securitySetPin,
  securityUnlock,
  setChatPersona,
  setCloseToTray,
  startPhone,
  stopPhone,
  streamChat,
  updateSettings,
  voiceListen,
  voiceSpeak,
  voiceStop,
} from '@/lib/bridge';

vi.mock('@/lib/bridge', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/lib/bridge')>();
  return {
    ...actual,
    copyText: vi.fn(),
    getChat: vi.fn(),
    newChat: vi.fn(),
    cancelChat: vi.fn().mockResolvedValue({ ok: true }),
    setChatPersona: vi.fn(),
    streamChat: vi.fn(),
    securityLock: vi.fn(),
    getVoiceStatus: vi.fn(),
    voiceListen: vi.fn(),
    voiceSpeak: vi.fn(),
    voiceStop: vi.fn(),
    getMonitor: vi.fn(),
    getPhoneStatus: vi.fn(),
    startPhone: vi.fn(),
    stopPhone: vi.fn(),
    getPhonePin: vi.fn(),
    getPhoneQr: vi.fn(),
    getTeacher: vi.fn(),
    getSecurityStatus: vi.fn(),
    securityUnlock: vi.fn(),
    securitySetPin: vi.fn(),
    getSettings: vi.fn(),
    updateSettings: vi.fn(),
    setCloseToTray: vi.fn(),
    runNativeSelfTest: vi.fn(),
    resetNative: vi.fn(),
    getDiagnostics: vi.fn(),
  };
});

const getChatMock = vi.mocked(getChat);
const newChatMock = vi.mocked(newChat);
const streamChatMock = vi.mocked(streamChat);
const securityLockMock = vi.mocked(securityLock);
const getVoiceStatusMock = vi.mocked(getVoiceStatus);
const voiceListenMock = vi.mocked(voiceListen);
const voiceSpeakMock = vi.mocked(voiceSpeak);
const voiceStopMock = vi.mocked(voiceStop);
const getMonitorMock = vi.mocked(getMonitor);
const getPhoneStatusMock = vi.mocked(getPhoneStatus);
const startPhoneMock = vi.mocked(startPhone);
const stopPhoneMock = vi.mocked(stopPhone);
const getPhonePinMock = vi.mocked(getPhonePin);
const getPhoneQrMock = vi.mocked(getPhoneQr);
const getTeacherMock = vi.mocked(getTeacher);
const getSecurityStatusMock = vi.mocked(getSecurityStatus);
const securityUnlockMock = vi.mocked(securityUnlock);
const securitySetPinMock = vi.mocked(securitySetPin);
const getSettingsMock = vi.mocked(getSettings);
const updateSettingsMock = vi.mocked(updateSettings);
const setCloseToTrayMock = vi.mocked(setCloseToTray);
const runNativeSelfTestMock = vi.mocked(runNativeSelfTest);
const resetNativeMock = vi.mocked(resetNative);
const getDiagnosticsMock = vi.mocked(getDiagnostics);
const copyTextMock = vi.mocked(copyText);
void setChatPersona;
void newChatMock;

beforeEach(() => {
  vi.clearAllMocks();
  copyTextMock.mockResolvedValue(true);
  setCloseToTrayMock.mockResolvedValue(undefined);
  getChatMock.mockResolvedValue(chatPayloadFixture);
  newChatMock.mockResolvedValue({ ...chatPayloadFixture, messages: [] });
  getVoiceStatusMock.mockResolvedValue(voiceStatusFixture);
  voiceListenMock.mockResolvedValue({ text: 'Hello from voice' });
  voiceSpeakMock.mockResolvedValue({ message: 'Spoken.' });
  voiceStopMock.mockResolvedValue({ stopped: true });
  getMonitorMock.mockResolvedValue(monitorSnapshotFixture);
  getPhoneStatusMock.mockResolvedValue(phoneStatusFixture);
  startPhoneMock.mockResolvedValue(phoneStatusFixture);
  stopPhoneMock.mockResolvedValue({ ...phoneStatusFixture, running: false });
  getPhonePinMock.mockResolvedValue({ pin: '123456', expires_in: 120, expires_at: 0 });
  getPhoneQrMock.mockResolvedValue({ png_base64: 'iVBORw0KGgo=', expires_in: 120, host: '0.0.0.0', port: 8420 });
  getTeacherMock.mockResolvedValue(teacherPayloadFixture);
  getSecurityStatusMock.mockResolvedValue(securityPayloadFixture);
  securityLockMock.mockResolvedValue({
    message: 'Locked.',
    status: { ...securityPayloadFixture, locked: true, status: { ...securityPayloadFixture.status, locked: true } },
  });
  securityUnlockMock.mockResolvedValue({
    message: 'Unlocked. Maya is ready.',
    unlocked: true,
    status: securityPayloadFixture,
  });
  securitySetPinMock.mockResolvedValue({
    message: 'PIN set. Maya is now locked.',
    status: { ...securityPayloadFixture, locked: true, pin_set: true },
  });
  getSettingsMock.mockResolvedValue(settingsPayloadFixture);
  updateSettingsMock.mockImplementation(async (changes) => ({
    ...settingsPayloadFixture,
    values: { ...settingsPayloadFixture.values, ...changes },
  }));
  runNativeSelfTestMock.mockResolvedValue({
    ok: true,
    summary: '2/2 native cores passed.',
    rust: { available: true, passed: true, detail: 'PBKDF2 vector matches' },
    cpp: { available: true, passed: true, detail: 'Audio DSP OK' },
  });
  resetNativeMock.mockResolvedValue({ ok: true, status: nativeStatusFixture });
  getDiagnosticsMock.mockResolvedValue(diagnosticsFixture);
});

describe('ChatPage', () => {
  it('loads history, streams a reply and handles slash commands', async () => {
    const user = userEvent.setup();
    streamChatMock.mockImplementation(async (_message, _persona, onEvent) => {
      onEvent({ type: 'chunk', text: 'Sure, ' });
      onEvent({
        type: 'done',
        chat: {
          ...chatPayloadFixture,
          messages: [
            { role: 'assistant', content: 'Hello! I am Maya.' },
            { role: 'user', content: 'What is up?' },
            { role: 'assistant', content: 'Sure, all good.' },
          ],
        },
      });
    });
    const { app } = renderWithApp(<ChatPage />);

    expect(await screen.findByText('Hello! I am Maya.')).toBeInTheDocument();
    expect(screen.getByText('Local engine')).toBeInTheDocument();

    const composer = screen.getByLabelText('Message Maya');
    await user.type(composer, 'What is up?');
    await user.click(screen.getByLabelText('Send message'));

    await waitFor(() => expect(streamChatMock).toHaveBeenCalledTimes(1));
    expect(streamChatMock.mock.calls[0][0]).toBe('What is up?');
    expect(await screen.findByText('Sure, all good.')).toBeInTheDocument();

    await user.type(composer, '/settings{Enter}');
    expect(app.navigate).toHaveBeenCalledWith('settings');

    await user.type(composer, '/help{Enter}');
    expect(await screen.findByText(/Available commands:/)).toBeInTheDocument();
    expect(screen.getByText(/\/persona/)).toBeInTheDocument();
  });

  it('shows load errors with a retry button', async () => {
    const user = userEvent.setup();
    getChatMock.mockRejectedValueOnce(new Error('bridge offline'));
    renderWithApp(<ChatPage />);
    expect(await screen.findByText('bridge offline')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Retry/i }));
    expect(await screen.findByText('Hello! I am Maya.')).toBeInTheDocument();
  });
});

describe('VoicePage', () => {
  it('shows engines, transcribes and sends the transcript to chat', async () => {
    const user = userEvent.setup();
    const { app } = renderWithApp(<VoicePage />);

    expect(await screen.findByText('Speech → Text')).toBeInTheDocument();
    expect(screen.getByText('Text → Speech')).toBeInTheDocument();
    expect(screen.getByText(/Whisper ready/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Start listening/i }));
    expect((await screen.findAllByText('Hello from voice')).length).toBeGreaterThan(0);
    expect(voiceListenMock).toHaveBeenCalledWith('en', 5);

    await user.click(screen.getByRole('button', { name: /Send to Chat/i }));
    expect(app.seedChat).toHaveBeenCalledWith('Hello from voice');
    expect(app.navigate).toHaveBeenCalledWith('chat');

    await user.type(screen.getByPlaceholderText(/Type something for Maya to say/), 'Good morning');
    await user.click(screen.getByRole('button', { name: /^Speak$/i }));
    await waitFor(() => expect(voiceSpeakMock).toHaveBeenCalledWith('Good morning', 'english'));
    expect((await screen.findAllByText('Spoken.')).length).toBeGreaterThan(0);
  });
});

describe('MonitorPage', () => {
  it('shows live telemetry, disks, vitals and top processes', async () => {
    renderWithApp(<MonitorPage />);

    expect(await screen.findByText('System Monitoring')).toBeInTheDocument();
    expect(screen.getByText('38%')).toBeInTheDocument();
    expect(screen.getByText('8.4 GB / 16.0 GB')).toBeInTheDocument();
    expect(screen.getByText(/AMD Radeon Graphics/)).toBeInTheDocument();
    expect(screen.getByText('maya-desktop.exe')).toBeInTheDocument();
    expect(screen.getByText('54.2 °C')).toBeInTheDocument();
    expect(screen.getByText('1d 1h 1m')).toBeInTheDocument();
    expect(screen.getByText(/256\.0 \/ 512\.0 GB/)).toBeInTheDocument();
    expect(screen.getByText(/Paired phone: Deva Pixel/)).toBeInTheDocument();
  });

  it('shows telemetry errors', async () => {
    getMonitorMock.mockRejectedValue(new Error('no telemetry'));
    renderWithApp(<MonitorPage />);
    expect(await screen.findByText('no telemetry')).toBeInTheDocument();
  });
});

describe('PhonePage', () => {
  it('renders the running server and creates PIN and QR codes', async () => {
    const user = userEvent.setup();
    renderWithApp(<PhonePage />);

    expect(await screen.findByText('LAN Phone Server')).toBeInTheDocument();
    expect(screen.getByText('http://192.168.1.20:8420')).toBeInTheDocument();
    expect(screen.getByText('Deva Pixel')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Generate PIN/i }));
    expect(await screen.findByText('1 2 3 4 5 6')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Show QR/i }));
    expect(await screen.findByAltText('Maya phone pairing QR code')).toBeInTheDocument();
    expect(screen.getAllByText(/expires in \d+s/i).length).toBeGreaterThan(0);
  });

  it('starts a stopped server', async () => {
    const user = userEvent.setup();
    getPhoneStatusMock.mockResolvedValue({ ...phoneStatusFixture, running: false });
    renderWithApp(<PhonePage />);

    expect(await screen.findByText('Stopped')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Start server/i }));
    await waitFor(() => expect(startPhoneMock).toHaveBeenCalledTimes(1));
    expect(await screen.findByText('Running · accepting pairings')).toBeInTheDocument();
  });
});

describe('TeacherPage', () => {
  it('shows today’s lesson, progress stats and seeds chat practice', async () => {
    const user = userEvent.setup();
    const { app } = renderWithApp(<TeacherPage />);

    expect(await screen.findByText('serendipity')).toBeInTheDocument();
    expect(screen.getByText('Finding something good by chance.')).toBeInTheDocument();
    expect(screen.getByText('75%')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText('Break the ice')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Practise this word/i }));
    expect(app.seedChat).toHaveBeenCalledWith(
      'Teach me how to use the word "serendipity" in three new sentences.',
      'teacher',
      true,
    );
    expect(app.navigate).toHaveBeenCalledWith('chat');

    await user.click(screen.getByRole('button', { name: /^Ask Maya$/i }));
    expect(app.seedChat).toHaveBeenCalledWith('Tell me about your hometown.', 'teacher', true);
  });
});

describe('SecurityPage', () => {
  it('locks Maya and shows the unlock banner', async () => {
    const user = userEvent.setup();
    renderWithApp(<SecurityPage />);

    expect(await screen.findByText('A PIN is protecting Maya')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Lock now/i }));
    await waitFor(() => expect(securityLockMock).toHaveBeenCalledTimes(1));
    expect(await screen.findByText('Maya is locked')).toBeInTheDocument();
  });

  it('renders JSON-string alerts from the bridge as readable details', async () => {
    getSecurityStatusMock.mockResolvedValueOnce({
      ...securityPayloadFixture,
      alerts: ['{"timestamp":"2026-11-20 12:48:11","detail":"Wrong PIN while changing PIN"}'],
    });
    renderWithApp(<SecurityPage />);
    expect(await screen.findByText('Wrong PIN while changing PIN')).toBeInTheDocument();
    expect(screen.getByText('2026-11-20 12:48:11')).toBeInTheDocument();
  });

  it('unlocks with a PIN and surfaces wrong-PIN messages', async () => {
    const user = userEvent.setup();
    const lockedPayload = {
      ...securityPayloadFixture,
      locked: true,
      status: { ...securityPayloadFixture.status, locked: true },
    };
    getSecurityStatusMock.mockResolvedValue(lockedPayload);
    securityUnlockMock
      .mockResolvedValueOnce({
        message: 'Current PIN is wrong.',
        unlocked: false,
        status: { ...lockedPayload, status: { ...lockedPayload.status, failed_attempts: 1 } },
      })
      .mockResolvedValueOnce({
        message: 'Unlocked. Maya is ready.',
        unlocked: true,
        status: securityPayloadFixture,
      });
    renderWithApp(<SecurityPage />);

    expect(await screen.findByText('Maya is locked')).toBeInTheDocument();
    const input = screen.getByLabelText('Unlock PIN');
    await user.type(input, '1111');
    await user.click(screen.getByRole('button', { name: /^Unlock$/i }));
    expect((await screen.findAllByText('Current PIN is wrong.')).length).toBeGreaterThan(0);

    await user.clear(input);
    await user.type(input, '2468');
    await user.click(screen.getByRole('button', { name: /^Unlock$/i }));
    await waitFor(() => expect(securityUnlockMock).toHaveBeenLastCalledWith('2468'));
    await waitFor(() => expect(screen.queryByText('Maya is locked')).not.toBeInTheDocument());
  });

  it('validates and rotates the PIN', async () => {
    const user = userEvent.setup();
    renderWithApp(<SecurityPage />);
    await screen.findByText('A PIN is protecting Maya');

    await user.click(screen.getByRole('button', { name: /Change PIN/i }));
    const current = screen.getByPlaceholderText('••••');
    const inputs = screen.getAllByPlaceholderText(/At least 4 digits|Repeat PIN/);
    await user.type(current, '1234');
    await user.type(inputs[0], '4321');
    await user.type(inputs[1], '9999');
    await user.click(screen.getByRole('button', { name: /Update PIN/i }));
    expect(await screen.findByText('New PINs do not match.')).toBeInTheDocument();
    expect(securitySetPinMock).not.toHaveBeenCalled();

    await user.clear(inputs[1]);
    await user.type(inputs[1], '4321');
    await user.click(screen.getByRole('button', { name: /Update PIN/i }));
    await waitFor(() => expect(securitySetPinMock).toHaveBeenCalledWith('4321', '1234'));
  });

  it('creates a first PIN when none is set', async () => {
    const user = userEvent.setup();
    getSecurityStatusMock.mockResolvedValue({
      ...securityPayloadFixture,
      pin_set: false,
      locked: false,
      status: { ...securityPayloadFixture.status, pin_set: false },
    });
    renderWithApp(<SecurityPage />);

    expect(await screen.findByText('Add a PIN to lock Maya.', { exact: false })).toBeInTheDocument();
    const fields = screen.getAllByPlaceholderText(/At least 4 digits|Repeat PIN/);
    await user.type(fields[0], '7788');
    await user.type(fields[1], '7788');
    await user.click(screen.getByRole('button', { name: /^Set PIN$/i }));
    await waitFor(() => expect(securitySetPinMock).toHaveBeenCalledWith('7788', undefined));
  });
});

describe('SettingsPage', () => {
  it('edits general settings and saves only dirty keys', async () => {
    const user = userEvent.setup();
    const { app } = renderWithApp(<SettingsPage />);

    expect(await screen.findByText('Appearance')).toBeInTheDocument();
    expect(screen.getByText('Close to system tray')).toBeInTheDocument();
    expect(screen.queryByText('Minimise to system tray')).not.toBeInTheDocument();
    expect(screen.queryByText('Configuration file')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Save changes/i })).not.toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/Language/), 'tamil');
    expect(screen.getByText('1 unsaved')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Save changes/i }));

    await waitFor(() =>
      expect(updateSettingsMock).toHaveBeenCalledWith({ language: 'tamil' }),
    );
    expect(app.refreshSettings).toHaveBeenCalled();
    expect(setCloseToTrayMock).toHaveBeenCalledWith(true);
    await waitFor(() => expect(screen.queryByText('1 unsaved')).not.toBeInTheDocument());
    expect(screen.queryByRole('button', { name: /Save changes/i })).not.toBeInTheDocument();
  });

  it('discards edits and switches theme instantly', async () => {
    const user = userEvent.setup();
    const { app } = renderWithApp(<SettingsPage />);
    await screen.findByText('Appearance');

    await user.selectOptions(screen.getByLabelText(/Language/), 'english');
    expect(screen.getByText('1 unsaved')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Discard/i }));
    expect(screen.queryByText('1 unsaved')).not.toBeInTheDocument();
    expect(screen.getByLabelText(/Language/)).toHaveValue('tanglish');

    await user.click(screen.getByRole('button', { name: /Light/i }));
    expect(app.changeTheme).toHaveBeenCalledWith('light', true);
  });

  it('runs native self-tests and diagnostics', async () => {
    const user = userEvent.setup();
    renderWithApp(<SettingsPage />);
    await screen.findByText('Appearance');

    await user.click(screen.getByRole('button', { name: /Native Cores/i }));
    expect(await screen.findByText('Hybrid native core')).toBeInTheDocument();
    expect(screen.getByText('3/3 active')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Run self-test/i }));
    expect((await screen.findAllByText('Self-test passed')).length).toBeGreaterThan(0);
    expect((await screen.findAllByText('2/2 native cores passed.')).length).toBeGreaterThan(0);
    expect(runNativeSelfTestMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: /Diagnostics/i }));
    expect(await screen.findByText(/line two/)).toBeInTheDocument();
    expect(getDiagnosticsMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: /Copy report/i }));
    await waitFor(() => expect(copyTextMock).toHaveBeenCalled());
    const copied = copyTextMock.mock.calls[0][0] as string;
    expect(copied).toContain('"app_version": "2.0.0"');
  });

  it('validates phone server port and saves engine settings', async () => {
    const user = userEvent.setup();
    renderWithApp(<SettingsPage />);
    await screen.findByText('Appearance');

    await user.click(screen.getByRole('button', { name: /Phone Server/i }));
    const portInput = screen.getByLabelText(/Port/);
    fireEvent.change(portInput, { target: { value: '9001' } });
    expect(screen.getByText('1 unsaved')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Save changes/i }));
    await waitFor(() => expect(updateSettingsMock).toHaveBeenCalledWith({ 'server.port': 9001 }));
    expect(screen.getByRole('heading', { name: 'Phone server' })).toBeInTheDocument();
  });
});
