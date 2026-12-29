import { useEffect, useState } from 'react';
import { Command, Moon, Search, Sun } from 'lucide-react';
import { NAV_ITEMS } from '@/components/Sidebar';
import type { EffectiveTheme } from '@/lib/theme';
import type { NativeStatus, PageKey } from '@/types';

function useClock(): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);
  return now;
}

export function Header({
  page,
  native,
  effectiveTheme,
  onToggleTheme,
  onOpenPalette,
}: {
  page: PageKey;
  native: NativeStatus | null;
  effectiveTheme: EffectiveTheme;
  onToggleTheme: () => void;
  onOpenPalette: () => void;
}) {
  const now = useClock();
  const meta = NAV_ITEMS.find((item) => item.key === page)!;
  const activeCores = [native?.python, native?.rust, native?.cpp].filter((part) => part?.active).length;
  const totalCores = 3;

  const time = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const date = now.toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short' });

  return (
    <header className="relative z-10 flex h-[64px] shrink-0 items-center justify-between gap-4 border-b border-[var(--border-soft)] px-6">
      <div className="min-w-0">
        <h1 className="truncate text-[16px] font-semibold tracking-tight">{meta.label}</h1>
        <p className="truncate text-[11.5px] text-[var(--muted)]">{meta.description}</p>
      </div>

      <div className="flex items-center gap-2.5">
        <span
          className={`pill ${native ? (activeCores === totalCores ? 'pill-green' : 'pill-amber') : ''}`}
          title={native ? native.python?.detail || 'Hybrid native core status' : 'Checking native cores'}
        >
          <span className={`status-dot ${native ? (activeCores === totalCores ? '' : 'warn') : 'off'}`} />
          {native ? `${activeCores}/${totalCores} native cores` : 'Checking cores'}
        </span>

        <div className="glass-inset hidden items-center gap-2 px-3 py-1.5 sm:flex">
          <span className="mono text-[12px] tabular-nums text-[var(--text-soft)]">{time}</span>
          <span className="h-3.5 w-px bg-[var(--border-soft)]" />
          <span className="text-[11.5px] text-[var(--muted)]">{date}</span>
        </div>

        <button
          type="button"
          className="btn btn-ghost btn-sm hidden md:inline-flex"
          onClick={onOpenPalette}
          title="Open command palette (Ctrl+K)"
        >
          <Search size={14} />
          <span className="text-[12px]">Commands</span>
          <span className="kbd ml-1 inline-flex items-center gap-0.5">
            <Command size={9} />K
          </span>
        </button>

        <button
          type="button"
          className="btn btn-icon btn-ghost"
          onClick={onToggleTheme}
          title={effectiveTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          aria-label="Toggle theme"
        >
          {effectiveTheme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
        </button>
      </div>
    </header>
  );
}
