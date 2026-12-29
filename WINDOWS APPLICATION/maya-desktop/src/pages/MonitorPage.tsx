import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  BatteryCharging,
  Cpu,
  Gauge,
  HardDrive,
  MemoryStick,
  Network,
  Pause,
  Play,
  RefreshCw,
  Thermometer,
  Zap,
} from 'lucide-react';
import { errorMessage, getMonitor } from '@/lib/bridge';
import { ErrorBanner, PageHeader, ProgressRing, Sparkline, Spinner } from '@/components/ui';
import type { MonitorSnapshot } from '@/types';

interface History {
  cpu: number[];
  ram: number[];
  gpu: number[];
  down: number[];
  up: number[];
}

const EMPTY_HISTORY: History = { cpu: [], ram: [], gpu: [], down: [], up: [] };
const HISTORY_LIMIT = 48;

function formatUptime(seconds: number): string {
  if (!seconds || seconds < 0) return '—';
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (days > 0) return `${days}d ${hours}h ${minutes}m`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

function fmtRate(value: number | null | undefined): string {
  if (value == null) return '—';
  if (value >= 100) return `${value.toFixed(0)} Mbps`;
  if (value >= 1) return `${value.toFixed(1)} Mbps`;
  return `${(value * 1000).toFixed(0)} Kbps`;
}

function fmtGb(value: number | null | undefined): string {
  return value == null ? '—' : `${value.toFixed(1)} GB`;
}

export function MonitorPage() {
  const [snapshot, setSnapshot] = useState<MonitorSnapshot | null>(null);
  const [history, setHistory] = useState<History>(EMPTY_HISTORY);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [paused, setPaused] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const timerRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const aliveRef = useRef(true);
  const pausedRef = useRef(false);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  const fetchOnce = useCallback(async (manual = false) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    if (manual) setRefreshing(true);
    try {
      const snap = await getMonitor(controller.signal);
      if (!aliveRef.current || controller.signal.aborted) return;
      setSnapshot(snap);
      setError('');
      setHistory((current) => {
        const next: History = {
          cpu: [...current.cpu, snap.cpu.percent ?? 0].slice(-HISTORY_LIMIT),
          ram: [...current.ram, snap.ram.percent ?? 0].slice(-HISTORY_LIMIT),
          gpu: [...current.gpu, snap.gpu.percent ?? 0].slice(-HISTORY_LIMIT),
          down: [...current.down, snap.network.down_mbps ?? 0].slice(-HISTORY_LIMIT),
          up: [...current.up, snap.network.up_mbps ?? 0].slice(-HISTORY_LIMIT),
        };
        return next;
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (aliveRef.current) setError(errorMessage(err));
    } finally {
      if (aliveRef.current) {
        setLoading(false);
        setRefreshing(false);
      }
    }
  }, []);

  useEffect(() => {
    aliveRef.current = true;
    let cancelled = false;

    const loop = async () => {
      if (cancelled) return;
      if (!pausedRef.current) {
        await fetchOnce();
      }
      if (!cancelled) {
        timerRef.current = window.setTimeout(loop, 2000);
      }
    };

    void loop();

    return () => {
      cancelled = true;
      aliveRef.current = false;
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
      abortRef.current?.abort();
    };
  }, [fetchOnce]);

  if (loading && !snapshot) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Reading live telemetry…
        </div>
      </div>
    );
  }

  if (!snapshot) {
    return <ErrorBanner message={error || 'Telemetry is unavailable.'} onRetry={() => void fetchOnce(true)} />;
  }

  const cpu = snapshot.cpu;
  const ram = snapshot.ram;
  const gpu = snapshot.gpu;
  const net = snapshot.network;
  const battery = snapshot.battery;
  const processes = snapshot.top_processes ?? [];
  const maxProcMem = Math.max(1, ...processes.map((item) => item.memory_percent));

  return (
    <div className="page-enter">
      <PageHeader
        title="System Monitoring"
        subtitle={`Live telemetry · updated ${new Date(snapshot.ts * 1000).toLocaleTimeString()}`}
        actions={
          <>
            {error ? <span className="pill pill-amber">Reconnecting…</span> : null}
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setPaused((value) => !value)}
              title={paused ? 'Resume live polling' : 'Pause live polling'}
            >
              {paused ? <Play size={13} /> : <Pause size={13} />}
              {paused ? 'Resume' : 'Pause'}
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void fetchOnce(true)}
              disabled={refreshing}
            >
              {refreshing ? <Spinner size={13} /> : <RefreshCw size={13} />} Refresh
            </button>
          </>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={() => void fetchOnce(true)} />
        </div>
      ) : null}

      {/* Metric cards */}
      <div className="mb-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="glass card-hover p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--cyan-soft)', color: 'var(--cyan)' }}>
                <Cpu size={15} />
              </span>
              <div>
                <div className="text-[12.5px] font-semibold">CPU</div>
                <div className="text-[10.5px] text-[var(--muted)]">
                  {cpu.cores} cores{cpu.freq_mhz ? ` · ${(cpu.freq_mhz / 1000).toFixed(2)} GHz` : ''}
                </div>
              </div>
            </div>
            <Activity size={14} className="text-[var(--faint)]" />
          </div>
          <div className="mt-3 flex items-center justify-between gap-3">
            <ProgressRing value={cpu.percent} color="cyan" size={84} />
            <Sparkline data={history.cpu} color="var(--cyan)" max={100} width={140} height={48} />
          </div>
        </div>

        <div className="glass card-hover p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--violet-soft)', color: 'var(--violet)' }}>
                <MemoryStick size={15} />
              </span>
              <div>
                <div className="text-[12.5px] font-semibold">Memory</div>
                <div className="text-[10.5px] text-[var(--muted)]">
                  {fmtGb(ram.used_gb)} / {fmtGb(ram.total_gb)}
                </div>
              </div>
            </div>
            <Gauge size={14} className="text-[var(--faint)]" />
          </div>
          <div className="mt-3 flex items-center justify-between gap-3">
            <ProgressRing value={ram.percent} color="violet" size={84} />
            <Sparkline data={history.ram} color="var(--violet)" max={100} width={140} height={48} />
          </div>
        </div>

        <div className="glass card-hover p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--green-soft)', color: 'var(--green)' }}>
                <Zap size={15} />
              </span>
              <div className="min-w-0">
                <div className="text-[12.5px] font-semibold">GPU</div>
                <div className="max-w-[120px] truncate text-[10.5px] text-[var(--muted)]" title={gpu.name}>
                  {gpu.name}
                </div>
              </div>
            </div>
          </div>
          <div className="mt-3 flex items-center justify-between gap-3">
            <ProgressRing value={gpu.percent} color="green" size={84} />
            <Sparkline data={history.gpu} color="var(--green)" max={100} width={140} height={48} />
          </div>
        </div>

        <div className="glass card-hover p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--pink-soft, var(--cyan-soft))', color: 'var(--pink)' }}>
                <Network size={15} />
              </span>
              <div className="min-w-0">
                <div className="text-[12.5px] font-semibold">Network</div>
                <div className="max-w-[120px] truncate text-[10.5px] text-[var(--muted)]" title={net.adapter ?? undefined}>
                  {net.adapter ?? 'No adapter'}
                  {net.link_mbps ? ` · ${net.link_mbps} Mbps link` : ''}
                </div>
              </div>
            </div>
          </div>
          <div className="mt-3 flex items-center justify-between gap-3">
            <div className="space-y-1.5 text-[12px]">
              <div>
                <span className="text-[var(--faint)]">↓ Down </span>
                <span className="font-semibold tabular-nums">{fmtRate(net.down_mbps)}</span>
              </div>
              <div>
                <span className="text-[var(--faint)]">↑ Up </span>
                <span className="font-semibold tabular-nums">{fmtRate(net.up_mbps)}</span>
              </div>
            </div>
            <Sparkline
              data={history.down}
              color="var(--pink)"
              max={Math.max(10, ...history.down, ...history.up)}
              width={140}
              height={48}
            />
          </div>
        </div>
      </div>

      {/* Storage + system vitals */}
      <div className="grid-2 mb-4">
        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <HardDrive size={16} className="text-[var(--amber)]" />
            <h3 className="text-[13.5px] font-semibold">Storage</h3>
          </div>
          {snapshot.disks.length === 0 ? (
            <div className="hint">No disks reported.</div>
          ) : (
            <div className="flex flex-col gap-4">
              {snapshot.disks.map((disk) => (
                <div key={disk.mount}>
                  <div className="mb-1.5 flex items-baseline justify-between gap-3">
                    <span className="mono text-[12.5px] font-semibold">{disk.mount}</span>
                    <span className="text-[11.5px] text-[var(--muted)]">
                      {disk.used_gb.toFixed(1)} / {disk.total_gb.toFixed(1)} GB · {disk.percent.toFixed(0)}%
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-[var(--surface-2)]">
                    <div
                      className="h-full rounded-full transition-all duration-500"
                      style={{
                        width: `${Math.min(100, disk.percent)}%`,
                        background: 'linear-gradient(90deg, var(--amber), var(--pink))',
                        boxShadow: '0 0 12px rgba(251, 191, 36, 0.35)',
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <Gauge size={16} className="text-[var(--cyan)]" />
            <h3 className="text-[13.5px] font-semibold">System vitals</h3>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="glass-soft flex items-center gap-3 p-3">
              <Thermometer size={17} className="text-[var(--red)]" />
              <div>
                <div className="text-[10.5px] text-[var(--muted)]">CPU temperature</div>
                <div className="text-[15px] font-semibold tabular-nums">
                  {snapshot.temps.cpu_c == null ? '—' : `${snapshot.temps.cpu_c.toFixed(1)} °C`}
                </div>
              </div>
            </div>
            <div className="glass-soft flex items-center gap-3 p-3">
              <BatteryCharging size={17} className="text-[var(--green)]" />
              <div>
                <div className="text-[10.5px] text-[var(--muted)]">
                  Battery {battery.plugged ? '· plugged in' : ''}
                </div>
                <div className="text-[15px] font-semibold tabular-nums">
                  {battery.percent == null ? '—' : `${battery.percent.toFixed(0)}%`}
                </div>
              </div>
            </div>
            <div className="glass-soft flex items-center gap-3 p-3">
              <Activity size={17} className="text-[var(--blue)]" />
              <div>
                <div className="text-[10.5px] text-[var(--muted)]">Uptime</div>
                <div className="text-[15px] font-semibold">{formatUptime(snapshot.uptime_s)}</div>
              </div>
            </div>
            <div className="glass-soft flex items-center gap-3 p-3">
              <Zap size={17} className="text-[var(--violet)]" />
              <div className="min-w-0">
                <div className="truncate text-[10.5px] text-[var(--muted)]" title={snapshot.npu.name}>
                  NPU {snapshot.npu.tops ? `· ${snapshot.npu.tops} TOPS` : ''}
                </div>
                <div className="truncate text-[12.5px] font-semibold">{snapshot.npu.name}</div>
              </div>
            </div>
          </div>
          {snapshot.phone_devices && snapshot.phone_devices.length > 0 ? (
            <div className="mt-3 rounded-xl border border-[var(--border-soft)] px-3 py-2 text-[11.5px] text-[var(--muted)]">
              Paired phone: {snapshot.phone_devices.map((device) => device.name ?? 'Phone').join(', ')}
            </div>
          ) : null}
        </div>
      </div>

      {/* Top processes */}
      <div className="glass p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Cpu size={16} className="text-[var(--cyan)]" />
            <h3 className="text-[13.5px] font-semibold">Top processes by memory</h3>
          </div>
          <span className="pill">Top {processes.length || 5}</span>
        </div>
        {processes.length === 0 ? (
          <div className="hint">Process list is not available on this system.</div>
        ) : (
          <div className="overflow-hidden">
            <div className="grid grid-cols-[28px_minmax(0,1fr)_80px_90px_140px] gap-3 border-b border-[var(--border-soft)] pb-2 text-[10.5px] font-semibold uppercase tracking-wide text-[var(--faint)]">
              <span>#</span>
              <span>Process</span>
              <span className="text-right">PID</span>
              <span className="text-right">Memory</span>
              <span className="hidden sm:block">Share</span>
            </div>
            {processes.map((proc, index) => (
              <div
                key={`${proc.pid}-${proc.name}`}
                className="grid grid-cols-[28px_minmax(0,1fr)_80px_90px_140px] items-center gap-3 border-b border-[var(--border-soft)] py-2.5 text-[12.5px] last:border-b-0"
              >
                <span className="text-[var(--faint)]">{index + 1}</span>
                <span className="truncate font-medium" title={proc.name}>
                  {proc.name}
                </span>
                <span className="mono text-right text-[11.5px] text-[var(--muted)]">{proc.pid}</span>
                <span className="text-right tabular-nums">{proc.memory_percent.toFixed(1)}%</span>
                <div className="hidden h-1.5 overflow-hidden rounded-full bg-[var(--surface-2)] sm:block">
                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${Math.max(3, (proc.memory_percent / maxProcMem) * 100)}%`,
                      background: 'linear-gradient(90deg, var(--blue), var(--cyan))',
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
