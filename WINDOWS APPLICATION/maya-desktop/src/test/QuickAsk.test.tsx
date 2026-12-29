import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QuickAsk } from '@/components/QuickAsk';
import { cancelChat, errorMessage, streamChat } from '@/lib/bridge';

vi.mock('@/lib/bridge', () => ({
  streamChat: vi.fn(),
  cancelChat: vi.fn(),
  errorMessage: (error: unknown) => (error instanceof Error ? error.message : String(error)),
}));

const streamChatMock = vi.mocked(streamChat);
const cancelChatMock = vi.mocked(cancelChat);
void errorMessage;

beforeEach(() => {
  vi.clearAllMocks();
  cancelChatMock.mockResolvedValue({ ok: true });
});

describe('QuickAsk', () => {
  it('renders nothing when closed', () => {
    const { container } = render(
      <QuickAsk open={false} onClose={vi.fn()} onOpenChat={vi.fn()} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('streams an answer from a suggestion and opens full chat', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const onOpenChat = vi.fn();
    streamChatMock.mockImplementation(async (_message, _persona, onEvent) => {
      onEvent({ type: 'chunk', text: 'Your PC ' });
      onEvent({ type: 'chunk', text: 'looks healthy.' });
    });

    render(<QuickAsk open onClose={onClose} onOpenChat={onOpenChat} />);
    await user.click(screen.getByRole('button', { name: 'Summarise my PC status' }));

    expect(await screen.findByText('Your PC looks healthy.')).toBeInTheDocument();
    expect(streamChatMock).toHaveBeenCalledWith(
      'Summarise my PC status',
      null,
      expect.any(Function),
      expect.any(AbortSignal),
    );

    await user.click(screen.getByRole('button', { name: /Open full chat/ }));
    expect(onClose).toHaveBeenCalled();
    expect(onOpenChat).toHaveBeenCalled();
  });

  it('sends a typed question and reports stream errors', async () => {
    const user = userEvent.setup();
    streamChatMock.mockResolvedValue(undefined);
    render(<QuickAsk open onClose={vi.fn()} onOpenChat={vi.fn()} />);

    const input = screen.getByPlaceholderText('Ask anything…');
    await user.type(input, 'Hello Maya{Enter}');
    await waitFor(() => expect(streamChatMock).toHaveBeenCalledTimes(1));
    expect(streamChatMock.mock.calls[0][0]).toBe('Hello Maya');

    streamChatMock.mockRejectedValueOnce(new Error('engine offline'));
    await user.type(input, 'Again{Enter}');
    expect(await screen.findByText('engine offline')).toBeInTheDocument();
  });

  it('stops an in-flight answer and cancels on the bridge', async () => {
    const user = userEvent.setup();
    let finish: (() => void) | undefined;
    streamChatMock.mockImplementation(
      () =>
        new Promise<void>((resolve) => {
          finish = resolve;
        }),
    );
    render(<QuickAsk open onClose={vi.fn()} onOpenChat={vi.fn()} />);

    await user.type(screen.getByPlaceholderText('Ask anything…'), 'Long answer{Enter}');
    const stopButton = await screen.findByRole('button', { name: 'Stop quick ask' });
    await user.click(stopButton);

    await waitFor(() => expect(cancelChatMock).toHaveBeenCalledTimes(1));
    expect(await screen.findByRole('button', { name: 'Send quick question' })).toBeInTheDocument();
    finish?.();
  });
});
