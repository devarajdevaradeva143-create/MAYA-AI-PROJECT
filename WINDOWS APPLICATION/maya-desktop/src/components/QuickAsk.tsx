import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Sparkles, Square, X } from 'lucide-react';
import { cancelChat, errorMessage, streamChat } from '@/lib/bridge';
import { Spinner } from '@/components/ui';

interface QuickMessage {
  role: 'user' | 'assistant';
  content: string;
}

const SUGGESTIONS = [
  'Summarise my PC status',
  'Correct my English: I am having 2 years experience',
  'Explain recursion like I am five',
  'Give me a 3-line plan for today',
];

export function QuickAsk({
  open,
  onClose,
  onOpenChat,
}: {
  open: boolean;
  onClose: () => void;
  onOpenChat: () => void;
}) {
  const [messages, setMessages] = useState<QuickMessage[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const abortRef = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) {
      setError('');
      window.setTimeout(() => inputRef.current?.focus(), 40);
    } else {
      abortRef.current?.abort();
      abortRef.current = null;
      setBusy(false);
      setMessages([]);
      setInput('');
      setError('');
    }
  }, [open]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  if (!open) return null;

  const stop = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setBusy(false);
    void cancelChat().catch(() => undefined);
  };

  const send = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || busy) return;
    setError('');
    setInput('');
    setMessages((current) => [...current, { role: 'user', content: text }, { role: 'assistant', content: '' }]);
    setBusy(true);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await streamChat(
        text,
        null,
        (event) => {
          if (event.type === 'chunk') {
            setMessages((current) => {
              const next = [...current];
              const last = next[next.length - 1];
              if (last && last.role === 'assistant') {
                next[next.length - 1] = { ...last, content: last.content + event.text };
              }
              return next;
            });
          } else if (event.type === 'error') {
            setError(event.message);
          }
        },
        controller.signal,
      );
    } catch (err) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) {
        setError(errorMessage(err));
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setBusy(false);
      }
    }
  };

  return (
    <div
      className="overlay-backdrop"
      style={{ paddingTop: '12vh', alignItems: 'flex-start' }}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        className="glass w-full max-w-[660px] overflow-hidden p-0"
        role="dialog"
        aria-modal="true"
        aria-label="Quick ask Maya"
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            event.preventDefault();
            onClose();
          }
        }}
      >
        <div className="flex items-center gap-3 border-b border-[var(--border-soft)] px-4 py-3">
          <div className="orb h-8 w-8">
            <Sparkles size={15} className="text-white" />
          </div>
          <div className="flex-1">
            <div className="text-[13.5px] font-semibold">Quick Ask Maya</div>
            <div className="text-[11px] text-[var(--muted)]">
              Same conversation memory as Chat · Esc to close
            </div>
          </div>
          <button type="button" className="btn btn-ghost btn-icon btn-sm" onClick={onClose} aria-label="Close quick ask">
            <X size={15} />
          </button>
        </div>

        <div ref={scrollRef} className="max-h-[42vh] overflow-y-auto px-4 py-3">
          {messages.length === 0 ? (
            <div>
              <div className="mb-3 text-[12.5px] text-[var(--muted)]">Try one of these:</div>
              <div className="flex flex-wrap gap-2">
                {SUGGESTIONS.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    className="btn btn-sm"
                    onClick={() => void send(suggestion)}
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {messages.map((message, index) => (
                <div
                  key={index}
                  className={
                    message.role === 'user'
                      ? 'bubble-user ml-auto max-w-[85%] px-3.5 py-2 text-[13px]'
                      : 'bubble-ai max-w-[92%] px-3.5 py-2.5'
                  }
                >
                  {message.role === 'assistant' ? (
                    <div className="chat-md">
                      {message.content || (
                        <span className="inline-flex items-center gap-1.5 text-[var(--muted)]">
                          <span className="typing-dot" />
                          <span className="typing-dot" />
                          <span className="typing-dot" />
                        </span>
                      )}
                    </div>
                  ) : (
                    message.content
                  )}
                </div>
              ))}
            </div>
          )}
          {error ? (
            <div className="mt-3 text-[12.5px]" style={{ color: 'var(--red)' }}>
              {error}
            </div>
          ) : null}
        </div>

        <div className="border-t border-[var(--border-soft)] p-3">
          <div className="flex items-end gap-2">
            <textarea
              ref={inputRef}
              rows={1}
              className="textarea max-h-[120px] min-h-[40px] flex-1"
              placeholder="Ask anything…"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault();
                  void send();
                }
              }}
            />
            {busy ? (
              <button
                type="button"
                className="btn btn-danger btn-icon"
                onClick={stop}
                title="Stop generating"
                aria-label="Stop quick ask"
              >
                <Square size={14} />
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary btn-icon"
                onClick={() => void send()}
                disabled={!input.trim()}
                title="Send"
                aria-label="Send quick question"
              >
                <ArrowUp size={16} />
              </button>
            )}
          </div>
          <div className="mt-2 flex items-center justify-between text-[11px] text-[var(--faint)]">
            <span className="flex items-center gap-1.5">
              {busy ? (
                <>
                  <Spinner size={11} /> Maya is thinking…
                </>
              ) : (
                'Enter to send · Shift+Enter for a new line'
              )}
            </span>
            <button
              type="button"
              className="text-[var(--cyan)] hover:underline"
              onClick={() => {
                onClose();
                onOpenChat();
              }}
            >
              Open full chat →
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
