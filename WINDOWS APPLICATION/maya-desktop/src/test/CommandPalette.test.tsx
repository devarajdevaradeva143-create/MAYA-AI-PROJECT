import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Sparkles, Square } from 'lucide-react';
import { CommandPalette, type PaletteAction } from '@/components/CommandPalette';

function makeActions(overrides: Partial<PaletteAction>[] = []): PaletteAction[] {
  const base: PaletteAction[] = [
    { id: 'chat', label: 'Go to Chat', hint: 'Page', icon: Sparkles, keywords: 'talk assistant', run: vi.fn() },
    { id: 'voice', label: 'Go to Voice', hint: 'Page', icon: Square, keywords: 'speech mic', run: vi.fn() },
    { id: 'theme', label: 'Switch theme', hint: 'Appearance', icon: Sparkles, run: vi.fn() },
  ];
  overrides.forEach((patch, index) => {
    if (base[index]) base[index] = { ...base[index], ...patch };
  });
  return base;
}

describe('CommandPalette', () => {
  it('renders nothing when closed', () => {
    const { container } = render(
      <CommandPalette open={false} onClose={vi.fn()} actions={makeActions()} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('filters actions by label, hint and keywords', async () => {
    const user = userEvent.setup();
    render(<CommandPalette open onClose={vi.fn()} actions={makeActions()} />);
    const input = screen.getByLabelText('Search commands');
    await waitFor(() => expect(input).toHaveFocus());

    expect(screen.getByText('Go to Chat')).toBeInTheDocument();
    expect(screen.getByText('Go to Voice')).toBeInTheDocument();

    await user.type(input, 'mic');
    expect(screen.getByText('Go to Voice')).toBeInTheDocument();
    expect(screen.queryByText('Go to Chat')).not.toBeInTheDocument();

    await user.clear(input);
    await user.type(input, 'zzz');
    expect(screen.getByText(/No commands match/)).toBeInTheDocument();
  });

  it('runs the active action with Enter and closes', async () => {
    const user = userEvent.setup();
    const actions = makeActions();
    const onClose = vi.fn();
    render(<CommandPalette open onClose={onClose} actions={actions} />);
    await waitFor(() => expect(screen.getByLabelText('Search commands')).toHaveFocus());

    await user.keyboard('{ArrowDown}{Enter}');
    await waitFor(() => expect(actions[1].run).toHaveBeenCalledTimes(1));
    expect(actions[0].run).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  it('runs a clicked action and closes on Escape', async () => {
    const user = userEvent.setup();
    const actions = makeActions();
    const onClose = vi.fn();
    render(<CommandPalette open onClose={onClose} actions={actions} />);

    await user.click(screen.getByRole('button', { name: /Switch theme/ }));
    await waitFor(() => expect(actions[2].run).toHaveBeenCalledTimes(1));

    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalled();
  });
});
