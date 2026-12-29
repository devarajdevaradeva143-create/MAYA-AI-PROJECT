import type { ReactNode } from 'react';
import { AlertCircle, Loader2, RefreshCw } from 'lucide-react';

export function Spinner({ size = 16, className = '' }: { size?: number; className?: string }) {
  return <Loader2 size={size} className={`spin ${className}`} aria-hidden="true" />;
}

export function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      className="toggle disabled:opacity-40"
      onClick={() => onChange(!checked)}
    />
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      className="flex items-center gap-3 rounded-2xl px-4 py-3 text-[13px]"
      style={{
        background: 'var(--red-soft)',
        border: '1px solid rgba(248, 113, 113, 0.3)',
        color: 'var(--text)',
      }}
    >
      <AlertCircle size={17} style={{ color: 'var(--red)', flex: 'none' }} />
      <span className="min-w-0 flex-1 break-words">{message}</span>
      {onRetry ? (
        <button type="button" className="btn btn-sm" onClick={onRetry}>
          <RefreshCw size={12} /> Retry
        </button>
      ) : null}
    </div>
  );
}

export function LoadingCard({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="glass flex items-center gap-3 p-5 text-[13px] text-[var(--muted)]">
      <Spinner /> {label}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-[20px] font-semibold tracking-tight">{title}</h2>
        {subtitle ? <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

const RING_COLORS: Record<string, string> = {
  cyan: 'var(--cyan)',
  blue: 'var(--blue)',
  violet: 'var(--violet)',
  green: 'var(--green)',
  amber: 'var(--amber)',
  pink: 'var(--pink)',
  red: 'var(--red)',
};

export function ProgressRing({
  value,
  size = 92,
  stroke = 8,
  color = 'cyan',
  label,
  sublabel,
}: {
  value: number | null | undefined;
  size?: number;
  stroke?: number;
  color?: keyof typeof RING_COLORS;
  label?: string;
  sublabel?: string;
}) {
  const pct = value == null || Number.isNaN(value) ? 0 : Math.max(0, Math.min(100, value));
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const dash = (pct / 100) * circumference;
  const strokeColor = RING_COLORS[color] ?? 'var(--cyan)';
  return (
    <div className="relative inline-grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--border-soft)"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${dash} ${circumference - dash}`}
          style={{ transition: 'stroke-dasharray 0.4s ease', filter: `drop-shadow(0 0 6px ${strokeColor})` }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center leading-tight">
        <div>
          <div className="text-[18px] font-semibold tabular-nums">
            {value == null ? '—' : label ?? `${Math.round(pct)}%`}
          </div>
          {sublabel ? <div className="text-[10px] text-[var(--muted)]">{sublabel}</div> : null}
        </div>
      </div>
    </div>
  );
}

export function Sparkline({
  data,
  color = 'var(--cyan)',
  width = 180,
  height = 46,
  max,
}: {
  data: number[];
  color?: string;
  width?: number;
  height?: number;
  max?: number | null;
}) {
  if (data.length < 2) {
    return (
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
        <line
          x1="0"
          y1={height - 2}
          x2={width}
          y2={height - 2}
          stroke="var(--border-soft)"
          strokeWidth="1"
        />
      </svg>
    );
  }
  const top = Math.max(max ?? 0, ...data, 1);
  const stepX = width / (data.length - 1);
  const points = data.map((value, index) => {
    const x = index * stepX;
    const y = height - 3 - (Math.max(0, Math.min(top, value)) / top) * (height - 8);
    return [x, y] as const;
  });
  const line = points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const area = `0,${height} ${line} ${width},${height}`;
  const id = `spark-${color.replace(/[^a-z0-9]/gi, '')}-${Math.round(top)}`;
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.32" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={area} fill={`url(#${id})`} />
      <polyline
        points={line}
        fill="none"
        stroke={color}
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function InfoRow({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-[var(--border-soft)] py-2 last:border-b-0">
      <span className="shrink-0 text-[12px] text-[var(--muted)]">{label}</span>
      <span className="min-w-0 break-words text-right text-[12.5px]">{children}</span>
    </div>
  );
}
