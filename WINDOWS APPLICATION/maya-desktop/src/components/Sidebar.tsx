import {
  Activity,
  GraduationCap,
  MessageSquareText,
  Mic,
  Settings,
  ShieldCheck,
  Smartphone,
  type LucideIcon,
} from 'lucide-react';
import type { NativeStatus, PageKey } from '@/types';

export interface NavMeta {
  key: PageKey;
  label: string;
  description: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavMeta[] = [
  {
    key: 'chat',
    label: 'Chat',
    description: 'Talk with Maya — local AI assistant',
    icon: MessageSquareText,
  },
  {
    key: 'voice',
    label: 'Voice',
    description: 'Speech recognition and natural text-to-speech',
    icon: Mic,
  },
  {
    key: 'monitor',
    label: 'Monitoring',
    description: 'Live CPU, memory, GPU, disk and network telemetry',
    icon: Activity,
  },
  {
    key: 'phone_remote',
    label: 'Phone Remote',
    description: 'Pair your phone over the local network',
    icon: Smartphone,
  },
  {
    key: 'teacher',
    label: 'English Teacher',
    description: 'Daily word, grammar, pronunciation and idioms',
    icon: GraduationCap,
  },
  {
    key: 'security',
    label: 'Security',
    description: 'PIN lock, session state and unauthorized alerts',
    icon: ShieldCheck,
  },
  {
    key: 'settings',
    label: 'Settings',
    description: 'Preferences and app controls',
    icon: Settings,
  },
];

const APP_VERSION = '2.0.0';

function CoreDot({ active, label }: { active: boolean; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5" title={`${label}: ${active ? 'active' : 'unavailable'}`}>
      <span className={`status-dot ${active ? '' : 'off'}`} style={{ width: 6, height: 6 }} />
      <span className="text-[10.5px] text-[#9fc6ea]">{label}</span>
    </span>
  );
}

export function Sidebar({
  page,
  onNavigate,
  native,
}: {
  page: PageKey;
  onNavigate: (page: PageKey) => void;
  native: NativeStatus | null;
}) {
  const rust = Boolean(native?.rust?.active);
  const cpp = Boolean(native?.cpp?.active);
  const python = native ? Boolean(native.python?.available) : true;

  return (
    <aside className="sidebar relative z-10 flex h-full w-[232px] shrink-0 flex-col px-4 pb-4 pt-5">
      <div className="flex items-center gap-3 px-1">
        <div className="orb h-10 w-10 shrink-0">
          <span className="text-[17px] font-bold tracking-tight text-white">M</span>
        </div>
        <div className="leading-tight">
          <div className="text-[19px] font-bold tracking-[0.04em]">
            <span className="text-white">MAYA</span> <span style={{ color: '#00e5ff' }}>AI</span>
          </div>
          <div className="mt-0.5 text-[10.5px] text-[#7fa9cf]">Your Intelligent Assistant</div>
        </div>
      </div>

      <div className="label mt-7 px-2" style={{ color: '#5f86ab' }}>
        Workspace
      </div>

      <nav className="mt-2 flex flex-1 flex-col gap-1 overflow-y-auto pr-0.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = page === item.key;
          return (
            <button
              key={item.key}
              type="button"
              className={`nav-item ${active ? 'active' : ''}`}
              aria-current={active ? 'page' : undefined}
              onClick={() => onNavigate(item.key)}
            >
              <span className="nav-icon">
                <Icon size={16} />
              </span>
              <span className="flex-1 truncate">{item.label}</span>
              {active ? (
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ background: '#00e5ff', boxShadow: '0 0 8px #00e5ff' }}
                />
              ) : null}
            </button>
          );
        })}
      </nav>

      <div
        className="mt-3 rounded-2xl p-3"
        style={{
          background: 'rgba(0, 229, 255, 0.06)',
          border: '1px solid rgba(0, 229, 255, 0.16)',
        }}
      >
        <div className="flex items-center justify-between">
          <span className="text-[10.5px] font-semibold uppercase tracking-[0.1em] text-[#9fc6ea]">
            Hybrid core
          </span>
          <span
            className={`status-dot ${native ? (rust && cpp ? '' : 'warn') : 'off'}`}
            style={{ width: 6, height: 6 }}
          />
        </div>
        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <CoreDot active={python} label="Python" />
          <CoreDot active={rust} label="Rust" />
          <CoreDot active={cpp} label="C++" />
        </div>
        <div className="mt-2 text-[10px] leading-snug text-[#6f94b8]">
          {native ? (native.disabled ? 'Native cores disabled' : 'Native acceleration ready') : 'Checking engines…'}
        </div>
      </div>

      <div className="mt-3 px-1 text-[10.5px] text-[#5f86ab]">
        v{APP_VERSION} · Tauri desktop preview
      </div>
    </aside>
  );
}
