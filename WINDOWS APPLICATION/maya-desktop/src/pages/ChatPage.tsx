import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from 'react';
import {
  ArrowUp,
  Copy,
  Download,
  Mic,
  Plus,
  Sparkles,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-react';
import {
  cancelChat,
  copyText,
  errorMessage,
  getChat,
  newChat,
  securityLock,
  setChatPersona,
  streamChat,
  voiceListen,
  voiceSpeak,
  voiceStop,
} from '@/lib/bridge';
import { useApp } from '@/lib/app-context';
import { useToast } from '@/components/Toast';
import { ErrorBanner, Spinner } from '@/components/ui';
import type { ChatMessage, ChatPayload } from '@/types';

const PROMPT_SUGGESTIONS = [
  { title: 'Ask anything', text: 'What can you help me with?', icon: Sparkles },
  { title: 'PC check-up', text: 'Summarise my PC status in a few short lines.', icon: Sparkles },
  { title: 'English coach', text: 'Correct my English: I am having 2 years experience in Python.', icon: Sparkles },
  { title: 'Learn a word', text: 'Teach me one useful English word with an example.', icon: Sparkles },
];

const SLASH_COMMANDS = [
  { cmd: '/help', desc: 'Show available commands' },
  { cmd: '/clear', desc: 'Start a fresh conversation' },
  { cmd: '/voice', desc: 'Dictate a message with the microphone' },
  { cmd: '/lock', desc: 'Lock Maya and open Security' },
  { cmd: '/theme', desc: 'Toggle dark / light appearance' },
  { cmd: '/settings', desc: 'Open Settings' },
  { cmd: '/persona', desc: 'Switch persona: /persona maya or teacher' },
  { cmd: '/export', desc: 'Copy the transcript as Markdown' },
];

function InlineMarkdown({ text }: { text: string }) {
  const pieces = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return (
    <>
      {pieces.map((piece, index) => {
        if (piece.startsWith('`') && piece.endsWith('`') && piece.length > 2) {
          return <code key={index}>{piece.slice(1, -1)}</code>;
        }
        if (piece.startsWith('**') && piece.endsWith('**') && piece.length > 4) {
          return <strong key={index}>{piece.slice(2, -2)}</strong>;
        }
        return <span key={index}>{piece}</span>;
      })}
    </>
  );
}

function RichText({ text }: { text: string }): ReactNode {
  const parts = text.split('```');
  return (
    <>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <pre key={index}>
            <code>{part.replace(/^[a-zA-Z0-9_+-]*\r?\n/, '')}</code>
          </pre>
        ) : (
          <InlineMarkdown key={index} text={part} />
        ),
      )}
    </>
  );
}

export function ChatPage() {
  const {
    navigate,
    changeTheme,
    effectiveTheme,
    chatSeed,
    clearChatSeed,
    newChatKey,
  } = useApp();
  const toast = useToast();

  const [payload, setPayload] = useState<ChatPayload | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState('');
  const [listening, setListening] = useState(false);
  const [speakingIndex, setSpeakingIndex] = useState<number | null>(null);

  const sendingRef = useRef(false);
  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const appliedSeedRef = useRef<number | null>(null);
  const lastNewChatKey = useRef(newChatKey);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const data = await getChat();
      if (!sendingRef.current) {
        setPayload(data);
        setMessages(data.messages);
      }
    } catch (error) {
      setLoadError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  const stopGeneration = useCallback(() => {
    abortRef.current?.abort();
    void cancelChat().catch(() => undefined);
  }, []);

  const handleNewChat = useCallback(async () => {
    if (sendingRef.current) {
      stopGeneration();
    }
    try {
      const next = await newChat();
      setPayload(next);
      setMessages(next.messages);
      setChatError('');
      setInput('');
    } catch (error) {
      toast.error('Could not start a new chat', errorMessage(error));
    }
  }, [stopGeneration, toast]);

  useEffect(() => {
    if (newChatKey !== lastNewChatKey.current) {
      lastNewChatKey.current = newChatKey;
      void handleNewChat();
    }
  }, [newChatKey, handleNewChat]);

  const sendMessage = useCallback(
    async (raw?: string, personaOverride?: string) => {
      const text = (raw ?? input).trim();
      if (!text || sendingRef.current) return;
      sendingRef.current = true;
      setSending(true);
      setChatError('');
      setInput('');
      setMessages((current) => [
        ...current,
        { role: 'user', content: text },
        { role: 'assistant', content: '' },
      ]);
      const controller = new AbortController();
      abortRef.current = controller;
      let receivedDone = false;
      try {
        await streamChat(
          text,
          personaOverride ?? payload?.persona ?? null,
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
            } else if (event.type === 'done') {
              receivedDone = true;
              setPayload(event.chat);
              setMessages(event.chat.messages);
            } else if (event.type === 'error') {
              setChatError(event.message);
            }
          },
          controller.signal,
        );
      } catch (error) {
        if (!(error instanceof DOMException && error.name === 'AbortError')) {
          setChatError(errorMessage(error));
        }
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
        sendingRef.current = false;
        setSending(false);
        if (!receivedDone) {
          try {
            const fresh = await getChat();
            if (!sendingRef.current) {
              setPayload(fresh);
              setMessages(fresh.messages);
            }
          } catch {
            // keep the optimistic transcript visible; next reload will resync
          }
        }
      }
    },
    [input, payload?.persona],
  );

  const handlePersona = useCallback(
    async (persona: string) => {
      if (!payload || persona === payload.persona) return;
      try {
        const next = await setChatPersona(persona);
        setPayload(next);
        setMessages(next.messages);
        toast.info('Persona switched', next.personas[persona] ?? persona);
      } catch (error) {
        toast.error('Could not switch persona', errorMessage(error));
      }
    },
    [payload, toast],
  );

  // Seed from Teacher page / other views.
  useEffect(() => {
    if (!chatSeed || chatSeed.id === appliedSeedRef.current) return;
    appliedSeedRef.current = chatSeed.id;
    const seed = chatSeed;
    clearChatSeed();
    if (seed.persona) {
      void handlePersona(seed.persona).catch(() => undefined);
    }
    if (seed.autoSend) {
      void sendMessage(seed.text, seed.persona);
    } else {
      setInput((current) => (current ? `${current} ${seed.text}` : seed.text));
      window.setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [chatSeed, clearChatSeed, handlePersona, sendMessage]);

  const handleListen = useCallback(async () => {
    if (listening || sending) return;
    setListening(true);
    try {
      const result = await voiceListen();
      const text = (result.text ?? '').trim();
      if (text) {
        setInput((current) => (current ? `${current} ${text}` : text));
        window.setTimeout(() => inputRef.current?.focus(), 30);
        toast.success('Heard you', text);
      } else {
        toast.info('No speech detected', 'Try speaking a little closer to the microphone.');
      }
    } catch (error) {
      toast.error('Voice input failed', errorMessage(error));
    } finally {
      setListening(false);
    }
  }, [listening, sending, toast]);

  const handleSpeak = useCallback(
    async (index: number, text: string) => {
      if (!text.trim()) return;
      if (speakingIndex === index) {
        await voiceStop().catch(() => undefined);
        setSpeakingIndex(null);
        return;
      }
      if (speakingIndex !== null) {
        await voiceStop().catch(() => undefined);
      }
      setSpeakingIndex(index);
      try {
        const result = await voiceSpeak(text.slice(0, 1000), 'english');
        toast.success('Maya spoke', result.message);
      } catch (error) {
        toast.error('Speech failed', errorMessage(error));
      } finally {
        setSpeakingIndex((current) => (current === index ? null : current));
      }
    },
    [speakingIndex, toast],
  );

  const handleCopy = useCallback(
    async (text: string) => {
      const ok = await copyText(text);
      if (ok) toast.success('Copied to clipboard');
      else toast.error('Could not copy');
    },
    [toast],
  );

  const exportTranscript = useCallback(async () => {
    const lines = messages.map((message) => {
      const who = message.role === 'user' ? 'You' : 'Maya';
      return `**${who}:**\n\n${message.content}`;
    });
    const markdown = `# Maya AI conversation\n\n${lines.join('\n\n---\n\n')}\n`;
    const ok = await copyText(markdown);
    if (ok) toast.success('Transcript copied', `${messages.length} messages copied as Markdown.`);
    else toast.error('Could not copy transcript');
  }, [messages, toast]);

  const handleSlash = useCallback(
    async (raw: string) => {
      const [command, ...rest] = raw.trim().split(/\s+/);
      const arg = rest.join(' ').trim();
      const cmd = command.toLowerCase();
      switch (cmd) {
        case '/help':
          setMessages((current) => [
            ...current,
            {
              role: 'assistant',
              content: `Available commands:\n${SLASH_COMMANDS.map((item) => `• ${item.cmd} — ${item.desc}`).join('\n')}`,
            },
          ]);
          setInput('');
          break;
        case '/clear':
        case '/new':
          setInput('');
          await handleNewChat();
          break;
        case '/voice':
          setInput('');
          await handleListen();
          break;
        case '/lock': {
          setInput('');
          try {
            const result = await securityLock();
            toast.success('Maya locked', result.message);
            navigate('security');
          } catch (error) {
            toast.error('Could not lock', errorMessage(error));
          }
          break;
        }
        case '/theme': {
          setInput('');
          const next = effectiveTheme === 'dark' ? 'light' : 'dark';
          await changeTheme(next, true);
          toast.info(`Theme set to ${next}`);
          break;
        }
        case '/settings':
          setInput('');
          navigate('settings');
          break;
        case '/persona': {
          setInput('');
          if (arg) {
            await handlePersona(arg.toLowerCase());
          } else {
            await handlePersona(payload?.persona === 'teacher' ? 'maya' : 'teacher');
          }
          break;
        }
        case '/export':
          setInput('');
          await exportTranscript();
          break;
        default:
          toast.error('Unknown command', `${command}. Type /help to see all commands.`);
      }
    },
    [
      changeTheme,
      effectiveTheme,
      exportTranscript,
      handleListen,
      handleNewChat,
      handlePersona,
      navigate,
      payload?.persona,
      toast,
    ],
  );

  const slashMatches = useMemo(() => {
    if (!input.startsWith('/') || /\s/.test(input)) return [];
    return SLASH_COMMANDS.filter((item) => item.cmd.startsWith(input.toLowerCase()));
  }, [input]);

  const onComposerKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (input.trim().startsWith('/') && !sending) {
        void handleSlash(input);
      } else {
        void sendMessage();
      }
    }
  };

  const autoGrow = (element: HTMLTextAreaElement) => {
    element.style.height = 'auto';
    element.style.height = `${Math.min(150, element.scrollHeight)}px`;
  };

  const empty = messages.length === 0;
  const personaLabel = payload?.personas?.[payload.persona] ?? payload?.persona ?? 'Maya';

  if (loading && !payload) {
    return (
      <div className="glass flex h-full items-center justify-center">
        <div className="flex items-center gap-3 text-[13px] text-[var(--muted)]">
          <Spinner /> Connecting to Maya…
        </div>
      </div>
    );
  }

  if (loadError && !payload) {
    return (
      <div className="mx-auto max-w-xl pt-10">
        <ErrorBanner message={loadError} onRetry={() => void load()} />
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      {loadError ? (
        <div className="mb-3">
          <ErrorBanner message={loadError} onRetry={() => void load()} />
        </div>
      ) : null}

      <div className="glass flex min-h-0 flex-1 flex-col overflow-hidden">
        {/* Chat toolbar */}
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border-soft)] px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="orb h-8 w-8">
              <Sparkles size={14} className="text-white" />
            </div>
            <div className="mr-1 leading-tight">
              <div className="text-[13.5px] font-semibold">{personaLabel}</div>
              <div className="text-[11px] text-[var(--muted)]">
                {payload?.model ? `Model · ${payload.model}` : 'Auto model'}
              </div>
            </div>
          </div>

          <div className="glass-inset ml-1 flex items-center gap-1 p-1">
            {Object.entries(payload?.personas ?? { maya: 'Maya', teacher: 'English Teacher' }).map(
              ([key, label]) => (
                <button
                  key={key}
                  type="button"
                  className={`rounded-lg px-2.5 py-1 text-[11.5px] font-medium transition-colors ${
                    payload?.persona === key
                      ? 'bg-[var(--cyan-soft)] text-[var(--cyan)]'
                      : 'text-[var(--muted)] hover:text-[var(--text)]'
                  }`}
                  onClick={() => void handlePersona(key)}
                >
                  {label}
                </button>
              ),
            )}
          </div>

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <span className={`pill ${payload?.cloud_enabled && payload?.cloud_configured ? 'pill-violet' : 'pill-cyan'}`}>
              {payload?.cloud_enabled && payload?.cloud_configured
                ? `Cloud · ${payload.cloud_model || 'ready'}`
                : 'Local engine'}
            </span>
            {payload?.engine_enabled === false ? (
              <span className="pill pill-amber">Engine disabled</span>
            ) : null}
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void handleNewChat()}
              title="Start a new conversation"
            >
              <Plus size={13} /> New chat
            </button>
          </div>
        </div>

        {/* Messages */}
        <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
          {empty ? (
            <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center text-center">
              <div className="orb h-16 w-16">
                <Sparkles size={26} className="text-white" />
              </div>
              <h2 className="mt-6 text-[23px] font-semibold tracking-tight">
                Hi, I&apos;m Maya
              </h2>
              <p className="mt-2 max-w-md text-[13px] leading-relaxed text-[var(--muted)]">
                Your local-first assistant. Ask anything, brainstorm ideas, check your PC or practise
                English — everything runs through the same services as the desktop app.
              </p>
              <div className="mt-7 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2">
                {PROMPT_SUGGESTIONS.map((suggestion) => (
                  <button
                    key={suggestion.title}
                    type="button"
                    className="glass-soft card-hover flex items-center gap-3 px-4 py-3 text-left"
                    onClick={() => {
                      const persona = suggestion.title === 'Learn a word' ? 'teacher' : undefined;
                      if (persona) void handlePersona(persona);
                      void sendMessage(suggestion.text, persona);
                    }}
                  >
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-[var(--cyan-soft)] text-[var(--cyan)]">
                      <suggestion.icon size={15} />
                    </span>
                    <span className="min-w-0">
                      <span className="block text-[12.5px] font-semibold">{suggestion.title}</span>
                      <span className="block truncate text-[11.5px] text-[var(--muted)]">
                        {suggestion.text}
                      </span>
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto flex max-w-3xl flex-col gap-4">
              {messages.map((message, index) => {
                if (message.role === 'user') {
                  return (
                    <div key={index} className="flex justify-end">
                      <div className="bubble-user max-w-[78%] px-4 py-2.5 text-[13.5px] whitespace-pre-wrap break-words">
                        {message.content}
                      </div>
                    </div>
                  );
                }
                const isLast = index === messages.length - 1;
                const streamingHere = sending && isLast;
                const emptyStreaming = streamingHere && !message.content;
                return (
                  <div key={index} className="flex items-start gap-3">
                    <div className="orb mt-0.5 h-8 w-8 shrink-0">
                      <Sparkles size={13} className="text-white" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="bubble-ai max-w-[92%] px-4 py-3">
                        {emptyStreaming ? (
                          <div className="flex h-5 items-center gap-1.5">
                            <span className="typing-dot" />
                            <span className="typing-dot" />
                            <span className="typing-dot" />
                          </div>
                        ) : (
                          <div className="chat-md">
                            <RichText text={message.content} />
                          </div>
                        )}
                      </div>
                      {message.content && !streamingHere ? (
                        <div className="mt-1.5 flex items-center gap-1 pl-1">
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() => void handleCopy(message.content)}
                            title="Copy reply"
                          >
                            <Copy size={12} /> Copy
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() => void handleSpeak(index, message.content)}
                            title={speakingIndex === index ? 'Stop speaking' : 'Read aloud'}
                          >
                            {speakingIndex === index ? (
                              <>
                                <VolumeX size={12} /> Stop
                              </>
                            ) : (
                              <>
                                <Volume2 size={12} /> Speak
                              </>
                            )}
                          </button>
                        </div>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Composer */}
        <div className="border-t border-[var(--border-soft)] px-4 pb-4 pt-3">
          {chatError ? (
            <div
              className="mb-2.5 flex items-center justify-between gap-3 rounded-xl px-3 py-2 text-[12.5px]"
              style={{ background: 'var(--red-soft)', color: 'var(--text)' }}
            >
              <span className="min-w-0 break-words">{chatError}</span>
              <button
                type="button"
                className="text-[11px] text-[var(--muted)] hover:text-[var(--text)]"
                onClick={() => setChatError('')}
              >
                Dismiss
              </button>
            </div>
          ) : null}

          <div className="relative mx-auto max-w-3xl">
            {slashMatches.length > 0 ? (
              <div className="glass absolute bottom-full left-0 z-20 mb-2 w-full overflow-hidden p-1.5">
                <div className="label px-3 pb-1 pt-1.5">Slash commands</div>
                {slashMatches.map((item) => (
                  <button
                    key={item.cmd}
                    type="button"
                    className="palette-item"
                    onMouseDown={(event) => {
                      event.preventDefault();
                      setInput(item.cmd === '/persona' ? '/persona teacher' : `${item.cmd} `);
                      inputRef.current?.focus();
                    }}
                  >
                    <span className="mono text-[12px] text-[var(--cyan)]">{item.cmd}</span>
                    <span className="text-[11.5px] text-[var(--muted)]">{item.desc}</span>
                  </button>
                ))}
              </div>
            ) : null}

            <div className="glass-inset flex items-end gap-2 p-2">
              <button
                type="button"
                className="btn btn-ghost btn-icon shrink-0"
                onClick={() => void handleListen()}
                disabled={listening || sending}
                title="Dictate a message"
                aria-label="Dictate a message"
              >
                {listening ? <Spinner size={16} /> : <Mic size={17} />}
              </button>
              <textarea
                ref={inputRef}
                rows={1}
                value={input}
                onChange={(event) => {
                  setInput(event.target.value);
                  autoGrow(event.target);
                }}
                onKeyDown={onComposerKeyDown}
                placeholder={
                  listening
                    ? 'Listening… speak now'
                    : `Message ${personaLabel}…  (/ for commands)`
                }
                className="max-h-[150px] min-h-[38px] flex-1 resize-none bg-transparent px-1 py-2 text-[13.5px] leading-relaxed outline-none placeholder:text-[var(--faint)]"
                aria-label="Message Maya"
              />
              {sending ? (
                <button
                  type="button"
                  className="btn btn-danger btn-icon shrink-0"
                  onClick={stopGeneration}
                  title="Stop generating"
                  aria-label="Stop generating"
                >
                  <Square size={15} />
                </button>
              ) : (
                <button
                  type="button"
                  className="btn btn-primary btn-icon shrink-0"
                  onClick={() => {
                    if (input.trim().startsWith('/')) void handleSlash(input);
                    else void sendMessage();
                  }}
                  disabled={!input.trim()}
                  title="Send message"
                  aria-label="Send message"
                >
                  <ArrowUp size={17} />
                </button>
              )}
            </div>

            <div className="mt-2 flex items-center justify-between px-1 text-[11px] text-[var(--faint)]">
              <span>
                Enter to send · Shift+Enter new line · <span className="mono">/</span> commands
              </span>
              {messages.length > 0 ? (
                <button
                  type="button"
                  className="inline-flex items-center gap-1 hover:text-[var(--text)]"
                  onClick={() => void exportTranscript()}
                  title="Copy transcript as Markdown"
                >
                  <Download size={11} /> Export
                </button>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
