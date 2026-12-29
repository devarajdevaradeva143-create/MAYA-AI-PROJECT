import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '@/App';
import {
  connectBridge,
  getSettings,
  getNativeStatus,
  setCloseToTray,
  subscribeNavigate,
  updateSettings,
  restartBridge,
} from '@/lib/bridge';
import { nativeStatusFixture, settingsPayloadFixture } from '@/test/fixtures';

vi.mock('@/lib/bridge', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/lib/bridge')>();
  return {
    ...actual,
    connectBridge: vi.fn(),
    restartBridge: vi.fn(),
    setCloseToTray: vi.fn(),
    getSettings: vi.fn(),
    updateSettings: vi.fn(),
    getNativeStatus: vi.fn(),
    subscribeNavigate: vi.fn(),
    runNativeSelfTest: vi.fn(),
    getPhoneStatus: vi.fn(),
    startPhone: vi.fn(),
    stopPhone: vi.fn(),
    getDiagnostics: vi.fn(),
    copyText: vi.fn(),
    streamChat: vi.fn(),
    cancelChat: vi.fn(),
  };
});

vi.mock('@/pages/ChatPage', () => ({ ChatPage: () => <div>Chat page stub</div> }));
vi.mock('@/pages/VoicePage', () => ({ VoicePage: () => <div>Voice page stub</div> }));
vi.mock('@/pages/MonitorPage', () => ({ MonitorPage: () => <div>Monitoring page stub</div> }));
vi.mock('@/pages/PhonePage', () => ({ PhonePage: () => <div>Phone page stub</div> }));
vi.mock('@/pages/TeacherPage', () => ({ TeacherPage: () => <div>Teacher page stub</div> }));
vi.mock('@/pages/SecurityPage', () => ({ SecurityPage: () => <div>Security page stub</div> }));
vi.mock('@/pages/SettingsPage', () => ({ SettingsPage: () => <div>Settings page stub</div> }));

const connectBridgeMock = vi.mocked(connectBridge);
const restartBridgeMock = vi.mocked(restartBridge);
const setCloseToTrayMock = vi.mocked(setCloseToTray);
const getSettingsMock = vi.mocked(getSettings);
const updateSettingsMock = vi.mocked(updateSettings);
const getNativeStatusMock = vi.mocked(getNativeStatus);
const subscribeNavigateMock = vi.mocked(subscribeNavigate);

let navigateHandler: ((target: string) => void) | null = null;
let unlisten = vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  navigateHandler = null;
  unlisten = vi.fn();
  connectBridgeMock.mockResolvedValue({
    state: 'ready',
    base_url: 'http://127.0.0.1:4321',
    token: 'secret',
  });
  restartBridgeMock.mockResolvedValue(undefined);
  setCloseToTrayMock.mockResolvedValue(undefined);
  getSettingsMock.mockResolvedValue(settingsPayloadFixture);
  updateSettingsMock.mockImplementation(async (changes) => ({
    ...settingsPayloadFixture,
    values: { ...settingsPayloadFixture.values, ...changes },
  }));
  getNativeStatusMock.mockResolvedValue(nativeStatusFixture);
  subscribeNavigateMock.mockImplementation(async (handler) => {
    navigateHandler = handler;
    return unlisten;
  });
});

async function bootApp() {
  const user = userEvent.setup();
  const result = render(<App />);
  expect(await screen.findByRole('heading', { level: 1, name: 'Chat' })).toBeInTheDocument();
  return { user, ...result };
}

describe('App shell', () => {
  it('boots, shows the connection screen, then all seven workspace pages', async () => {
    let resolveConnect: ((value: Awaited<ReturnType<typeof connectBridge>>) => void) | undefined;
    connectBridgeMock.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveConnect = resolve;
        }),
    );
    render(<App />);
    expect(screen.getByText(/Starting Maya services/)).toBeInTheDocument();

    await act(async () => {
      resolveConnect?.({ state: 'ready', base_url: 'http://127.0.0.1:4321', token: 'secret' });
    });

    expect(await screen.findByText('Chat page stub')).toBeInTheDocument();
    const nav = screen.getByRole('navigation');
    const labels = Array.from(nav.querySelectorAll('button')).map((button) => button.textContent?.trim());
    expect(labels).toEqual([
      'Chat',
      'Voice',
      'Monitoring',
      'Phone Remote',
      'English Teacher',
      'Security',
      'Settings',
    ]);
    expect(screen.getByText('3/3 native cores')).toBeInTheDocument();
    expect(screen.getByText('Native acceleration ready')).toBeInTheDocument();
    expect(setCloseToTrayMock).toHaveBeenCalledWith(true);
    expect(getSettingsMock).toHaveBeenCalledTimes(1);
  });

  it('navigates between pages from the sidebar', async () => {
    const { user } = await bootApp();
    const nav = screen.getByRole('navigation');

    await user.click(screen.getByRole('button', { name: 'Voice' }));
    expect(screen.getByRole('heading', { level: 1, name: 'Voice' })).toBeInTheDocument();
    expect(screen.getByText('Voice page stub')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Voice' })).toHaveAttribute('aria-current', 'page');

    await user.click(screen.getByRole('button', { name: 'Phone Remote' }));
    expect(screen.getByText('Phone page stub')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'English Teacher' }));
    expect(screen.getByText('Teacher page stub')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Security' }));
    expect(screen.getByText('Security page stub')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Monitoring' }));
    expect(screen.getByText('Monitoring page stub')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Settings' }));
    expect(screen.getByText('Settings page stub')).toBeInTheDocument();
  });

  it('opens the command palette with Ctrl+K, filters and runs a page command', async () => {
    const { user } = await bootApp();
    await user.keyboard('{Control>}k{/Control}');
    expect(screen.getByRole('dialog', { name: 'Command palette' })).toBeInTheDocument();

    await user.type(screen.getByLabelText('Search commands'), 'monitor');
    expect(screen.queryByText('Go to Chat')).not.toBeInTheDocument();
    await user.keyboard('{Enter}');

    await waitFor(() =>
      expect(screen.getByRole('heading', { level: 1, name: 'Monitoring' })).toBeInTheDocument(),
    );
    expect(screen.getByText('Monitoring page stub')).toBeInTheDocument();
    expect(screen.queryByRole('dialog', { name: 'Command palette' })).not.toBeInTheDocument();
  });

  it('opens Quick Ask with Ctrl+Shift+Space and via the command palette', async () => {
    const { user } = await bootApp();
    await user.keyboard('{Control>}{Shift>} {/Shift}{/Control}');
    expect(await screen.findByRole('dialog', { name: 'Quick ask Maya' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Close quick ask' }));
    expect(screen.queryByRole('dialog', { name: 'Quick ask Maya' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Commands/ }));
    await user.click(screen.getByRole('button', { name: /Open Quick Ask/ }));
    expect(await screen.findByRole('dialog', { name: 'Quick ask Maya' })).toBeInTheDocument();
  });

  it('toggles the theme and persists it through settings', async () => {
    const { user } = await bootApp();
    const toggle = screen.getByRole('button', { name: 'Toggle theme' });
    expect(toggle).toHaveAttribute('title', 'Switch to light theme');

    await user.click(toggle);
    await waitFor(() => expect(updateSettingsMock).toHaveBeenCalledWith({ 'ui.theme': 'light' }));
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Toggle theme' })).toHaveAttribute(
        'title',
        'Switch to dark theme',
      ),
    );
  });

  it('reacts to native tray navigation events', async () => {
    await bootApp();
    await waitFor(() => expect(navigateHandler).not.toBeNull());

    await act(async () => {
      navigateHandler?.('settings');
    });
    expect(screen.getByText('Settings page stub')).toBeInTheDocument();

    await act(async () => {
      navigateHandler?.('quick-ask');
    });
    expect(await screen.findByRole('dialog', { name: 'Quick ask Maya' })).toBeInTheDocument();

    await userEvent.keyboard('{Escape}');
    await act(async () => {
      navigateHandler?.('new-chat');
    });
    expect(screen.getByText('Chat page stub')).toBeInTheDocument();
  });

  it('shows an offline screen and retries the bridge', async () => {
    const user = userEvent.setup();
    connectBridgeMock.mockResolvedValueOnce({
      state: 'error',
      error: 'Python sidecar crashed',
    });
    render(<App />);

    expect(await screen.findByText('Maya backend is offline')).toBeInTheDocument();
    expect(screen.getByText('Python sidecar crashed')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Retry connection/i }));
    expect(await screen.findByText('Chat page stub')).toBeInTheDocument();
    expect(restartBridgeMock).toHaveBeenCalledTimes(1);
  });
});
