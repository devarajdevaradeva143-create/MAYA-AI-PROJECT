import { useEffect, useMemo, useRef, useState } from 'react';
import { CornerDownLeft, Search, type LucideIcon } from 'lucide-react';

export interface PaletteAction {
  id: string;
  label: string;
  hint?: string;
  icon: LucideIcon;
  keywords?: string;
  run: () => void | Promise<void>;
}

export function CommandPalette({
  open,
  onClose,
  actions,
}: {
  open: boolean;
  onClose: () => void;
  actions: PaletteAction[];
}) {
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setActive(0);
      window.setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [open]);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return actions;
    return actions.filter((action) =>
      `${action.label} ${action.keywords ?? ''} ${action.hint ?? ''}`.toLowerCase().includes(term),
    );
  }, [actions, query]);

  useEffect(() => {
    setActive((current) => Math.min(current, Math.max(0, filtered.length - 1)));
  }, [filtered.length]);

  if (!open) return null;

  const runAction = (action: PaletteAction | undefined) => {
    if (!action) return;
    onClose();
    window.setTimeout(() => {
      void Promise.resolve(action.run());
    }, 10);
  };

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActive((current) => (filtered.length ? (current + 1) % filtered.length : 0));
      return;
    }
    if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive((current) =>
        filtered.length ? (current - 1 + filtered.length) % filtered.length : 0,
      );
      return;
    }
    if (event.key === 'Enter') {
      event.preventDefault();
      runAction(filtered[active]);
    }
  };

  return (
    <div
      className="overlay-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      onKeyDown={handleKeyDown}
    >
      <div
        className="glass w-full max-w-[620px] overflow-hidden p-0"
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
      >
        <div className="flex items-center gap-3 border-b border-[var(--border-soft)] px-4 py-3.5">
          <Search size={17} className="text-[var(--cyan)]" />
          <input
            ref={inputRef}
            className="flex-1 bg-transparent text-[14px] outline-none placeholder:text-[var(--faint)]"
            placeholder="Type a command or page name…"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActive(0);
            }}
            aria-label="Search commands"
          />
          <span className="kbd">esc</span>
        </div>

        <div className="label px-4 pt-3 pb-1.5">Commands</div>
        <div className="max-h-[380px] overflow-y-auto px-2 pb-2">
          {filtered.length === 0 ? (
            <div className="px-3 py-6 text-center text-[13px] text-[var(--muted)]">
              No commands match “{query}”.
            </div>
          ) : (
            filtered.map((action, index) => {
              const Icon = action.icon;
              return (
                <button
                  key={action.id}
                  type="button"
                  className="palette-item"
                  data-active={index === active}
                  onMouseEnter={() => setActive(index)}
                  onClick={() => runAction(action)}
                >
                  <span className="grid h-7 w-7 place-items-center rounded-lg bg-[var(--surface-2)] text-[var(--cyan)]">
                    <Icon size={15} />
                  </span>
                  <span className="flex-1 truncate">{action.label}</span>
                  {action.hint ? (
                    <span className="text-[11px] text-[var(--faint)]">{action.hint}</span>
                  ) : null}
                  {index === active ? (
                    <CornerDownLeft size={13} className="text-[var(--cyan)]" />
                  ) : null}
                </button>
              );
            })
          )}
        </div>

        <div className="flex items-center gap-4 border-t border-[var(--border-soft)] px-4 py-2.5 text-[11px] text-[var(--faint)]">
          <span className="flex items-center gap-1.5">
            <span className="kbd">↑</span>
            <span className="kbd">↓</span> navigate
          </span>
          <span className="flex items-center gap-1.5">
            <span className="kbd">↵</span> run
          </span>
          <span className="ml-auto">Maya command palette</span>
        </div>
      </div>
    </div>
  );
}
