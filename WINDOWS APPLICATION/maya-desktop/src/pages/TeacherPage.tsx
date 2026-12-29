import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Award,
  BookOpen,
  Flame,
  GraduationCap,
  Languages,
  MessageCircle,
  RefreshCw,
  Sparkles,
  Target,
  Volume2,
} from 'lucide-react';
import { errorMessage, getTeacher, voiceSpeak, voiceStop } from '@/lib/bridge';
import { useApp } from '@/lib/app-context';
import { useToast } from '@/components/Toast';
import { ErrorBanner, PageHeader, Spinner } from '@/components/ui';
import type { TeacherPayload } from '@/types';

interface ProgressStats {
  streak: number;
  bestStreak: number;
  attempts: number;
  correct: number;
  completed: number;
  topics: Record<string, { attempts?: number; correct?: number }>;
}

function readProgress(progress: Record<string, unknown>): ProgressStats {
  const totals = (progress.totals ?? {}) as { attempts?: number; correct?: number };
  const topics = (progress.topics ?? {}) as Record<string, { attempts?: number; correct?: number }>;
  return {
    streak: Number(progress.streak ?? 0) || 0,
    bestStreak: Number(progress.best_streak ?? 0) || 0,
    attempts: Number(totals.attempts ?? 0) || 0,
    correct: Number(totals.correct ?? 0) || 0,
    completed: Number(progress.completed ?? 0) || 0,
    topics,
  };
}

export function TeacherPage() {
  const { seedChat, navigate } = useApp();
  const toast = useToast();

  const [data, setData] = useState<TeacherPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [speakingKey, setSpeakingKey] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setData(await getTeacher());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const stats = useMemo(() => readProgress(data?.progress ?? {}), [data]);

  const speak = async (key: string, text: string) => {
    if (speakingKey) {
      await voiceStop().catch(() => undefined);
      if (speakingKey === key) {
        setSpeakingKey(null);
        return;
      }
    }
    setSpeakingKey(key);
    try {
      await voiceSpeak(text, 'english');
    } catch (err) {
      toast.error('Speech failed', errorMessage(err));
    } finally {
      setSpeakingKey((current) => (current === key ? null : current));
    }
  };

  const askMaya = (text: string, autoSend = false) => {
    seedChat(text, 'teacher', autoSend);
    navigate('chat');
  };

  if (loading && !data) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Preparing today&apos;s lesson…
        </div>
      </div>
    );
  }

  if (!data) {
    return <ErrorBanner message={error || 'Lesson content is unavailable.'} onRetry={() => void load()} />;
  }

  const { content } = data;
  const accuracy = stats.attempts > 0 ? Math.round((stats.correct / stats.attempts) * 100) : null;

  return (
    <div className="page-enter">
      <PageHeader
        title="English Teacher"
        subtitle="A daily word, quick grammar tips and speaking practice — powered by Maya."
        actions={
          <>
            <button type="button" className="btn btn-sm" onClick={() => void load()}>
              <RefreshCw size={13} /> Refresh
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => askMaya("Let's practise English with a short, friendly lesson.", true)}
            >
              <GraduationCap size={14} /> Practice in Chat
            </button>
          </>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {/* Daily word hero */}
      <div
        className="glass relative mb-4 overflow-hidden p-6"
        style={{
          background:
            'linear-gradient(135deg, rgba(139,92,246,0.20), rgba(0,229,255,0.10) 55%, rgba(41,121,255,0.14))',
        }}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <Sparkles size={15} className="text-[var(--cyan)]" />
              <span className="label">Word of the day</span>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <h2 className="text-[32px] font-bold tracking-tight">{content.daily_word.word}</h2>
              <button
                type="button"
                className="btn btn-icon btn-sm"
                onClick={() => void speak('word', `${content.daily_word.word}. ${content.daily_word.example}`)}
                title="Hear the word and example"
                aria-label="Hear the word and example"
              >
                {speakingKey === 'word' ? <Spinner size={13} /> : <Volume2 size={14} />}
              </button>
            </div>
            <p className="mt-2 max-w-2xl text-[14px] text-[var(--text-soft)]">{content.daily_word.meaning}</p>
            <p className="mt-2 max-w-2xl border-l-2 border-[var(--cyan)] pl-3 text-[13px] italic text-[var(--muted)]">
              “{content.daily_word.example}”
            </p>
          </div>
          <div className="flex flex-col gap-2">
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() =>
                askMaya(
                  `Teach me how to use the word "${content.daily_word.word}" in three new sentences.`,
                  true,
                )
              }
            >
              <MessageCircle size={13} /> Practise this word
            </button>
          </div>
        </div>
      </div>

      {/* Progress stats */}
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: 'Current streak', value: `${stats.streak}`, suffix: 'days', icon: Flame, color: 'var(--amber)' },
          { label: 'Best streak', value: `${stats.bestStreak}`, suffix: 'days', icon: Award, color: 'var(--pink)' },
          {
            label: 'Accuracy',
            value: accuracy == null ? '—' : `${accuracy}%`,
            suffix: stats.attempts > 0 ? `${stats.correct}/${stats.attempts}` : 'no attempts yet',
            icon: Target,
            color: 'var(--cyan)',
          },
          { label: 'Lessons completed', value: `${stats.completed}`, suffix: 'total', icon: BookOpen, color: 'var(--violet)' },
        ].map((item) => (
          <div key={item.label} className="glass flex items-center gap-3 p-4">
            <span
              className="grid h-9 w-9 shrink-0 place-items-center rounded-xl"
              style={{ background: 'var(--surface-2)', color: item.color }}
            >
              <item.icon size={16} />
            </span>
            <div className="min-w-0">
              <div className="truncate text-[10.5px] uppercase tracking-wide text-[var(--faint)]">
                {item.label}
              </div>
              <div className="flex items-baseline gap-1.5">
                <span className="text-[19px] font-semibold tabular-nums">{item.value}</span>
                <span className="truncate text-[10.5px] text-[var(--muted)]">{item.suffix}</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Topics / levels */}
      <div className="glass mb-4 flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="label mr-1">Topics</span>
          {data.topics.map((topic) => {
            const topicStat = stats.topics[topic];
            const ok = topicStat && (topicStat.attempts ?? 0) > 0;
            return (
              <span key={topic} className={`pill ${ok ? 'pill-cyan' : ''}`} title={ok ? `${topicStat?.correct ?? 0} correct of ${topicStat?.attempts ?? 0}` : 'No attempts yet'}>
                {topic}
                {ok ? ` · ${Math.round(((topicStat?.correct ?? 0) / Math.max(1, topicStat?.attempts ?? 1)) * 100)}%` : ''}
              </span>
            );
          })}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="label mr-1">Levels</span>
          {data.levels.map((level) => (
            <span key={level} className="pill">
              {level}
            </span>
          ))}
        </div>
      </div>

      <div className="grid-2 mb-4">
        {/* Grammar */}
        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--cyan-soft)', color: 'var(--cyan)' }}>
              <Languages size={15} />
            </span>
            <h3 className="text-[14px] font-semibold">Grammar tips</h3>
          </div>
          <div className="flex flex-col gap-3">
            {content.grammar.map((item) => (
              <div key={item.title} className="glass-soft p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="text-[13px] font-semibold">{item.title}</div>
                  <button
                    type="button"
                    className="btn btn-ghost btn-icon btn-sm shrink-0"
                    onClick={() => void speak(`grammar-${item.title}`, `${item.title}. ${item.tip} For example: ${item.example}`)}
                    title="Read aloud"
                    aria-label={`Read ${item.title} aloud`}
                  >
                    {speakingKey === `grammar-${item.title}` ? <Spinner size={12} /> : <Volume2 size={13} />}
                  </button>
                </div>
                <p className="mt-1.5 text-[12px] leading-relaxed text-[var(--muted)]">{item.tip}</p>
                <p className="mt-2 rounded-lg bg-[var(--input-bg)] px-2.5 py-1.5 text-[12px] text-[var(--text-soft)]">
                  {item.example}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Pronunciation */}
        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--violet-soft)', color: 'var(--violet)' }}>
              <Volume2 size={15} />
            </span>
            <h3 className="text-[14px] font-semibold">Pronunciation</h3>
          </div>
          <div className="flex flex-col gap-3">
            {content.pronunciation.map((item) => (
              <div key={item.title} className="glass-soft p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="text-[13px] font-semibold">{item.title}</div>
                  <button
                    type="button"
                    className="btn btn-ghost btn-icon btn-sm shrink-0"
                    onClick={() => void speak(`pron-${item.title}`, `${item.title}. ${item.tip} Practice: ${item.example}`)}
                    title="Read aloud"
                    aria-label={`Read ${item.title} aloud`}
                  >
                    {speakingKey === `pron-${item.title}` ? <Spinner size={12} /> : <Volume2 size={13} />}
                  </button>
                </div>
                <p className="mt-1.5 text-[12px] leading-relaxed text-[var(--muted)]">{item.tip}</p>
                <p className="mt-2 rounded-lg bg-[var(--input-bg)] px-2.5 py-1.5 text-[12px] text-[var(--text-soft)]">
                  {item.example}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid-2">
        {/* Idioms */}
        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--amber-soft)', color: 'var(--amber)' }}>
              <BookOpen size={15} />
            </span>
            <h3 className="text-[14px] font-semibold">Idioms of the day</h3>
          </div>
          <div className="flex flex-col gap-2.5">
            {content.idioms.map((idiom) => (
              <div key={idiom.title} className="glass-soft flex items-start gap-3 p-3.5">
                <div className="min-w-0 flex-1">
                  <div className="text-[13px] font-semibold">{idiom.title}</div>
                  <div className="mt-0.5 text-[12px] text-[var(--muted)]">{idiom.meaning}</div>
                  <div className="mt-1.5 text-[12px] italic text-[var(--text-soft)]">“{idiom.example}”</div>
                </div>
                <button
                  type="button"
                  className="btn btn-ghost btn-icon btn-sm shrink-0"
                  onClick={() => void speak(`idiom-${idiom.title}`, `${idiom.title}. ${idiom.meaning} For example: ${idiom.example}`)}
                  title="Read aloud"
                  aria-label={`Read ${idiom.title} aloud`}
                >
                  {speakingKey === `idiom-${idiom.title}` ? <Spinner size={12} /> : <Volume2 size={13} />}
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Conversation */}
        <div className="glass p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-xl" style={{ background: 'var(--green-soft)', color: 'var(--green)' }}>
              <MessageCircle size={15} />
            </span>
            <h3 className="text-[14px] font-semibold">Conversation starters</h3>
          </div>
          <div className="flex flex-col gap-2.5">
            {content.conversation.map((prompt) => (
              <div key={prompt} className="glass-soft flex items-center gap-3 p-3.5">
                <p className="min-w-0 flex-1 text-[12.5px] text-[var(--text-soft)]">{prompt}</p>
                <button
                  type="button"
                  className="btn btn-sm shrink-0"
                  onClick={() => askMaya(prompt, true)}
                >
                  Ask Maya
                </button>
              </div>
            ))}
          </div>
          <p className="hint mt-3">
            Maya replies in teacher mode, corrects mistakes gently and keeps the conversation going.
          </p>
        </div>
      </div>
    </div>
  );
}
