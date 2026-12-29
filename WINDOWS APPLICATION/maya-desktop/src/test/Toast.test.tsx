import { describe, expect, it, vi } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ToastProvider, useToast } from '@/components/Toast';

function Trigger() {
  const toast = useToast();
  return (
    <div>
      <button type="button" onClick={() => toast.success('Saved', 'All good')}>
        success
      </button>
      <button type="button" onClick={() => toast.error('Failed', 'Boom')}>
        error
      </button>
      <button type="button" onClick={() => toast.info('Heads up')}>
        info
      </button>
    </div>
  );
}

describe('ToastProvider', () => {
  it('shows success, error and info toasts and dismisses them', async () => {
    const user = userEvent.setup();
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    );

    await user.click(screen.getByRole('button', { name: 'success' }));
    expect(await screen.findByText('Saved')).toBeInTheDocument();
    expect(screen.getByText('All good')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'error' }));
    await user.click(screen.getByRole('button', { name: 'info' }));
    expect(screen.getAllByRole('status')).toHaveLength(3);

    await user.click(screen.getAllByLabelText('Dismiss notification')[0]);
    expect(screen.queryByText('Saved')).not.toBeInTheDocument();
  });

  it('auto-dismisses toasts after their timeout', () => {
    vi.useFakeTimers();
    try {
      render(
        <ToastProvider>
          <Trigger />
        </ToastProvider>,
      );
      act(() => {
        screen.getByRole('button', { name: 'success' }).click();
      });
      expect(screen.getByText('Saved')).toBeInTheDocument();
      act(() => {
        vi.advanceTimersByTime(4300);
      });
      expect(screen.queryByText('Saved')).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});
