import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  BatteryCharging,
  Check,
  Copy,
  KeyRound,
  QrCode,
  RefreshCw,
  Server,
  ShieldCheck,
  Smartphone,
  Wifi,
} from 'lucide-react';
import {
  copyText,
  errorMessage,
  getPhonePin,
  getPhoneQr,
  getPhoneStatus,
  startPhone,
  stopPhone,
} from '@/lib/bridge';
import { useToast } from '@/components/Toast';
import { ErrorBanner, PageHeader, Spinner } from '@/components/ui';
import type { PhoneDevice, PhonePin, PhoneQr, PhoneStatus } from '@/types';

function fmtLastSeen(value: number | string | null): string {
  if (value == null || value === '') return 'Never seen';
  let ms: number;
  if (typeof value === 'number') ms = value < 1e12 ? value * 1000 : value;
  else {
    const parsed = Date.parse(value);
    ms = Number.isNaN(parsed) ? NaN : parsed;
  }
  if (Number.isNaN(ms)) return String(value);
  const diff = Math.max(0, Date.now() - ms);
  if (diff < 60_000) return 'Just now';
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} min ago`;
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} h ago`;
  return new Date(ms).toLocaleDateString();
}

function DeviceCard({ device }: { device: PhoneDevice }) {
  return (
    <div className="glass-soft flex items-center gap-3 px-3.5 py-3">
      <span
        className="grid h-9 w-9 shrink-0 place-items-center rounded-xl"
        style={{ background: 'var(--blue-soft)', color: 'var(--blue)' }}
      >
        <Smartphone size={16} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate text-[13px] font-semibold">{device.name || 'Phone'}</div>
        <div className="truncate text-[11px] text-[var(--muted)]">
          {device.device_id ? `${device.device_id.slice(0, 14)}…` : 'Paired device'} ·{' '}
          {fmtLastSeen(device.last_seen)}
        </div>
      </div>
      {device.battery_percent != null ? (
        <span className="pill pill-green">
          <BatteryCharging size={11} /> {Math.round(device.battery_percent)}%
        </span>
      ) : (
        <span className="pill">Paired</span>
      )}
    </div>
  );
}

export function PhonePage() {
  const toast = useToast();
  const [status, setStatus] = useState<PhoneStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState<'start' | 'stop' | 'refresh' | null>(null);

  const [pin, setPin] = useState<PhonePin | null>(null);
  const [pinExpiresAt, setPinExpiresAt] = useState(0);
  const [pinBusy, setPinBusy] = useState(false);

  const [qr, setQr] = useState<PhoneQr | null>(null);
  const [qrExpiresAt, setQrExpiresAt] = useState(0);
  const [qrBusy, setQrBusy] = useState(false);

  const [now, setNow] = useState(() => Date.now());
  const aliveRef = useRef(true);
  const inFlightRef = useRef(false);

  const load = useCallback(async (silent = false) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    if (!silent) setLoading(true);
    try {
      const data = await getPhoneStatus();
      if (!aliveRef.current) return;
      setStatus(data);
      setError('');
    } catch (err) {
      if (aliveRef.current) setError(errorMessage(err));
    } finally {
      inFlightRef.current = false;
      if (aliveRef.current && !silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    aliveRef.current = true;
    void load();
    const poll = window.setInterval(() => {
      void load(true);
    }, 5000);
    const clock = window.setInterval(() => setNow(Date.now()), 1000);
    return () => {
      aliveRef.current = false;
      window.clearInterval(poll);
      window.clearInterval(clock);
    };
  }, [load]);

  // Expire local pairing artifacts at the same point the server does.
  useEffect(() => {
    if (pin && pinExpiresAt && now >= pinExpiresAt) {
      setPin(null);
      setPinExpiresAt(0);
    }
    if (qr && qrExpiresAt && now >= qrExpiresAt) {
      setQr(null);
      setQrExpiresAt(0);
    }
  }, [now, pin, pinExpiresAt, qr, qrExpiresAt]);

  const running = Boolean(status?.running);
  const pinRemaining = pin ? Math.max(0, Math.ceil((pinExpiresAt - now) / 1000)) : 0;
  const qrRemaining = qr ? Math.max(0, Math.ceil((qrExpiresAt - now) / 1000)) : 0;

  const handleStart = async () => {
    if (busy) return;
    setBusy('start');
    setError('');
    try {
      const data = await startPhone();
      setStatus(data);
      toast.success('Phone server started', data.url ? `Listening on ${data.url}` : undefined);
    } catch (err) {
      const message = errorMessage(err);
      setError(message);
      toast.error('Could not start phone server', message);
    } finally {
      setBusy(null);
    }
  };

  const handleStop = async () => {
    if (busy) return;
    setBusy('stop');
    setPin(null);
    setQr(null);
    try {
      const data = await stopPhone();
      setStatus(data);
      toast.info('Phone server stopped');
    } catch (err) {
      toast.error('Could not stop phone server', errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const handlePin = async () => {
    if (pinBusy) return;
    setPinBusy(true);
    try {
      const data = await getPhonePin();
      setPin(data);
      setPinExpiresAt(Date.now() + Math.max(1, data.expires_in) * 1000);
    } catch (err) {
      toast.error('Could not create a pairing PIN', errorMessage(err));
    } finally {
      setPinBusy(false);
    }
  };

  const handleQr = async () => {
    if (qrBusy) return;
    setQrBusy(true);
    try {
      const data = await getPhoneQr();
      setQr(data);
      setQrExpiresAt(Date.now() + Math.max(1, data.expires_in) * 1000);
    } catch (err) {
      toast.error('Could not create a QR code', errorMessage(err));
    } finally {
      setQrBusy(false);
    }
  };

  const copy = async (text: string, label: string) => {
    const ok = await copyText(text);
    if (ok) toast.success(`${label} copied`);
    else toast.error('Copy failed');
  };

  const formattedPin = useMemo(
    () => (pin ? pin.pin.split('').join(' ') : ''),
    [pin],
  );

  if (loading && !status) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Checking phone server…
        </div>
      </div>
    );
  }

  return (
    <div className="page-enter">
      <PageHeader
        title="Phone Remote"
        subtitle="Pair the Maya phone app on your local network to control this laptop."
        actions={
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void load()}
            disabled={busy !== null}
          >
            {busy === 'refresh' ? <Spinner size={13} /> : <RefreshCw size={13} />} Refresh
          </button>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      <div className="grid-2 mb-4">
        {/* Server control */}
        <div className="glass p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <span
                className="grid h-11 w-11 place-items-center rounded-2xl"
                style={{
                  background: running ? 'var(--green-soft)' : 'var(--surface-2)',
                  color: running ? 'var(--green)' : 'var(--muted)',
                }}
              >
                <Server size={20} />
              </span>
              <div>
                <div className="text-[15px] font-semibold">LAN Phone Server</div>
                <div className="mt-0.5 flex items-center gap-2 text-[11.5px] text-[var(--muted)]">
                  <span className={`status-dot ${running ? '' : 'off'}`} />
                  {running ? 'Running · accepting pairings' : 'Stopped'}
                </div>
              </div>
            </div>
            {running ? (
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => void handleStop()}
                disabled={busy !== null}
              >
                {busy === 'stop' ? <Spinner size={13} /> : null} Stop server
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void handleStart()}
                disabled={busy !== null}
              >
                {busy === 'start' ? <Spinner size={13} /> : null}
                {busy === 'start' ? 'Starting…' : 'Start server'}
              </button>
            )}
          </div>

          <div className="glass-inset mt-4 p-3.5">
            <div className="label mb-1">Phone URL</div>
            <div className="flex items-center gap-2">
              <span className="mono min-w-0 flex-1 truncate text-[13px] text-[var(--text-soft)]">
                {running ? status?.url : status?.url || 'Start the server to get a LAN URL'}
              </span>
              {running && status?.url ? (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void copy(status.url, 'Server URL')}
                >
                  <Copy size={12} /> Copy
                </button>
              ) : null}
            </div>
            <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-[var(--muted)]">
              <span>
                LAN IP: <span className="mono">{status?.lan_ip || '—'}</span>
              </span>
              <span>
                Port: <span className="mono">{status?.port ?? '—'}</span>
              </span>
              <span>
                Bind: <span className="mono">{status?.host || '—'}</span>
              </span>
            </div>
          </div>

          {!running && status?.enabled === false ? (
            <p className="hint mt-3">
              The phone server is disabled in Settings → Phone Server. Enable it there to allow
              startup.
            </p>
          ) : null}
          {status?.auto_start && !running ? (
            <p className="hint mt-3">Auto-start is enabled in Settings; the server will launch on the next app start.</p>
          ) : null}
        </div>

        {/* How it works */}
        <div className="glass p-5">
          <div className="flex items-center gap-2.5">
            <ShieldCheck size={17} className="text-[var(--cyan)]" />
            <h3 className="text-[14px] font-semibold">Pair in three steps</h3>
          </div>
          <ol className="mt-4 space-y-3">
            {[
              { n: '1', title: 'Start the local server', text: 'Maya only listens on your LAN — nothing goes to the cloud.' },
              { n: '2', title: 'Create a fresh PIN or QR', text: 'Pairing codes are single-use and expire automatically.' },
              { n: '3', title: 'Open Maya on your phone', text: 'Enter the PIN or scan the QR from the phone app to pair.' },
            ].map((step) => (
              <li key={step.n} className="flex items-start gap-3">
                <span
                  className="grid h-6 w-6 shrink-0 place-items-center rounded-full text-[11px] font-bold"
                  style={{ background: 'var(--cyan-soft)', color: 'var(--cyan)' }}
                >
                  {step.n}
                </span>
                <div>
                  <div className="text-[12.5px] font-semibold">{step.title}</div>
                  <div className="text-[11.5px] text-[var(--muted)]">{step.text}</div>
                </div>
              </li>
            ))}
          </ol>
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-[var(--border-soft)] px-3 py-2 text-[11.5px] text-[var(--muted)]">
            <Wifi size={13} className="text-[var(--cyan)]" />
            Phone and laptop must be on the same Wi-Fi network.
          </div>
        </div>
      </div>

      {/* Pairing codes */}
      <div className="grid-2 mb-4">
        <div className="glass p-5">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <KeyRound size={16} className="text-[var(--amber)]" />
              <h3 className="text-[14px] font-semibold">Pairing PIN</h3>
            </div>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void handlePin()}
              disabled={!running || pinBusy}
            >
              {pinBusy ? <Spinner size={13} /> : <KeyRound size={13} />}
              {pin ? 'New PIN' : 'Generate PIN'}
            </button>
          </div>

          {pin ? (
            <div
              className="mt-4 rounded-2xl px-4 py-5 text-center"
              style={{
                background: 'linear-gradient(135deg, rgba(0,229,255,0.10), rgba(41,121,255,0.08))',
                border: '1px solid var(--border)',
              }}
            >
              <div className="label">Read this on your phone</div>
              <div className="mono mt-2 text-[30px] font-bold tracking-[0.18em] text-[var(--text)]">
                {formattedPin}
              </div>
              <div className="mt-2 flex items-center justify-center gap-2 text-[11.5px] text-[var(--muted)]">
                <span>Expires in {pinRemaining}s</span>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => void copy(pin.pin, 'PIN')}
                >
                  <Copy size={12} /> Copy
                </button>
              </div>
            </div>
          ) : (
            <div className="glass-inset mt-4 px-4 py-6 text-center text-[12.5px] text-[var(--muted)]">
              {running
                ? 'Generate a single-use PIN for the phone app. It stays valid for about two minutes.'
                : 'Start the phone server first to create a pairing PIN.'}
            </div>
          )}
        </div>

        <div className="glass p-5">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <QrCode size={16} className="text-[var(--violet)]" />
              <h3 className="text-[14px] font-semibold">Pairing QR code</h3>
            </div>
            <div className="flex items-center gap-2">
              {qr ? (
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => {
                    setQr(null);
                    setQrExpiresAt(0);
                  }}
                >
                  Hide
                </button>
              ) : null}
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void handleQr()}
                disabled={!running || qrBusy}
              >
                {qrBusy ? <Spinner size={13} /> : <QrCode size={13} />}
                {qr ? 'New QR' : 'Show QR'}
              </button>
            </div>
          </div>

          {qr ? (
            <div className="mt-4 flex flex-col items-center">
              <div className="rounded-2xl bg-white p-3 shadow-lg">
                <img
                  src={`data:image/png;base64,${qr.png_base64}`}
                  alt="Maya phone pairing QR code"
                  className="h-[188px] w-[188px]"
                />
              </div>
              <div className="mt-2.5 text-[11.5px] text-[var(--muted)]">
                Scan with the Maya phone app · expires in {qrRemaining}s
              </div>
            </div>
          ) : (
            <div className="glass-inset mt-4 flex flex-col items-center justify-center px-4 py-7 text-center text-[12.5px] text-[var(--muted)]">
              <QrCode size={26} className="mb-2 text-[var(--faint)]" />
              {running
                ? 'Show a QR code for quick pairing. It hides itself after two minutes.'
                : 'Start the phone server first to create a QR code.'}
            </div>
          )}
        </div>
      </div>

      {/* Devices */}
      <div className="glass p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Smartphone size={16} className="text-[var(--blue)]" />
            <h3 className="text-[13.5px] font-semibold">Paired devices</h3>
          </div>
          <span className="pill">{status?.devices.length ?? 0} device(s)</span>
        </div>
        {status && status.devices.length > 0 ? (
          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
            {status.devices.map((device) => (
              <DeviceCard key={device.device_id || device.name} device={device} />
            ))}
          </div>
        ) : (
          <div className="glass-inset flex items-center gap-3 px-4 py-4 text-[12.5px] text-[var(--muted)]">
            <Check size={15} className="text-[var(--faint)]" />
            No paired devices yet. Once a phone pairs, it will appear here with its battery level.
          </div>
        )}
      </div>
    </div>
  );
}
