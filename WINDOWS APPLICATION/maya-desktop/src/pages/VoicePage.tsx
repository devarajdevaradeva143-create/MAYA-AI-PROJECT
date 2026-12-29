import { useCallback, useEffect, useState } from 'react';
import {
  AudioLines,
  CircleStop,
  Copy,
  Languages,
  Mic,
  RefreshCw,
  Send,
  Sparkles,
  Volume2,
} from 'lucide-react';
import {
  copyText,
  errorMessage,
  getVoiceStatus,
  voiceListen,
  voiceSpeak,
  voiceStop,
} from '@/lib/bridge';
import { useApp } from '@/lib/app-context';
import { useToast } from '@/components/Toast';
import { ErrorBanner, InfoRow, PageHeader, Spinner } from '@/components/ui';
import type { VoiceStatus } from '@/types';

const LISTEN_LANGS = [
  { value: 'en', label: 'English' },
  { value: 'ta', label: 'Tamil' },
  { value: 'en-in', label: 'English (India)' },
];

const SPEAK_LANGS = [
  { value: 'english', label: 'English' },
  { value: 'tamil', label: 'Tamil' },
];

export function VoicePage() {
  const { native, seedChat, navigate } = useApp();
  const toast = useToast();

  const [status, setStatus] = useState<VoiceStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [lang, setLang] = useState('en');
  const [seconds, setSeconds] = useState(5);
  const [listening, setListening] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [listenError, setListenError] = useState('');

  const [speakText, setSpeakText] = useState('');
  const [speakLang, setSpeakLang] = useState('english');
  const [speaking, setSpeaking] = useState(false);
  const [speakMessage, setSpeakMessage] = useState('');
  const [speakError, setSpeakError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const data = await getVoiceStatus();
      setStatus(data);
      setLang(data.stt.default_lang || 'en');
      setSeconds(data.stt.listen_seconds || 5);
    } catch (error) {
      setLoadError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const listen = async () => {
    if (listening) return;
    setListening(true);
    setListenError('');
    setTranscript('');
    try {
      const result = await voiceListen(lang, seconds);
      const text = (result.text ?? '').trim();
      if (text) {
        setTranscript(text);
        toast.success('Transcription ready', text);
      } else {
        setListenError('No speech was detected. Try speaking a little longer or louder.');
      }
    } catch (error) {
      const message = errorMessage(error);
      setListenError(message);
      toast.error('Listening failed', message);
    } finally {
      setListening(false);
    }
  };

  const speak = async () => {
    const text = speakText.trim();
    if (!text || speaking) return;
    setSpeaking(true);
    setSpeakError('');
    setSpeakMessage('');
    try {
      const result = await voiceSpeak(text, speakLang);
      setSpeakMessage(result.message);
      toast.success('Speech finished', result.message);
    } catch (error) {
      const message = errorMessage(error);
      setSpeakError(message);
      toast.error('Speech failed', message);
    } finally {
      setSpeaking(false);
    }
  };

  const stopSpeaking = async () => {
    try {
      const result = await voiceStop();
      toast.info(result.stopped ? 'Speech stopped' : 'Nothing was speaking');
    } catch (error) {
      toast.error('Could not stop speech', errorMessage(error));
    }
  };

  if (loading && !status) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Reading voice engines…
        </div>
      </div>
    );
  }

  if (loadError && !status) {
    return <ErrorBanner message={loadError} onRetry={() => void load()} />;
  }

  if (!status) return null;

  const stt = status.stt;
  const tts = status.tts;
  const cppActive = Boolean(native?.cpp?.active);

  return (
    <div className="page-enter">
      <PageHeader
        title="Voice"
        subtitle="Local speech recognition and natural text-to-speech — nothing leaves your laptop."
        actions={
          <button type="button" className="btn btn-sm" onClick={() => void load()}>
            <RefreshCw size={13} /> Refresh
          </button>
        }
      />

      {loadError ? (
        <div className="mb-4">
          <ErrorBanner message={loadError} onRetry={() => void load()} />
        </div>
      ) : null}

      <div className="grid-2 mb-4">
        {/* STT status */}
        <div className="glass card-hover p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <span
                className="grid h-10 w-10 place-items-center rounded-2xl"
                style={{ background: 'var(--cyan-soft)', color: 'var(--cyan)' }}
              >
                <Mic size={19} />
              </span>
              <div>
                <div className="text-[14px] font-semibold">Speech → Text</div>
                <div className="text-[11.5px] text-[var(--muted)]">
                  Engine: {stt.engine}
                  {stt.whisper_available ? ' · Whisper ready' : ''}
                </div>
              </div>
            </div>
            <span className={`pill ${stt.available ? 'pill-green' : 'pill-amber'}`}>
              <span className={`status-dot ${stt.available ? '' : 'warn'}`} />
              {stt.available ? 'Available' : 'Model missing'}
            </span>
          </div>

          <div className="mt-4">
            <InfoRow label="Configured engine">
              <span className="mono">{stt.configured_engine || 'auto'}</span>
            </InfoRow>
            <InfoRow label="Installed languages">
              {stt.languages.length > 0 ? (
                <span className="inline-flex flex-wrap justify-end gap-1">
                  {stt.languages.map((item) => (
                    <span key={item} className="pill pill-cyan">
                      {item}
                    </span>
                  ))}
                </span>
              ) : (
                <span className="text-[var(--muted)]">Vosk model not installed</span>
              )}
            </InfoRow>
            <InfoRow label="Default language">
              <span className="mono">{stt.default_lang}</span> · {stt.listen_seconds}s window
            </InfoRow>
            <InfoRow label="Whisper">
              {stt.whisper_available ? (
                <span>
                  {stt.whisper_model ?? 'installed'}
                  {stt.tamil_stt_available ? ' · Tamil ✓' : ''}
                </span>
              ) : (
                <span className="text-[var(--muted)]">Not installed</span>
              )}
            </InfoRow>
          </div>
        </div>

        {/* TTS status */}
        <div className="glass card-hover p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <span
                className="grid h-10 w-10 place-items-center rounded-2xl"
                style={{ background: 'var(--violet-soft)', color: 'var(--violet)' }}
              >
                <Volume2 size={19} />
              </span>
              <div>
                <div className="text-[14px] font-semibold">Text → Speech</div>
                <div className="text-[11.5px] text-[var(--muted)]">
                  Engine: {tts.engine} · setting: {tts.selected}
                </div>
              </div>
            </div>
            <span className={`pill ${tts.available ? 'pill-green' : 'pill-amber'}`}>
              <span className={`status-dot ${tts.available ? '' : 'warn'}`} />
              {tts.available ? 'Available' : 'Unavailable'}
            </span>
          </div>

          <div className="mt-4">
            <InfoRow label="Voices">
              {tts.voices.length > 0 ? (
                <span className="inline-flex flex-wrap justify-end gap-1">
                  {tts.voices.map((voice) => (
                    <span key={voice} className="pill pill-violet">
                      <AudioLines size={11} /> {voice}
                    </span>
                  ))}
                </span>
              ) : (
                <span className="text-[var(--muted)]">Default system voice</span>
              )}
            </InfoRow>
            <InfoRow label="Tamil TTS">
              {tts.tamil_available ? 'Available' : <span className="text-[var(--muted)]">Not installed</span>}
            </InfoRow>
            <InfoRow label="Kuyil">
              {tts.kuyil.available
                ? `${tts.kuyil.voices.length} voice(s)${tts.kuyil.selected_voice ? ` · ${tts.kuyil.selected_voice}` : ''}`
                : <span className="text-[var(--muted)]">Not installed</span>}
            </InfoRow>
            <InfoRow label="Piper">
              {tts.piper.available ? tts.piper.voices.join(', ') || 'Available' : <span className="text-[var(--muted)]">Not installed</span>}
            </InfoRow>
          </div>
        </div>
      </div>

      <div className="grid-2 mb-4">
        {/* Listen once */}
        <div className="glass p-5">
          <div className="flex items-center gap-2.5">
            <Mic size={16} className="text-[var(--cyan)]" />
            <h3 className="text-[14px] font-semibold">Listen once</h3>
          </div>
          <p className="hint mt-1">
            Record a short clip, transcribe it locally, then send it to Chat if you like.
          </p>

          <div className="mt-4 flex flex-wrap items-end gap-3">
            <label className="min-w-[150px] flex-1">
              <span className="label mb-1.5 block">Language</span>
              <select
                className="select"
                value={lang}
                onChange={(event) => setLang(event.target.value)}
                disabled={listening}
              >
                {LISTEN_LANGS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="w-[110px]">
              <span className="label mb-1.5 block">Seconds</span>
              <input
                type="number"
                className="input"
                min={1}
                max={30}
                value={seconds}
                onChange={(event) => setSeconds(Math.max(1, Math.min(30, Number(event.target.value) || 5)))}
                disabled={listening}
              />
            </label>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void listen()}
              disabled={listening}
            >
              {listening ? <Spinner size={14} /> : <Mic size={14} />}
              {listening ? 'Listening…' : 'Start listening'}
            </button>
          </div>

          {listening ? (
            <div className="mt-4 flex items-center gap-3 rounded-xl px-3.5 py-3" style={{ background: 'var(--cyan-soft)' }}>
              <div className="flex items-end gap-[3px]">
                {[0, 1, 2, 3, 4].map((bar) => (
                  <span
                    key={bar}
                    className="pulse-soft w-[3px] rounded-full bg-[var(--cyan)]"
                    style={{ height: `${8 + ((bar * 5) % 12)}px`, animationDelay: `${bar * 0.12}s` }}
                  />
                ))}
              </div>
              <span className="text-[12.5px] text-[var(--text-soft)]">
                Recording for {seconds}s — speak naturally.
              </span>
            </div>
          ) : null}

          {listenError ? (
            <div className="mt-4">
              <ErrorBanner message={listenError} />
            </div>
          ) : null}

          {transcript ? (
            <div className="glass-inset mt-4 p-3.5">
              <div className="label mb-1.5">Transcript</div>
              <div className="text-[13px] leading-relaxed">{transcript}</div>
              <div className="mt-3 flex flex-wrap gap-2">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => {
                    seedChat(transcript);
                    navigate('chat');
                  }}
                >
                  <Send size={12} /> Send to Chat
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void copyText(transcript).then((ok) => toast.info(ok ? 'Copied transcript' : 'Copy failed'))}
                >
                  <Copy size={12} /> Copy
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => {
                    setSpeakText(transcript);
                    toast.info('Moved to Speak', 'Edit it and press Speak.');
                  }}
                >
                  <Volume2 size={12} /> Use in Speak
                </button>
              </div>
            </div>
          ) : null}
        </div>

        {/* Speak */}
        <div className="glass p-5">
          <div className="flex items-center gap-2.5">
            <Volume2 size={16} className="text-[var(--violet)]" />
            <h3 className="text-[14px] font-semibold">Speak text</h3>
          </div>
          <p className="hint mt-1">Send text through the local TTS engine and stop anytime.</p>

          <textarea
            className="textarea mt-4 min-h-[96px]"
            placeholder="Type something for Maya to say…"
            value={speakText}
            maxLength={1000}
            onChange={(event) => setSpeakText(event.target.value)}
            disabled={speaking}
          />

          <div className="mt-3 flex flex-wrap items-center gap-2.5">
            <label className="flex items-center gap-2">
              <Languages size={14} className="text-[var(--muted)]" />
              <select
                className="select w-[140px]"
                value={speakLang}
                onChange={(event) => setSpeakLang(event.target.value)}
                disabled={speaking}
              >
                {SPEAK_LANGS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
            <span className="ml-auto text-[11px] text-[var(--faint)]">{speakText.length}/1000</span>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void speak()}
              disabled={!speakText.trim() || speaking}
            >
              {speaking ? <Spinner size={14} /> : <Sparkles size={14} />}
              {speaking ? 'Speaking…' : 'Speak'}
            </button>
            {speaking ? (
              <button type="button" className="btn btn-danger" onClick={() => void stopSpeaking()}>
                <CircleStop size={14} /> Stop
              </button>
            ) : null}
          </div>

          {speakMessage ? (
            <div className="mt-3 rounded-xl px-3.5 py-2.5 text-[12.5px]" style={{ background: 'var(--green-soft)' }}>
              {speakMessage}
            </div>
          ) : null}
          {speakError ? (
            <div className="mt-3">
              <ErrorBanner message={speakError} />
            </div>
          ) : null}
        </div>
      </div>

      {/* Native audio pipeline */}
      <div className="glass flex flex-wrap items-center gap-x-4 gap-y-3 p-4">
        <div className="flex items-center gap-3">
          <span
            className="grid h-9 w-9 place-items-center rounded-xl"
            style={{ background: 'var(--blue-soft)', color: 'var(--blue)' }}
          >
            <AudioLines size={17} />
          </span>
          <div>
            <div className="text-[13px] font-semibold">Native audio pipeline</div>
            <div className="text-[11.5px] text-[var(--muted)]">
              {native?.cpp?.detail || 'C++ pre-processing core with Python fallback'}
            </div>
          </div>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-1.5 text-[11.5px] text-[var(--muted)]">
          <span className="pill">Mic capture</span>
          <span className="text-[var(--faint)]">→</span>
          <span className={`pill ${cppActive ? 'pill-green' : 'pill-amber'}`}>
            C++ DSP · peak / RMS / voiced {cppActive ? '✓' : 'fallback'}
          </span>
          <span className="text-[var(--faint)]">→</span>
          <span className="pill">STT</span>
          <span className="text-[var(--faint)]">→</span>
          <span className="pill">Text</span>
        </div>
      </div>
    </div>
  );
}
