import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  AlertTriangle,
  Fingerprint,
  History,
  KeyRound,
  Lock,
  LockKeyhole,
  RefreshCw,
  ScanFace,
  ShieldCheck,
  Unlock,
} from 'lucide-react';
import {
  errorMessage,
  getSecurityStatus,
  securityLock,
  securitySetPin,
  securityUnlock,
} from '@/lib/bridge';
import { useToast } from '@/components/Toast';
import { ErrorBanner, InfoRow, PageHeader, Spinner } from '@/components/ui';
import type { SecurityAlert, SecurityPayload } from '@/types';

function parseAlert(alert: SecurityAlert | string): SecurityAlert {
  if (typeof alert !== 'string') return alert;
  try {
    const parsed: unknown = JSON.parse(alert);
    if (parsed && typeof parsed === 'object') return parsed as SecurityAlert;
  } catch {
    // Plain-text alert line; fall through.
  }
  return { message: alert };
}

function formatAlert(rawAlert: SecurityAlert | string): { text: string; when: string } {
  const alert = parseAlert(rawAlert);
  const text =
    (typeof alert.message === 'string' && alert.message) ||
    (typeof alert.detail === 'string' && alert.detail) ||
    (typeof alert.reason === 'string' && alert.reason) ||
    (typeof alert.kind === 'string' && alert.kind) ||
    JSON.stringify(alert);
  const raw = alert.ts ?? alert.time ?? alert.timestamp;
  let when = '';
  if (typeof raw === 'number') {
    const ms = raw < 1e12 ? raw * 1000 : raw;
    when = new Date(ms).toLocaleString();
  } else if (typeof raw === 'string') {
    when = raw;
  }
  return { text, when };
}

function digitsOnly(value: string): string {
  return value.replace(/\D+/g, '').slice(0, 12);
}

export function SecurityPage() {
  const toast = useToast();
  const [data, setData] = useState<SecurityPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [busy, setBusy] = useState<'lock' | 'unlock' | 'pin' | null>(null);
  const [oldPin, setOldPin] = useState('');
  const [newPin, setNewPin] = useState('');
  const [confirmPin, setConfirmPin] = useState('');
  const [unlockPin, setUnlockPin] = useState('');
  const [formError, setFormError] = useState('');
  const [unlockError, setUnlockError] = useState('');
  const [editingPin, setEditingPin] = useState(false);

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const next = await getSecurityStatus();
      setData(next);
      setError('');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleLock = async () => {
    if (busy) return;
    setBusy('lock');
    try {
      const result = await securityLock();
      setData(result.status);
      setUnlockPin('');
      setUnlockError('');
      toast.success('Maya locked', result.message);
    } catch (err) {
      toast.error('Could not lock Maya', errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const handleUnlock = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    if (!unlockPin.trim()) {
      setUnlockError('Enter your PIN to unlock.');
      return;
    }
    setBusy('unlock');
    setUnlockError('');
    try {
      const result = await securityUnlock(unlockPin.trim());
      setData(result.status);
      if (result.unlocked) {
        setUnlockPin('');
        toast.success('Welcome back', result.message);
      } else {
        setUnlockError(result.message);
        toast.error('Unlock failed', result.message);
      }
    } catch (err) {
      const message = errorMessage(err);
      setUnlockError(message);
      toast.error('Unlock failed', message);
    } finally {
      setBusy(null);
    }
  };

  const handleSetPin = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setFormError('');
    const pinSet = Boolean(data?.pin_set);
    if (!pinSet) {
      if (newPin.length < 4) {
        setFormError('PIN must be at least 4 digits.');
        return;
      }
      if (newPin !== confirmPin) {
        setFormError('PINs do not match.');
        return;
      }
    } else {
      if (!oldPin) {
        setFormError('Enter your current PIN.');
        return;
      }
      if (newPin.length < 4) {
        setFormError('New PIN must be at least 4 digits.');
        return;
      }
      if (newPin !== confirmPin) {
        setFormError('New PINs do not match.');
        return;
      }
    }
    setBusy('pin');
    try {
      const result = await securitySetPin(newPin, pinSet ? oldPin : undefined);
      setData(result.status);
      if (result.message.startsWith('PIN set')) {
        toast.success(pinSet ? 'PIN updated' : 'PIN set', result.message);
        setOldPin('');
        setNewPin('');
        setConfirmPin('');
        setEditingPin(false);
      } else {
        setFormError(result.message);
        toast.error('PIN not changed', result.message);
      }
    } catch (err) {
      const message = errorMessage(err);
      setFormError(message);
      toast.error('PIN not changed', message);
    } finally {
      setBusy(null);
    }
  };

  if (loading && !data) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Reading security state…
        </div>
      </div>
    );
  }

  if (!data) {
    return <ErrorBanner message={error || 'Security status is unavailable.'} onRetry={() => void load()} />;
  }

  const pinSet = data.pin_set;
  const locked = data.locked;
  const status = data.status;
  const showPinForm = !pinSet || editingPin;
  const counters = [
    {
      label: 'PIN protection',
      value: pinSet ? 'Active' : 'Not set',
      ok: pinSet,
      icon: KeyRound,
      color: 'var(--cyan)',
    },
    {
      label: 'Session',
      value: locked ? 'Locked' : 'Unlocked',
      ok: !locked,
      icon: locked ? LockKeyhole : Unlock,
      color: locked ? 'var(--amber)' : 'var(--green)',
    },
    {
      label: 'Voiceprint',
      value: data.voiceprint_enrolled ? 'Enrolled' : 'Not enrolled',
      ok: Boolean(data.voiceprint_enrolled),
      icon: Fingerprint,
      color: 'var(--violet)',
    },
    {
      label: 'Face unlock',
      value: data.face_available ? 'Available' : 'Unavailable',
      ok: Boolean(data.face_available),
      icon: ScanFace,
      color: 'var(--blue)',
    },
  ];

  return (
    <div className="page-enter">
      <PageHeader
        title="Security"
        subtitle="Your PIN is salted and hashed with native PBKDF2 — it never lives in settings.yaml."
        actions={
          <>
            <button type="button" className="btn btn-sm" onClick={() => void load()}>
              <RefreshCw size={13} /> Refresh
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => void handleLock()}
              disabled={!pinSet || busy !== null}
              title={pinSet ? 'Lock this session now' : 'Set a PIN first'}
            >
              {busy === 'lock' ? <Spinner size={13} /> : <Lock size={13} />} Lock now
            </button>
          </>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {/* Status cards */}
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {counters.map((card) => (
          <div key={card.label} className="glass flex items-center gap-3 p-4">
            <span
              className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl"
              style={{ background: 'var(--surface-2)', color: card.color }}
            >
              <card.icon size={18} />
            </span>
            <div className="min-w-0">
              <div className="truncate text-[10.5px] uppercase tracking-wide text-[var(--faint)]">
                {card.label}
              </div>
              <div className="truncate text-[14px] font-semibold">{card.value}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Locked banner + unlock */}
      {locked ? (
        <div
          className="glass mb-4 p-5"
          style={{
            background: 'linear-gradient(135deg, rgba(251,191,36,0.14), rgba(248,113,113,0.08))',
            borderColor: 'rgba(251,191,36,0.35)',
          }}
        >
          <div className="flex flex-wrap items-center gap-4">
            <span
              className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl"
              style={{ background: 'var(--amber-soft)', color: 'var(--amber)' }}
            >
              <LockKeyhole size={22} />
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-[15px] font-semibold">Maya is locked</div>
              <div className="text-[12px] text-[var(--muted)]">
                Enter your PIN to unlock this session. {status.locked_out ? 'Too many wrong attempts — temporarily locked out.' : ''}
              </div>
            </div>
            <form className="flex flex-wrap items-center gap-2" onSubmit={(event) => void handleUnlock(event)}>
              <input
                type="password"
                inputMode="numeric"
                autoComplete="off"
                className="input w-[170px] text-center tracking-[0.3em]"
                placeholder="PIN"
                value={unlockPin}
                onChange={(event) => setUnlockPin(digitsOnly(event.target.value))}
                aria-label="Unlock PIN"
                disabled={busy !== null}
              />
              <button type="submit" className="btn btn-primary" disabled={busy !== null || !unlockPin}>
                {busy === 'unlock' ? <Spinner size={14} /> : <Unlock size={14} />} Unlock
              </button>
            </form>
          </div>
          {unlockError ? (
            <div className="mt-3 text-[12.5px]" style={{ color: 'var(--red)' }}>
              {unlockError}
            </div>
          ) : null}
        </div>
      ) : null}

      <div className="grid-2 mb-4">
        {/* PIN management */}
        <div className="glass p-5">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <ShieldCheck size={17} className="text-[var(--cyan)]" />
              <h3 className="text-[14px] font-semibold">PIN protection</h3>
            </div>
            {pinSet && !editingPin ? (
              <button type="button" className="btn btn-sm" onClick={() => setEditingPin(true)}>
                <KeyRound size={13} /> Change PIN
              </button>
            ) : null}
          </div>

          {!pinSet ? (
            <p className="hint mt-2">
              Add a PIN to lock Maya. Once set, starting or locking the session will require this PIN.
            </p>
          ) : !editingPin ? (
            <div className="mt-3">
              <div className="glass-inset flex items-center gap-3 px-4 py-3.5">
                <span className="status-dot" />
                <div className="text-[12.5px]">
                  <div className="font-semibold">A PIN is protecting Maya</div>
                  <div className="text-[var(--muted)]">
                    Stored as a PBKDF2-HMAC-SHA256 hash with a per-PIN salt.
                  </div>
                </div>
              </div>
              <p className="hint mt-3">
                Use “Change PIN” to rotate it. You&apos;ll need the current PIN before a new one is accepted.
              </p>
            </div>
          ) : null}

          {showPinForm ? (
            <form className="mt-4" onSubmit={(event) => void handleSetPin(event)}>
              {pinSet ? (
                <label className="mb-3 block">
                  <span className="label mb-1.5 block">Current PIN</span>
                  <input
                    type="password"
                    inputMode="numeric"
                    autoComplete="off"
                    className="input tracking-[0.25em]"
                    placeholder="••••"
                    value={oldPin}
                    onChange={(event) => setOldPin(digitsOnly(event.target.value))}
                    disabled={busy !== null}
                  />
                </label>
              ) : null}
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="label mb-1.5 block">{pinSet ? 'New PIN' : 'PIN'}</span>
                  <input
                    type="password"
                    inputMode="numeric"
                    autoComplete="off"
                    className="input tracking-[0.25em]"
                    placeholder="At least 4 digits"
                    value={newPin}
                    onChange={(event) => setNewPin(digitsOnly(event.target.value))}
                    disabled={busy !== null}
                  />
                </label>
                <label className="block">
                  <span className="label mb-1.5 block">Confirm PIN</span>
                  <input
                    type="password"
                    inputMode="numeric"
                    autoComplete="off"
                    className="input tracking-[0.25em]"
                    placeholder="Repeat PIN"
                    value={confirmPin}
                    onChange={(event) => setConfirmPin(digitsOnly(event.target.value))}
                    disabled={busy !== null}
                  />
                </label>
              </div>
              {formError ? (
                <div className="mt-3 text-[12.5px]" style={{ color: 'var(--red)' }}>
                  {formError}
                </div>
              ) : null}
              <div className="mt-4 flex items-center gap-2">
                <button type="submit" className="btn btn-primary" disabled={busy !== null}>
                  {busy === 'pin' ? <Spinner size={14} /> : <KeyRound size={14} />}
                  {pinSet ? 'Update PIN' : 'Set PIN'}
                </button>
                {pinSet ? (
                  <button
                    type="button"
                    className="btn btn-ghost"
                    onClick={() => {
                      setEditingPin(false);
                      setOldPin('');
                      setNewPin('');
                      setConfirmPin('');
                      setFormError('');
                    }}
                    disabled={busy !== null}
                  >
                    Cancel
                  </button>
                ) : null}
              </div>
            </form>
          ) : null}
        </div>

        {/* Session details */}
        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <History size={17} className="text-[var(--violet)]" />
            <h3 className="text-[14px] font-semibold">Session details</h3>
          </div>
          <div>
            <InfoRow label="Failed attempts">
              <span className="tabular-nums">{status.failed_attempts ?? 0}</span>
            </InfoRow>
            <InfoRow label="Locked out">
              {status.locked_out ? (
                <span className="pill pill-red">Temporarily locked</span>
              ) : (
                <span className="pill pill-green">No</span>
              )}
            </InfoRow>
            <InfoRow label="Backup code">
              {status.backup_code_set ? 'Configured' : <span className="text-[var(--muted)]">Not set</span>}
            </InfoRow>
            <InfoRow label="Last unlock">
              {status.last_unlock
                ? `${String(status.last_unlock.method ?? 'pin')}${typeof status.last_unlock.ts === 'number' ? ` · ${new Date((status.last_unlock.ts as number) * 1000).toLocaleString()}` : ''}`
                : '—'}
            </InfoRow>
            <InfoRow label="Unauthorized alerts">
              <span className="tabular-nums">{status.unauthorized_alerts ?? data.alerts.length}</span>
            </InfoRow>
          </div>
          <p className="hint mt-3">
            Windows Hello and voiceprint unlock are managed by the Python security service; this
            preview shows their live availability above.
          </p>
        </div>
      </div>

      {/* Alerts */}
      <div className="glass p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <AlertTriangle size={16} className="text-[var(--amber)]" />
            <h3 className="text-[13.5px] font-semibold">Recent security alerts</h3>
          </div>
          <span className="pill">{data.alerts.length} recent</span>
        </div>
        {data.alerts.length === 0 ? (
          <div className="glass-inset flex items-center gap-3 px-4 py-4 text-[12.5px] text-[var(--muted)]">
            <ShieldCheck size={16} className="text-[var(--green)]" />
            No unauthorized attempts recorded. Everything looks calm.
          </div>
        ) : (
          <div className="flex flex-col gap-2">
            {data.alerts.map((alert, index) => {
              const { text, when } = formatAlert(alert);
              return (
                <div
                  key={index}
                  className="glass-soft flex items-center gap-3 px-3.5 py-2.5 text-[12.5px]"
                >
                  <AlertTriangle size={14} className="shrink-0 text-[var(--amber)]" />
                  <span className="min-w-0 flex-1 break-words">{text}</span>
                  {when ? <span className="shrink-0 text-[11px] text-[var(--faint)]">{when}</span> : null}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
